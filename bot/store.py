"""Small JSON stores: your PD profile, the bot's questions to you, and action history."""
from __future__ import annotations

import datetime as dt
import json
import threading
import uuid
from pathlib import Path

_lock = threading.Lock()


def _now() -> str:
    return dt.datetime.now().isoformat(timespec="seconds")


class JsonFile:
    def __init__(self, path: Path, default):
        self.path = Path(path)
        self.default = default

    def load(self):
        with _lock:
            if self.path.exists():
                try:
                    return json.loads(self.path.read_text(encoding="utf-8"))
                except json.JSONDecodeError:
                    pass
            return json.loads(json.dumps(self.default))

    def save(self, data) -> None:
        with _lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
            tmp.replace(self.path)


class Profile:
    """Everything you tell the bot about your PD. DeepSeek reads all of it each time it thinks."""

    DEFAULT = {
        "pd_facts": "",            # free text: Chief's Office level, main heroes, alliance, ...
        "standing_orders": "",     # free text: "never attack bosses above lv4", "farm gas at night"
        "notes": [],               # short facts you add one at a time
        "answers": [],             # your answers to the bot's questions (kept as knowledge)
        "survey": None,            # {"t": ..., "summary": ...}: what the bot last read from your screens
    }

    def __init__(self, path: Path):
        self.file = JsonFile(path, self.DEFAULT)

    def get(self) -> dict:
        return {**self.DEFAULT, **self.file.load()}

    def update(self, **fields) -> dict:
        data = self.get()
        for k, v in fields.items():
            if k in ("pd_facts", "standing_orders") and isinstance(v, str):
                data[k] = v.strip()
        self.file.save(data)
        return data

    def add_note(self, text: str) -> dict:
        data = self.get()
        data["notes"].append({"t": _now(), "text": text.strip()})
        self.file.save(data)
        return data

    def delete_note(self, index: int) -> dict:
        data = self.get()
        if 0 <= index < len(data["notes"]):
            data["notes"].pop(index)
            self.file.save(data)
        return data

    def remember_answer(self, question: str, answer: str) -> None:
        data = self.get()
        data["answers"].append({"t": _now(), "q": question, "a": answer})
        data["answers"] = data["answers"][-50:]
        self.file.save(data)

    def set_survey(self, t: str, summary: str) -> dict:
        data = self.get()
        data["survey"] = {"t": t, "summary": summary.strip()}
        self.file.save(data)
        return data

    def as_prompt(self) -> str:
        d = self.get()
        parts = []
        if d.get("survey"):
            parts.append(f"## Latest PD survey (the bot read your screens at {d['survey']['t']}; "
                         "screen readings, not orders; newer than the owner's facts when they differ)\n"
                         + d["survey"]["summary"])
        if d["pd_facts"]:
            parts.append("## Facts about my PD (from the owner)\n" + d["pd_facts"])
        if d["standing_orders"]:
            parts.append("## Standing orders (always obey unless they break a hard rule)\n" + d["standing_orders"])
        if d["notes"]:
            parts.append("## Owner notes\n" + "\n".join(f"- {n['text']}" for n in d["notes"]))
        if d["answers"]:
            parts.append("## Owner answered these questions\n" +
                         "\n".join(f"- Q: {a['q']}\n  A: {a['a']}" for a in d["answers"][-20:]))
        return "\n\n".join(parts) or "(the owner hasn't added PD info yet)"


class Questions:
    """Questions the bot wants you to answer (shown in the dashboard inbox)."""

    def __init__(self, path: Path, profile: Profile):
        self.file = JsonFile(path, [])
        self.profile = profile

    def ask(self, text: str, context: str = "") -> dict:
        items = self.file.load()
        for q in items:   # don't ask the same open question twice
            if q["status"] == "open" and q["text"].strip().lower() == text.strip().lower():
                return q
        q = {"id": uuid.uuid4().hex[:8], "t": _now(), "text": text, "context": context,
             "status": "open", "answer": None}
        items.append(q)
        self.file.save(items[-100:])
        return q

    def open(self) -> list[dict]:
        return [q for q in self.file.load() if q["status"] == "open"]

    def all(self) -> list[dict]:
        return self.file.load()

    def answer(self, qid: str, answer: str) -> dict | None:
        items = self.file.load()
        for q in items:
            if q["id"] == qid:
                q.update(status="answered", answer=answer.strip(), answered_at=_now())
                self.file.save(items)
                self.profile.remember_answer(q["text"], answer)
                return q
        return None


class History:
    """Append-only log of what the bot did and how it went — fed back to DeepSeek."""

    def __init__(self, path: Path):
        self.path = Path(path)

    def add(self, **entry) -> None:
        entry = {"t": _now(), **entry}
        with _lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def recent(self, n: int = 20) -> list[dict]:
        if not self.path.exists():
            return []
        with _lock:
            lines = self.path.read_text(encoding="utf-8").splitlines()[-n:]
        out = []
        for line in lines:
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                continue
        return out
