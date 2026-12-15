import pytest

from bot.guards import (EmergencyStop, GemLedger, GuardViolation, MoneyGuard, ResourceBudget)
from bot.numbers import parse_amount


@pytest.mark.parametrize("text,value", [
    ("80.2M", 80_200_000), ("80,2M", 80_200_000), ("50M", 50_000_000), ("3.5K", 3_500),
    ("1,234,567", 1_234_567), ("l0.4M", 10_400_000), ("1.2B", 1_200_000_000), ("2O0", 200),
    ("", None), ("abc", None),
])
def test_parse_amount(text, value):
    assert parse_amount(text) == value


@pytest.mark.parametrize("texts", [
    ["Limited Pack", "$4.99"], ["US$ 9.99"], ["Buy for 4.99 USD"], ["€ 19,99"],
    ["LBP 450000"], ["Google Play"], ["1-tap buy"], ["Verify it's you"], ["Add payment method"],
])
def test_money_screens_are_caught(texts):
    assert MoneyGuard.scan_texts(texts).dangerous


@pytest.mark.parametrize("texts", [
    ["Upgrade", "2.5M", "480K"], ["Claim All"], ["1,000"], ["Level 19 Criminal"], ["Gems 5,000"],
])
def test_normal_screens_pass(texts):
    assert not MoneyGuard.scan_texts(texts).dangerous


def test_tap_on_price_button_is_refused():
    boxes = [("Claim", (100, 100, 200, 140)), ("$4.99", (400, 1000, 600, 1060))]
    assert MoneyGuard.tap_is_on_price(boxes, 500, 1030).dangerous
    assert not MoneyGuard.tap_is_on_price(boxes, 150, 120).dangerous


def test_billing_app_in_foreground():
    g = MoneyGuard("com.slg.policewar")
    assert g.check_foreground("com.android.vending").dangerous
    assert not g.check_foreground("com.slg.policewar").dangerous


def test_gem_cap_and_persistence(tmp_path):
    led = GemLedger(tmp_path / "g.json", daily_cap=1000)
    led.require(600)
    led.record(600)
    with pytest.raises(GuardViolation):
        led.require(500)
    assert GemLedger(tmp_path / "g.json", 1000).remaining() == 400   # survives restart


def test_unexpected_gem_drop_locks_gems(tmp_path):
    led = GemLedger(tmp_path / "g.json", 1000)
    with pytest.raises(EmergencyStop):
        led.reconcile(before=5000, after=4000, expected=0, note="test")
    assert led.remaining() == 0
    assert GemLedger(tmp_path / "g.json", 1000).remaining() == 0     # lock survives restart


def _budget(tmp_path):
    cfg = {"electricity": {"floor": 6_000_000, "daily_spend_max_pct": 15,
                           "allowed_for": ["chiefs_office", "training"]},
           "gas": {"floor": 2_000_000, "daily_spend_max_pct": 15, "allowed_for": ["training", "combat"]}}
    b = ResourceBudget.from_config(cfg, tmp_path / "b.json")
    b.observe({"electricity": 10_000_000, "gas": 3_000_000})
    return b


def test_scarce_floor_share_and_purpose(tmp_path):
    b = _budget(tmp_path)
    bal = {"electricity": 10_000_000, "gas": 3_000_000}
    b.check({"electricity": 1_000_000}, bal, "chiefs_office")                 # fine
    with pytest.raises(GuardViolation, match="daily share"):
        b.check({"electricity": 2_000_000}, bal, "chiefs_office")             # > 15% of 10M
    with pytest.raises(GuardViolation, match="only be spent"):
        b.check({"electricity": 10}, bal, "island_decoration")
    with pytest.raises(GuardViolation, match="floor"):
        b.check({"gas": 200_000}, {"electricity": 10_000_000, "gas": 2_100_000}, "training")
    with pytest.raises(GuardViolation, match="can't read"):
        b.check({"gas": 1}, {"gas": None}, "training")


def test_budget_records_real_spend(tmp_path):
    b = _budget(tmp_path)
    b.record({"electricity": 10_000_000}, {"electricity": 9_000_000})
    assert b.daily_allowance_left("electricity") == 500_000


def test_ocr_overlap_merge():
    from bot.vision import TextBox, Vision
    m = Vision.merge_line
    assert m([TextBox("0.2M", (39, 0, 108, 40), 1), TextBox("80", (6, 0, 50, 40), 1)]) == "80.2M"
    assert m([TextBox("3.1M", (0, 0, 89, 40), 1)]) == "3.1M"


# ── damaged files: when the bot doesn't know what it spent, it stops spending ──
HALF_WRITTEN = '{"2026-12-15": {"spent": 900, "lo'


def test_damaged_gem_file_locks_gems_instead_of_resetting_the_cap(tmp_path):
    path = tmp_path / "g.json"
    path.write_text(HALF_WRITTEN)
    led = GemLedger(path, daily_cap=1000)
    assert led.remaining() == 0
    with pytest.raises(GuardViolation):
        led.require(1)
    assert GemLedger(path, 1000).remaining() == 0                              # a restart doesn't unlock it
    assert (tmp_path / "g.json.damaged").read_text() == HALF_WRITTEN           # nothing is thrown away


def test_damaged_budget_file_leaves_no_daily_share(tmp_path):
    path = tmp_path / "b.json"
    path.write_text(HALF_WRITTEN)
    cfg = {"gas": {"floor": 0, "daily_spend_max_pct": 50}}
    for _ in range(2):                                                         # also after a restart
        budget = ResourceBudget.from_config(cfg, path)
        budget.observe({"gas": 1_000_000})
        assert budget.daily_allowance_left("gas") == 0


def test_a_crash_while_saving_keeps_the_old_limits(tmp_path, monkeypatch):
    path = tmp_path / "g.json"
    led = GemLedger(path, daily_cap=1000)
    led.record(700)

    def crash(*_args, **_kwargs):
        raise OSError("power cut")

    monkeypatch.setattr("bot.files.json.dump", crash)
    with pytest.raises(OSError):
        led.record(100)
    monkeypatch.undo()
    assert GemLedger(path, 1000).remaining() == 300
