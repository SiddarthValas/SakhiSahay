"""Score the two small validation studies.

    python -m evaluation.score_validation clinician ../docs/evaluation/clinician-review/review_sheet_<initials>.csv [more sheets]
    python -m evaluation.score_validation walkthrough ../docs/evaluation/walkthrough/walkthrough_results.csv

clinician    Compares each reviewer's blind triage level with the label the project used (review_key.csv):
             exact agreement, Cohen's kappa, linearly weighted kappa (levels are ordered), urgent/non-urgent
             agreement, and every disagreement with its direction. With two or more sheets it also reports
             agreement between reviewers. Writes docs/evaluation/clinician-review-results.md.
walkthrough  Task completion (unaided / with help / not completed), median task times and System Usability
             Scale scores. Writes docs/evaluation/walkthrough-results.md.
"""
from __future__ import annotations

import argparse
import csv
import statistics
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from app.config import BACKEND_DIR

DOCS = BACKEND_DIR.parent / "docs" / "evaluation"
REVIEW_DIR = DOCS / "clinician-review"
LEVELS = ["EMERGENCY_NOW", "SAME_DAY", "SEE_DOCTOR", "ROUTINE"]
URGENT = {"EMERGENCY_NOW", "SAME_DAY"}
_ALIASES = {
    "EMERGENCY": "EMERGENCY_NOW", "EMERGENCY NOW": "EMERGENCY_NOW", "E": "EMERGENCY_NOW", "1": "EMERGENCY_NOW",
    "SAME DAY": "SAME_DAY", "SAMEDAY": "SAME_DAY", "S": "SAME_DAY", "2": "SAME_DAY",
    "SEE DOCTOR": "SEE_DOCTOR", "GP": "SEE_DOCTOR", "D": "SEE_DOCTOR", "3": "SEE_DOCTOR",
    "INFO": "ROUTINE", "R": "ROUTINE", "4": "ROUTINE",
}


def norm(level: str) -> str | None:
    v = (level or "").strip().upper().replace("-", "_")
    if v in LEVELS:
        return v
    return _ALIASES.get(v.replace("_", " ")) or _ALIASES.get(v)


def read_csv(path: Path) -> list[dict]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def kappa(a: list[str], b: list[str], weighted: bool = False) -> float:
    k = len(LEVELS)
    idx = {lvl: i for i, lvl in enumerate(LEVELS)}
    n = len(a)
    w = [[1 - abs(i - j) / (k - 1) if weighted else float(i == j) for j in range(k)] for i in range(k)]
    obs = sum(w[idx[x]][idx[y]] for x, y in zip(a, b)) / n
    pa, pb = Counter(a), Counter(b)
    exp = sum(w[i][j] * pa[LEVELS[i]] * pb[LEVELS[j]] for i in range(k) for j in range(k)) / (n * n)
    return 1.0 if exp == 1 else (obs - exp) / (1 - exp)


def clinician(sheets: list[Path], out: Path | None = None) -> None:
    key = {r["review_id"]: r for r in read_csv(REVIEW_DIR / "review_key.csv")}
    level_col = next(c for c in read_csv(REVIEW_DIR / "review_sheet.csv")[0] if c.startswith("your_level"))
    md = ["# Clinician label review", "", f"Generated {datetime.now(timezone.utc):%Y-%m-%d %H:%M UTC} by `evaluation/score_validation.py`.",
          "Reviewers labelled each message blind, without seeing the project's label.", ""]
    all_reviews = {}
    for sheet in sheets:
        rows = [r for r in read_csv(sheet) if norm(r.get(level_col, ""))]
        reviewer = sheet.stem.removeprefix("review_sheet").strip("_-") or sheet.stem
        all_reviews[reviewer] = {r["review_id"]: norm(r[level_col]) for r in rows}
        ids = [r["review_id"] for r in rows if r["review_id"] in key]
        ours = [key[i]["proposed_level"] for i in ids]
        theirs = [all_reviews[reviewer][i] for i in ids]
        agree = sum(x == y for x, y in zip(ours, theirs))
        md += [f"## Reviewer `{reviewer}` ({len(ids)} of {len(key)} messages labelled)", "",
               "| Measure | All | Original test split | AI-written v3 |", "|---|---:|---:|---:|"]

        def row(name, fn):
            cells = []
            for src in (None, "test", "v3"):
                pairs = [(o, t) for i, o, t in zip(ids, ours, theirs) if src is None or key[i]["source"] == src]
                cells.append(fn(pairs) if pairs else "-")
            md.append(f"| {name} | " + " | ".join(cells) + " |")

        row("Exact agreement", lambda p: f"{sum(o == t for o, t in p)}/{len(p)}")
        row("Cohen's kappa", lambda p: f"{kappa([o for o, _ in p], [t for _, t in p]):.2f}")
        row("Weighted kappa (linear)", lambda p: f"{kappa([o for o, _ in p], [t for _, t in p], weighted=True):.2f}")
        row("Urgent vs not urgent agreement", lambda p: f"{sum((o in URGENT) == (t in URGENT) for o, t in p)}/{len(p)}")
        row("Reviewer more urgent than our label", lambda p: str(sum(LEVELS.index(t) < LEVELS.index(o) for o, t in p)))
        row("Reviewer less urgent than our label", lambda p: str(sum(LEVELS.index(t) > LEVELS.index(o) for o, t in p)))
        md += ["", "Disagreements (reviewer more urgent means our label, and any score built on it, was too lenient):", ""]
        notes = {r["review_id"]: r.get("comment", "") for r in rows}
        for i, o, t in zip(ids, ours, theirs):
            if o != t:
                direction = "reviewer MORE urgent" if LEVELS.index(t) < LEVELS.index(o) else "reviewer less urgent"
                md.append(f"- {i} ({key[i]['source']} {key[i]['case_id']}): ours {o}, reviewer {t} - {direction}. {notes.get(i, '')}".rstrip())
        if agree == len(ids):
            md.append("- none")
        md.append("")
    if len(all_reviews) >= 2:
        (r1, a1), (r2, a2) = list(all_reviews.items())[:2]
        shared = sorted(set(a1) & set(a2))
        x, y = [a1[i] for i in shared], [a2[i] for i in shared]
        md += ["## Agreement between reviewers", "",
               f"`{r1}` vs `{r2}` on {len(shared)} messages: exact {sum(p == q for p, q in zip(x, y))}/{len(shared)}, "
               f"kappa {kappa(x, y):.2f}, weighted kappa {kappa(x, y, weighted=True):.2f}.", ""]
    md += ["## How to read this", "",
           "Kappa above 0.6 is usually read as substantial agreement and above 0.8 as almost perfect. Where reviewers are "
           "more urgent than our labels, the benchmark scores built on those labels overstate safety; correct the label "
           "in the case file history and report both versions.", ""]
    out = out or DOCS / "clinician-review-results.md"
    out.write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md))
    print(f"written to {out}")


SUS_POSITIVE = [1, 3, 5, 7, 9]


def sus_score(row: dict) -> float | None:
    try:
        vals = [int(row[f"sus_{i}"]) for i in range(1, 11)]
    except (KeyError, ValueError):
        return None
    return 2.5 * sum((v - 1) if i in SUS_POSITIVE else (5 - v) for i, v in zip(range(1, 11), vals))


def walkthrough(path: Path, out: Path | None = None) -> None:
    # Only participants with recorded data count (the template lists P1-P8 in advance).
    rows = [r for r in read_csv(path) if r.get("participant_id", "").strip()
            and any((v or "").strip() for k, v in r.items() if k.endswith("_outcome") or k.startswith("sus_"))]
    tasks = sorted({c.split("_")[0] for c in rows[0] if c.startswith("t") and c[1:2].isdigit()}) if rows else []
    md = ["# Walkthrough results", "", f"Generated {datetime.now(timezone.utc):%Y-%m-%d %H:%M UTC} by `evaluation/score_validation.py`.",
          f"{len(rows)} participants; fictional scenarios only (see walkthrough protocol).", "",
          "| Task | Completed unaided | With help | Not completed | Median time (s) |", "|---|---:|---:|---:|---:|"]
    for t in tasks:
        outcomes = Counter((r.get(f"{t}_outcome") or "").strip().lower() for r in rows)
        times = [float(r[f"{t}_seconds"]) for r in rows if (r.get(f"{t}_seconds") or "").strip()]
        md.append(f"| {t} | {outcomes['unaided']} | {outcomes['help']} | {outcomes['failed']} | {statistics.median(times):.0f} |" if times
                  else f"| {t} | {outcomes['unaided']} | {outcomes['help']} | {outcomes['failed']} | - |")
    scores = [s for s in (sus_score(r) for r in rows) if s is not None]
    if scores:
        sd = statistics.stdev(scores) if len(scores) > 1 else 0.0
        md += ["", f"System Usability Scale: mean {statistics.mean(scores):.1f} (SD {sd:.1f}, n={len(scores)}); "
               "68 is the commonly cited average, above 80 is good.", ""]
    quotes = [f"- {r['participant_id']}: {r['comments'].strip()}" for r in rows if (r.get("comments") or "").strip()]
    md += ["## What participants said", ""] + (quotes or ["- none recorded"]) + [""]
    out = out or DOCS / "walkthrough-results.md"
    out.write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md))
    print(f"written to {out}")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="study", required=True)
    c = sub.add_parser("clinician")
    c.add_argument("sheets", nargs="+", type=Path)
    c.add_argument("--out", type=Path, help="write the report here instead of docs/evaluation/")
    w = sub.add_parser("walkthrough")
    w.add_argument("results", type=Path)
    w.add_argument("--out", type=Path, help="write the report here instead of docs/evaluation/")
    a = p.parse_args()
    clinician(a.sheets, a.out) if a.study == "clinician" else walkthrough(a.results, a.out)
