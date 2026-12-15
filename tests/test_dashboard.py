import pytest
from fastapi.testclient import TestClient

from dashboard.server import create_app


@pytest.fixture
def client(make_engine, monkeypatch, tmp_path):
    import bot.config as cfg
    monkeypatch.setattr(cfg, "OVERRIDES", tmp_path / "overrides.json")
    eng, _, _ = make_engine(live=False)
    return TestClient(create_app(eng, password="hunter2")), eng


H = {"X-Token": "hunter2"}


def test_password_required(client):
    c, _ = client
    assert c.get("/api/status").status_code == 401
    assert c.get("/api/status", headers=H).status_code == 200


def test_request_and_quick(client):
    c, eng = client
    assert c.post("/api/request", json={"text": "go confiscate a level 4 ammo"}, headers=H).json()["ok"]
    assert c.post("/api/quick/gas", json={"level": 5}, headers=H).json()["ok"]
    assert eng.commands.qsize() == 2


def test_settings_live_update_and_validation(client):
    c, eng = client
    r = c.put("/api/settings", json={"key": "combat.crime_boss_max_level", "value": 4}, headers=H)
    assert r.status_code == 200 and eng.settings["combat"]["crime_boss_max_level"] == 4
    assert c.put("/api/settings", json={"key": "combat.crime_boss_max_level", "value": 9},
                 headers=H).status_code == 400
    assert c.put("/api/settings", json={"key": "limits.real_money", "value": "allowed"},
                 headers=H).status_code == 400
    r = c.put("/api/settings", json={"key": "chores.k9_special_ops.enabled", "value": True}, headers=H)
    assert r.status_code == 200 and eng.settings["chores"]["k9_special_ops"]["enabled"] is True


def test_mode_switch(client):
    c, eng = client
    c.post("/api/mode", json={"mode": "ask"}, headers=H)
    assert eng.mode == "ask"
    assert c.post("/api/mode", json={"mode": "chaos"}, headers=H).status_code == 400


def test_profile_and_questions(client):
    c, eng = client
    c.put("/api/profile", json={"standing_orders": "farm gas at night"}, headers=H)
    c.post("/api/profile/notes", json={"text": "Chief's Office is level 24"}, headers=H)
    q = eng.questions.ask("Which hero is missing?")
    c.post(f"/api/questions/{q['id']}", json={"answer": "Rix"}, headers=H)
    prompt = eng.profile.as_prompt()
    assert "farm gas at night" in prompt and "level 24" in prompt and "Rix" in prompt


def test_page_served(client):
    c, _ = client
    assert "Precinct Control" in c.get("/").text
