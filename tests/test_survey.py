import datetime as dt

import pytest

from bot.survey import SurveySchedule, Surveyor, raw_digest, text_lines
from bot.vision import TextBox


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    monkeypatch.setattr("bot.survey.time.sleep", lambda s: None)
    monkeypatch.setattr("bot.executor.time.sleep", lambda s: None)


def test_text_lines_group_rows_left_to_right():
    boxes = [TextBox("Lv 45", (400, 100, 500, 130), .9), TextBox("Gas Gus", (50, 105, 200, 128), .9),
             TextBox("Power 12.3M", (50, 300, 300, 330), .9)]
    assert text_lines(boxes) == ["Gas Gus | Lv 45", "Power 12.3M"]


def test_survey_reads_every_page_and_feeds_the_profile(make_engine):
    eng, dev, vis = make_engine(live=True)
    vis.texts = [TextBox("Chief's Office Lv 21", (50, 400, 600, 440), .9)]
    eng.submit_survey()
    eng.step()
    pages = eng.screens["survey"]["pages"]
    latest = (eng.data_dir / "survey" / "latest.json")
    assert latest.exists()
    survey = eng.profile.get()["survey"]
    assert "Chief's Office Lv 21" in survey["summary"]            # offline: raw text kept
    assert "Latest PD survey" in eng.profile.as_prompt()
    assert len(dev.taps) == sum(len([b for b in p["open"] if not str(b).startswith("wait:")]) for p in pages)
    assert dev.backs >= sum(p.get("backs", 1) for p in pages)
    assert not eng.survey_schedule.due()                          # start survey done


def test_survey_pages_may_only_use_free_buttons(make_engine):
    eng, dev, _ = make_engine(live=True)
    eng.screens["survey"]["pages"] = [{"name": "bad", "open": ["upgrade_button"]}]
    result = Surveyor(eng.screens, eng.executor, dev, eng.vision, eng.data_dir / "s").run()
    assert "free buttons" in result["pages"]["bad"]["error"]
    assert dev.taps == []


def test_uncalibrated_survey_page_is_skipped_not_guessed(make_engine):
    eng, dev, _ = make_engine(live=True)
    eng.book.calibrated.discard("open_heroes")
    result = Surveyor(eng.screens, eng.executor, dev, eng.vision, eng.data_dir / "s").run()
    assert "not calibrated" in result["pages"]["heroes"]["error"]
    assert "not read" in raw_digest(result)


def test_dry_run_never_surveys(make_engine):
    eng, _, _ = make_engine(live=False)
    eng.settings["behaviour"]["autopilot_mode"] = "auto"
    eng.submit_request("survey my PD")
    eng.step()
    assert any("needs LIVE" in e["text"] for e in eng.events)
    assert eng.survey_schedule.start_pending          # still waiting for LIVE


def test_schedule_plans_one_or_two_random_times_in_active_hours(settings, tmp_path):
    settings["behaviour"]["active_hours"] = [8, 2]
    sch = SurveySchedule(settings, tmp_path / "s.json")
    assert sch.due()                                  # on start
    morning = dt.datetime(2026, 10, 9, 9, 0).timestamp()
    sch.mark_done(morning)
    sch.due(morning + 60)
    planned = sch.next_times()
    assert 1 <= len(planned) <= 2
    window_end = dt.datetime(2026, 10, 10, 2, 0).timestamp()
    assert all(morning + 4 * 3600 <= t <= window_end for t in planned)   # 4 h gap from the start survey
    assert sch.due(planned[0] + 1)
    sch.mark_done(planned[0] + 1)
    assert planned[0] not in sch.next_times()


def test_schedule_after_midnight_belongs_to_previous_window(settings, tmp_path):
    settings["behaviour"]["active_hours"] = [8, 2]
    sch = SurveySchedule(settings, tmp_path / "s.json")
    ws, we = sch._window(dt.datetime(2026, 10, 10, 1, 0))
    assert ws == dt.datetime(2026, 10, 9, 8) and we == dt.datetime(2026, 10, 10, 2)


def test_first_autopilot_tick_is_the_survey(make_engine):
    eng, dev, vis = make_engine(live=True)
    vis.texts = [TextBox("Power 41.2M", (50, 400, 600, 440), .9)]
    eng.settings["behaviour"].update(autopilot_mode="auto", active_hours=[0, 24])
    eng.step()
    assert eng.profile.get()["survey"] is not None
    assert not any(h.get("routine") == "alliance_help" for h in eng.history.recent())   # chores wait
    eng.step()                                                                         # then chores
    assert any(h.get("routine") for h in eng.history.recent() if h.get("kind") == "action")
