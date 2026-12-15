"""Knowledge base retrieval: picks the few guide/data sections relevant to the current decision.

knowledge/*.md is the small core that always goes into DeepSeek's prompt. knowledge/kb/**.md holds
the scraped policechiefguides.com pages (guides, data tables, reviewed strategies); that is far too
big to send every time, so we split it into sections and send only the best-matching ones.

Each kb file starts with a header block:
    # Title
    keywords: comma, separated, extra words people/screens use for this topic
    source: https://...
No dependencies: plain BM25 over word tokens.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from . import KNOWLEDGE_DIR

KB_DIR = KNOWLEDGE_DIR / "kb"

_WORD = re.compile(r"[a-z0-9]+")
_LV = re.compile(r"lv(\d+)")
_STOP = set("""a an and are as at be by can do for from has have how i if in into is it its of on or
so that the their them then there these this to up use was what when which who will with you your
not no yes all any more most per each""".split())


def tokens(text: str) -> list[str]:
    out = []
    for w in _WORD.findall(text.lower()):
        if w in _STOP or len(w) < 2:
            continue
        if len(w) > 4 and w.endswith("s") and not w.endswith("ss"):
            w = w[:-1]          # crude plural folding: heroes→heroe, troops→troop
        out.append(w)
        m = _LV.fullmatch(w)
        if m:
            out.append(m.group(1))   # "lv21" also counts as "21", so "level 21" finds it
    return out


def terms(text: str) -> list[str]:
    """Words plus adjacent word pairs, so "chief office" beats a doc that only says "chief"."""
    t = tokens(text)
    return t + [f"{a}_{b}" for a, b in zip(t, t[1:], strict=False)]


@dataclass
class Chunk:
    doc: str           # file title
    heading: str
    text: str
    path: str
    tf: Counter = field(default_factory=Counter)
    length: int = 0


MAX_SECTION = 1500


def _split_long(heading: str, body: str):
    """Big data tables become blocks of lines, each named by its level range (e.g. "Lv21-Lv30"),
    so a question about one level gets that block instead of the whole table."""
    if len(body) <= MAX_SECTION:
        return [(heading, body)] if body else []
    parts, cur = [], []
    for ln in body.splitlines():
        if cur and sum(len(x) + 1 for x in cur) + len(ln) > MAX_SECTION:
            parts.append(cur)
            cur = []
        cur.append(ln)
    if cur:
        parts.append(cur)
    out = []
    for i, lines in enumerate(parts, 1):
        text = "\n".join(lines).strip()
        lv = re.findall(r"^Lv(\d+)", text, re.M)
        label = f"Lv{lv[0]}-Lv{lv[-1]}" if lv else f"part {i}"
        out.append((f"{heading} ({label})", text))
    return out


def _parse(path: Path, root: Path) -> list[Chunk]:
    raw = path.read_text(encoding="utf-8")
    lines = raw.splitlines()
    title = path.stem.replace("-", " ").replace("_", " ")
    keywords = ""
    if lines and lines[0].startswith("# "):
        title = lines[0][2:].strip()
    for ln in lines[1:6]:
        if ln.lower().startswith("keywords:"):
            keywords = ln.split(":", 1)[1]
    chunks: list[Chunk] = []
    heading, buf = "Overview", []

    def flush():
        body = "\n".join(buf).strip()
        for part_heading, part in _split_long(heading, body):
            chunks.append(Chunk(title, part_heading, part, str(path.relative_to(root))))

    for ln in lines[1:]:
        if ln.startswith("## "):
            flush()
            heading, buf = ln[3:].strip(), []
        elif ln.lower().startswith(("keywords:", "source:")):
            continue
        else:
            buf.append(ln)
    flush()
    # title + keywords count towards every section of the file, heading towards its own section
    boost = terms(title) * 3 + [t for kw in keywords.split(",") for t in terms(kw)] * 2
    for c in chunks:
        toks = terms(c.text) + terms(c.heading) * 2 + boost
        c.tf = Counter(toks)
        c.length = len(toks)
    return chunks


class KnowledgeBase:
    def __init__(self, root: Path = KB_DIR):
        self.root = root
        self.chunks: list[Chunk] = []
        self._mtime = None
        self.reload()

    def _stamp(self):
        if not self.root.exists():
            return None
        return tuple(sorted((str(p), p.stat().st_mtime) for p in self.root.rglob("*.md")))

    def reload(self):
        self._mtime = self._stamp()
        self.chunks = []
        if self.root.exists():
            for p in sorted(self.root.rglob("*.md")):
                self.chunks.extend(_parse(p, self.root))
        n = len(self.chunks) or 1
        df = Counter()
        for c in self.chunks:
            df.update(set(c.tf))
        self.idf = {t: math.log(1 + (n - d + 0.5) / (d + 0.5)) for t, d in df.items()}
        self.avg_len = sum(c.length for c in self.chunks) / n if self.chunks else 1

    def _fresh(self):
        if self._stamp() != self._mtime:   # a page was added/edited while running
            self.reload()

    def titles(self) -> list[str]:
        self._fresh()
        return sorted({c.doc for c in self.chunks})

    def search(self, query: str, k: int = 6) -> list[tuple[float, Chunk]]:
        self._fresh()
        q = set(terms(query))
        if not q or not self.chunks:
            return []
        k1, b = 1.4, 0.6
        scored = []
        for c in self.chunks:
            s = 0.0
            for t in q:
                f = c.tf.get(t)
                if f:
                    s += self.idf.get(t, 0) * f * (k1 + 1) / (f + k1 * (1 - b + b * c.length / self.avg_len))
            if s > 0:
                scored.append((s, c))
        scored.sort(key=lambda x: -x[0])
        return scored[:k]

    def context(self, query: str, budget_chars: int = 9000, k: int = 8) -> str:
        """The relevant sections as one prompt block, best first, within a character budget."""
        out, used = [], 0
        for _, c in self.search(query, k=k):
            block = f"### {c.doc} — {c.heading}\n{c.text}"
            if used + len(block) > budget_chars:
                if not out:
                    out.append(block[:budget_chars])
                continue
            out.append(block)
            used += len(block)
        return "\n\n".join(out)
