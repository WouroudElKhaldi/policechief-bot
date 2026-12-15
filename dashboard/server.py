"""Dashboard API + page. Open http://<your-pc-ip>:8765 from your phone (same Wi-Fi)."""
from __future__ import annotations

import hmac
import os
from pathlib import Path

import yaml
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from bot import CONFIG_DIR

HERE = Path(__file__).resolve().parent


class Text(BaseModel):
    text: str


class RunBody(BaseModel):
    routine: str
    params: dict = {}
    label: str | None = None


class ProfileBody(BaseModel):
    pd_facts: str | None = None
    standing_orders: str | None = None


class Answer(BaseModel):
    answer: str


class Mode(BaseModel):
    mode: str


class SettingBody(BaseModel):
    key: str
    value: object


def create_app(engine, password: str | None) -> FastAPI:
    app = FastAPI(title="Police Chief Bot", docs_url=None, redoc_url=None)

    def auth(x_token: str | None = Header(default=None)):
        if password and not (x_token and hmac.compare_digest(x_token, password)):
            raise HTTPException(401, "wrong password")

    def quick_list() -> list[dict]:
        return yaml.safe_load((CONFIG_DIR / "quick_requests.yaml").read_text(encoding="utf-8"))["quick"]

    @app.get("/")
    def page():
        return FileResponse(HERE / "index.html")

    @app.get("/api/status", dependencies=[Depends(auth)])
    def status():
        return engine.status()

    @app.get("/api/events", dependencies=[Depends(auth)])
    def events(since: int = 0):
        ev = list(engine.events)
        return {"events": ev[since:] if since <= len(ev) else ev, "total": len(ev)}

    @app.get("/api/quick", dependencies=[Depends(auth)])
    def quick():
        return quick_list()

    @app.post("/api/quick/{qid}", dependencies=[Depends(auth)])
    def run_quick(qid: str, extra: dict | None = None):
        item = next((q for q in quick_list() if q["id"] == qid), None)
        if not item:
            raise HTTPException(404, "unknown quick request")
        if item.get("command") == "survey":
            engine.submit_survey()
        elif "text" in item:
            engine.submit_request(item["text"])
        elif "routines" in item:
            for r in item["routines"]:
                engine.submit_routine(r, {}, label=f"{item['label']} → {r}")
        else:
            params = {**item.get("params", {}), **(extra or {})}
            engine.submit_routine(item["routine"], params, label=item["label"] +
                                  (f" (lv {params['level']})" if "level" in params else ""))
        return {"ok": True}

    @app.post("/api/request", dependencies=[Depends(auth)])
    def request(body: Text):
        if not body.text.strip():
            raise HTTPException(400, "empty request")
        engine.submit_request(body.text.strip())
        return {"ok": True}

    @app.post("/api/run", dependencies=[Depends(auth)])
    def run(body: RunBody):
        engine.submit_routine(body.routine, body.params, body.label)
        return {"ok": True}

    @app.post("/api/pending/{pid}/{decision}", dependencies=[Depends(auth)])
    def pending(pid: str, decision: str):
        engine.approve(pid, decision == "yes")
        return {"ok": True}

    @app.post("/api/mode", dependencies=[Depends(auth)])
    def mode(body: Mode):
        try:
            engine.set_mode(body.mode)
        except (KeyError, ValueError) as e:
            raise HTTPException(400, str(e)) from e
        return {"ok": True}

    @app.get("/api/settings", dependencies=[Depends(auth)])
    def get_settings():
        return engine.settings_view()

    @app.put("/api/settings", dependencies=[Depends(auth)])
    def put_setting(body: SettingBody):
        try:
            return {"key": body.key, "value": engine.update_setting(body.key, body.value)}
        except (KeyError, ValueError, TypeError) as e:
            raise HTTPException(400, str(e)) from e

    @app.get("/api/chat", dependencies=[Depends(auth)])
    def chat():
        return list(engine.chat)

    @app.post("/api/chat", dependencies=[Depends(auth)])
    def send_chat(body: Text):
        text = body.text.strip()
        if not text or len(text) > 300:
            raise HTTPException(400, "message must be 1–300 characters")
        engine.submit_chat(text)
        return {"ok": True}

    @app.post("/api/chat/refresh", dependencies=[Depends(auth)])
    def refresh_chat():
        engine.commands.put({"type": "chat_read"})
        return {"ok": True}

    @app.get("/api/profile", dependencies=[Depends(auth)])
    def get_profile():
        return engine.profile.get()

    @app.put("/api/profile", dependencies=[Depends(auth)])
    def put_profile(body: ProfileBody):
        return engine.profile.update(**{k: v for k, v in body.model_dump().items() if v is not None})

    @app.post("/api/profile/notes", dependencies=[Depends(auth)])
    def add_note(body: Text):
        return engine.profile.add_note(body.text)

    @app.delete("/api/profile/notes/{index}", dependencies=[Depends(auth)])
    def del_note(index: int):
        return engine.profile.delete_note(index)

    @app.get("/api/questions", dependencies=[Depends(auth)])
    def questions():
        return {"open": engine.questions.open(), "all": engine.questions.all()[-30:]}

    @app.post("/api/questions/{qid}", dependencies=[Depends(auth)])
    def answer(qid: str, body: Answer):
        q = engine.questions.answer(qid, body.answer)
        if not q:
            raise HTTPException(404, "unknown question")
        engine.event("you", f"answered: {body.answer}")
        return q

    @app.get("/api/history", dependencies=[Depends(auth)])
    def history():
        return engine.history.recent(100)

    return app


def serve(engine, settings: dict) -> None:
    import uvicorn
    dash = settings.get("dashboard", {})
    password = os.environ.get(dash.get("password_env", "BOT_DASHBOARD_PASSWORD"))
    host = dash.get("host", "0.0.0.0")
    if not password and host != "127.0.0.1":
        print("⚠  No dashboard password set — binding to 127.0.0.1 only (this PC).\n"
              "   Set BOT_DASHBOARD_PASSWORD to open it from your phone.")
        host = "127.0.0.1"
    uvicorn.run(create_app(engine, password), host=host, port=int(dash.get("port", 8765)), log_level="warning")
