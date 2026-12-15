import time

import pytest

from bot.brain import offline_parse
from bot.executor import RoutineBook
from bot.guards import GuardViolation
from bot.rules import RulesEngine
from bot.vision import TextBox


def drain(engine, seconds=5):
    end = time.time() + seconds
    while time.time() < end and not engine.commands.empty():
        engine.step()


# ── routines ──────────────────────────────────────────────────────────────
def test_gather_compiles_with_default_squad(screens):
    book = RoutineBook(screens)
    steps = book.compile("gather", {"resource": "ammo", "level": 4})
    names = [s.name for s in steps]
    assert "resource_tab.ammo" in names and "squad_slot.5" in names
    assert names.count("level_plus") == 3
    assert names.count("level_minus") == screens["level_slider_reset_taps"]


@pytest.mark.parametrize("params", [{"resource": "gems", "level": 1}, {"resource": "gas", "level": 99},
                                    {"resource": "gas"}, {"resource": "gas", "level": 2, "evil": 1}])
def test_bad_params_refused(screens, params):
    with pytest.raises(GuardViolation):
        RoutineBook(screens).compile("gather", params)


def test_danger_buttons_never_run(make_engine, screens):
    screens["routines"]["evil"] = {"steps": ["store_tab"], "purpose": "free"}
    eng, dev, _ = make_engine(live=True)
    eng.book = RoutineBook(screens); eng.executor.book = eng.book
    with pytest.raises(GuardViolation, match="forbidden"):
        eng.executor.run("evil")
    assert dev.taps == []


# ── offline understanding ────────────────────────────────────────────────
@pytest.mark.parametrize("text,routine,params", [
    ("go confiscate a level 4 ammo", "gather", {"resource": "ammo", "level": 4}),
    ("farm lv 6 gas", "gather", {"resource": "gas", "level": 6}),
    ("attack a level 19 criminal", "attack_criminal", {"level": 19}),
    ("hit crime boss level 3", "attack_crime_boss", {"level": 3}),
    ("promote my bikers", "promote_troops", {"troop": "biker"}),
    ("claim growth tasks", "claim_growth", {}),
])
def test_offline_parser(text, routine, params):
    plan = offline_parse(text, ["gather", "attack_criminal", "attack_crime_boss", "promote_troops",
                                "train_troops", "claim_growth", "claim_mail"])
    assert plan["actions"][0]["routine"] == routine
    assert plan["actions"][0]["params"] == params


def test_offline_parser_asks_when_level_missing():
    plan = offline_parse("confiscate some gas", ["gather"])
    assert plan["question"] and not plan["actions"]


# ── rules ────────────────────────────────────────────────────────────────
def test_level_caps(settings):
    r = RulesEngine(settings)
    over = {"routine": "attack_crime_boss", "params": {"level": 4}}
    assert not r.review(over, "combat", {"gas": 1}, "ai").ok              # AI: blocked
    v = r.review(over, "combat", {"gas": 1}, "owner")                     # you: asks first
    assert v.ok and v.needs_approval
    assert r.review({"routine": "attack_criminal", "params": {"level": 19}}, "combat", {"gas": 1}, "ai").ok


def test_ask_mode_requires_approval(settings):
    settings["behaviour"]["autopilot_mode"] = "ask"
    v = RulesEngine(settings).review({"routine": "claim_mail"}, "free", {}, "ai")
    assert v.needs_approval


def test_chores_respect_settings(settings):
    r = RulesEngine(settings)
    due = r.due_chores(["collect_income", "claim_mail", "k9_special_ops"], now=10_000)
    assert "collect_income" in due and "k9_special_ops" not in due          # k9 disabled by default
    r.mark_ran("collect_income", now=10_000)
    assert "collect_income" not in r.due_chores(["collect_income"], now=10_060)


# ── live engine with a fake phone ────────────────────────────────────────
def test_owner_request_runs_exact_taps(make_engine):
    eng, dev, _ = make_engine(live=True)
    eng.submit_request("go confiscate a level 4 ammo")
    drain(eng)
    assert len(dev.taps) == 1 + 1 + 12 + 3 + 1 + 1 + 1 + 1   # open, tab, 12 resets, 3 plus, go, here, squad, deploy
    assert any(e["kind"] == "done" for e in eng.events)


def test_billing_sheet_triggers_emergency_stop(make_engine):
    eng, dev, _ = make_engine(live=True)
    eng.settings["behaviour"]["autopilot_mode"] = "auto"

    def payment_pops_up(d, n):
        if n == 2:
            d.foreground = "com.android.vending"
    dev.on_tap = payment_pops_up
    eng.submit_routine("claim_mail")
    drain(eng)
    assert dev.backs >= 1 and dev.foreground == "com.slg.policewar"   # backed out
    assert eng.mode == "off" and "payment" in eng.paused_reason        # and stopped
    assert len(dev.taps) == 2                                          # nothing after the sheet


def test_price_on_screen_blocks_tap(make_engine):
    vis_texts = [TextBox("Mega Pack", (300, 1000, 800, 1050), .9), TextBox("$9.99", (400, 2100, 700, 2200), .9)]
    eng, dev, vis = make_engine(live=True)
    vis.texts = vis_texts               # offer stays on screen even after BACK
    eng.submit_routine("claim_mail")
    drain(eng)
    assert dev.taps == []
    assert any("offer/payment" in e["text"] for e in eng.events if e["kind"] == "guard")


def test_unexpected_gem_drop_stops_everything(make_engine):
    eng, dev, vis = make_engine(live=True)
    eng.settings["behaviour"]["autopilot_mode"] = "auto"
    dev.on_tap = lambda d, n: vis.resources.update(gems=vis.resources["gems"] - 300)
    eng.submit_routine("collect_income")
    drain(eng)
    assert eng.mode == "off" and eng.gems.remaining() == 0


def test_gem_spend_needs_owner_approval(make_engine, screens):
    screens["routines"]["speedup_office"] = {"steps": ["speedup_with_gems"], "purpose": "chiefs_office"}
    eng, dev, vis = make_engine(live=True)
    eng.book = RoutineBook(screens); eng.executor.book = eng.book
    eng.commands.put({"type": "run", "action": {"routine": "speedup_office", "params": {}, "est_gems": 200,
                                                 "est_costs": {"electricity": 0}}})
    drain(eng)
    assert dev.taps == [] and len(eng.pending) == 1
    pid = next(iter(eng.pending))
    dev.on_tap = lambda d, n: vis.resources.update(gems=vis.resources["gems"] - 200)
    eng.approve(pid, True)
    drain(eng)
    assert len(dev.taps) == 1 and eng.gems.spent_today() == 200


def test_uncalibrated_buttons_refused_live(make_engine, screens):
    screens["_calibrated"] = []
    eng, dev, _ = make_engine(live=True)
    eng.book = RoutineBook(screens); eng.executor.book = eng.book
    eng.submit_routine("claim_mail")
    drain(eng)
    assert dev.taps == []
    assert any("not calibrated" in e["text"] for e in eng.events)


def test_chat_is_owner_only_and_typed_exactly(make_engine):
    eng, dev, _ = make_engine(live=True)
    eng.submit_chat("gg everyone, rally at 9")
    drain(eng)
    assert dev.typed == "gg everyone, rally at 9"


def test_dry_run_never_taps(make_engine):
    eng, _, _ = make_engine(live=False)
    eng.submit_request("go confiscate a level 4 ammo")
    drain(eng)
    assert any("[dry-run]" in e["text"] for e in eng.events)
