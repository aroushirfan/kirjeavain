"""Scores the reader against hand-written expected answers.  python -m eval.run [dev|heldout] [-v]"""
from __future__ import annotations

import math
import re
import sys
from pathlib import Path

from app.reader import read

FIELDS = ["sender", "type", "key_date", "amount", "actions", "outcome"]


def load(name: str) -> list[dict]:
    raw = (Path(__file__).parent / f"{name}.txt").read_text(encoding="utf-8")
    items = []
    for block in re.split(r"^### ", raw, flags=re.M)[1:]:
        head, text = block.split("\n", 1)
        parts = [p.strip() for p in head.split("|")]
        gold = {"id": parts[0], **{k: v for k, v in (p.split("=", 1) for p in parts[1:])}}
        items.append({"gold": gold, "text": text.strip()})
    return items


def predict(text: str) -> dict:
    r = read(text)
    return {
        "sender": r.sender.value if r.sender else "unknown",
        "type": r.letter_type.value if r.letter_type else "",
        "key_date": r.key_date.value.isoformat() if r.key_date and r.key_date.value else "",
        "amount": r.amount.value if r.amount else "",
        "actions": ",".join(sorted(a.kind for a in r.actions)),
        "outcome": r.outcome.value if r.outcome else "",
        "flagged": bool(r.unread_dates or r.warnings or (r.key_date and r.key_date.value is None)),
    }


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    p = k / n
    c, h, d = p + z * z / (2 * n), z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)), 1 + z * z / n
    return (c - h) / d, (c + h) / d


def score(name: str, verbose: bool = False) -> dict:
    items = load(name)
    right = dict.fromkeys(FIELDS, 0)
    wrong_dates = missed = silent = perfect = 0
    for it in items:
        g, p = it["gold"], predict(it["text"])
        ok = {f: g[f] == p[f] for f in FIELDS}
        for f in FIELDS:
            right[f] += ok[f]
        perfect += all(ok.values())
        if not ok["key_date"]:
            missed += p["key_date"] == ""
            silent += p["key_date"] == "" and not p["flagged"]
            wrong_dates += p["key_date"] != ""  # the dangerous kind: a confident wrong date
        if verbose:
            for f in FIELDS:
                if not ok[f]:
                    print(f"  {g['id']} {f}: expected {g[f]!r}, got {p[f]!r}")
    return {"n": len(items), "right": right, "perfect": perfect, "wrong_dates": wrong_dates, "missed_dates": missed, "silent": silent}


if __name__ == "__main__":
    names = [a for a in sys.argv[1:] if not a.startswith("-")] or ["dev", "heldout", "stress", "fresh", "final"]
    for name in names:
        s = score(name, "-v" in sys.argv)
        print(f"\n{name}: {s['n']} letters, {s['perfect']} fully right")
        for f, k in s["right"].items():
            lo, hi = wilson(k, s["n"])
            print(f"  {f:<9} {k}/{s['n']}  {k / s['n']:.0%}  (95% CI {lo:.0%} to {hi:.0%})")
        print(f"  confident but wrong dates: {s['wrong_dates']}, missed dates: {s['missed_dates']} "
              f"(of those, not flagged to the reader: {s['silent']})")
