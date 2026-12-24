"""Find photos by words, settings and looks. Filters come first (they decide what may be ranked),
then keyword (BM25) and visual (CLIP) rankings are fused with reciprocal rank fusion."""

import math
import re
from collections import Counter
from dataclasses import dataclass, field

import numpy as np

from keepers import embed
from keepers.library import Library

MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august",
          "september", "october", "november", "december"]  # fmt: skip
STOP = {"a", "an", "the", "of", "in", "on", "at", "with", "and", "or", "my", "photo", "photos",
        "picture", "pictures", "shot", "shots", "from", "show", "me", "find", "all", "some"}  # fmt: skip
WORD = re.compile(r"[a-zæøåäöü0-9]+")
RRF_K = 60


@dataclass
class Query:
    text: str
    sql: list[str] = field(default_factory=list)
    args: list = field(default_factory=list)
    understood: list[str] = field(default_factory=list)


def parse(q: str, lenses: list[str]) -> Query:
    """Settings in plain words become filters; whatever is left is searched as text."""
    rest = f" {q.lower()} "
    out = Query("")

    def take(pattern: str, sql: str, label, convert=lambda m: m.group(1)):
        nonlocal rest
        if m := re.search(pattern, rest):
            out.sql.append(sql)
            out.args.append(convert(m))
            out.understood.append(label(m))
            rest = rest.replace(m.group(0), " ")

    take(r"\b(\d{2,3})\s?mm\b", "ABS(focal_length - ?) <= 2", lambda m: f"{m.group(1)} mm",
         lambda m: float(m.group(1)))  # fmt: skip
    take(r"\bf\s?/?\s?(\d{1,2}(?:\.\d)?)\b", "aperture = ?", lambda m: f"f/{m.group(1)}",
         lambda m: float(m.group(1)))  # fmt: skip
    take(r"\biso\s?(\d{2,5})\b", "iso = ?", lambda m: f"ISO {m.group(1)}", lambda m: int(m.group(1)))
    take(r"\b((?:19|20)\d\d)\b", "substr(taken_at, 1, 4) = ?", lambda m: m.group(1))
    take(rf"\b(?:in )?({'|'.join(MONTHS)})\b", "substr(taken_at, 6, 2) = ?",
         lambda m: m.group(1).title(), lambda m: f"{MONTHS.index(m.group(1)) + 1:02d}")  # fmt: skip
    take(r"\b(picks?|keepers?|picked)\b", "decision = ?", lambda m: "picks only", lambda m: "pick")
    take(r"\b(rejects?|rejected)\b", "decision = ?", lambda m: "rejects only", lambda m: "reject")
    for lens in sorted(lenses, key=len, reverse=True):
        if lens and f" {lens.lower()} " in rest:
            out.sql.append("lens = ?")
            out.args.append(lens)
            out.understood.append(lens)
            rest = rest.replace(lens.lower(), " ")
    out.text = " ".join(w for w in WORD.findall(rest) if w not in STOP)
    return out


def doc_text(p: dict) -> str:
    return " ".join(str(x) for x in [p["caption"], p["alt_text"], " ".join(p["keywords"] or []),
                                    p["name"], p["folder"].split("/")[-1], p["lens"], p["camera"]]
                    if x)  # fmt: skip


def bm25(query: list[str], docs: list[list[str]], k1: float = 1.5, b: float = 0.75) -> np.ndarray:
    n = len(docs)
    avg = sum(map(len, docs)) / max(n, 1)
    df = Counter(t for d in docs for t in set(d))
    scores = np.zeros(n)
    for i, d in enumerate(docs):
        tf = Counter(d)
        for t in query:
            if t in tf:
                idf = math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
                scores[i] += idf * tf[t] * (k1 + 1) / (tf[t] + k1 * (1 - b + b * len(d) / avg))
    return scores


def search(
    lib: Library, q: str, limit: int = 60, allowed: set[int] | None = None, visual: bool = True
) -> dict:
    lenses = [r["lens"] for r in lib.rows("SELECT DISTINCT lens FROM photos WHERE lens IS NOT NULL")]
    query = parse(q, lenses)
    where = " AND ".join(["suggestion != 'error'", *query.sql])
    rows = lib.rows(f"SELECT * FROM photos WHERE {where}", *query.args)
    if allowed is not None:  # permission filter before any ranking
        rows = [r for r in rows if r["id"] in allowed]
    if not rows:
        return {"understood": query.understood, "text": query.text, "results": []}
    ranks: dict[int, float] = {}
    why: dict[int, list[str]] = {r["id"]: [] for r in rows}
    words = WORD.findall(query.text)
    if words:
        scores = bm25(words, [WORD.findall(doc_text(r).lower()) for r in rows])
        for rank, i in enumerate(np.argsort(-scores)):
            if scores[i] <= 0:
                break
            rid = rows[i]["id"]
            ranks[rid] = ranks.get(rid, 0) + 1 / (RRF_K + rank + 1)
            hits = sorted({w for w in words if w in doc_text(rows[i]).lower()})
            why[rid].append("words: " + ", ".join(hits))
        looks = embed.rank(lib, [r["id"] for r in rows], query.text) if visual else []
        for rank, (rid, sim) in enumerate(looks[:limit]):
            ranks[rid] = ranks.get(rid, 0) + 1 / (RRF_K + rank + 1)
            why[rid].append(f"looks like '{query.text}' ({sim:.2f})")
        ordered = sorted(ranks, key=lambda r: -ranks[r])
    else:
        ordered = [r["id"] for r in sorted(rows, key=lambda r: r["taken_at"] or "", reverse=True)]
    by_id = {r["id"]: r for r in rows}
    results = [{**by_id[i], "why": why[i] or ["matches the filters"]} for i in ordered[:limit]]
    return {"understood": query.understood, "text": query.text, "results": results,
            "visual": visual and embed.available()}  # fmt: skip
