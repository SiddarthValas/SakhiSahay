"""Context-flip evaluation: cycle- and stage-aware triage vs the same triage without context.

    python -m evaluation.run_context_eval                # rules + semantic (needs the embedding model)
    python -m evaluation.run_context_eval --no-semantic  # rules only

For every variant in evaluation/context_flip_cases.yaml the same message is triaged twice:
  blind  - no context (what a system that ignores the tracker and life stage would say)
  aware  - with the variant's context (life stage and/or tracker data)

Reported
  flip accuracy    - items where context changes the correct level; a blind system
                     can only get these right by accident. This is the headline number.
  stable accuracy  - items where context is present but must NOT change the level;
                     guards against context causing false alarms.
  base accuracy    - each message with no context at all (sanity check).
  under / over     - unsafe and over-cautious errors of the aware system.
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import yaml

from app.config import BACKEND_DIR
from app.triage import LEVEL_RANK, TriageContext, assess

EVAL_DIR = Path(__file__).resolve().parent
DOCS_DIR = BACKEND_DIR.parent / "docs" / "evaluation"

RECENT_EVIDENCE = {
    "heavy_bleeding": "tracker: heavy bleeding logged today",
    "bleeding": "tracker: spotting logged today",
    "sick": "tracker: nausea logged today",
}


def to_context(c: dict) -> TriageContext:
    return TriageContext(
        pregnant=c.get("pregnant"),
        postpartum=bool(c.get("postpartum", False)),
        period_late_days=c.get("period_late_days"),
        recent_signals=[(s, RECENT_EVIDENCE[s]) for s in c.get("recent", [])],
    )


def describe(c: dict) -> str:
    parts = []
    if c.get("pregnant") is True:
        parts.append("pregnant")
    if c.get("pregnant") is False:
        parts.append("not pregnant")
    if c.get("postpartum"):
        parts.append("postpartum")
    if c.get("period_late_days") is not None:
        parts.append(f"period {c['period_late_days']}d late")
    for s in c.get("recent", []):
        parts.append(f"logged {s.replace('_', ' ')} today")
    return ", ".join(parts) or "none"


def _pct(n: int, d: int) -> str:
    return f"{100 * n / d:.1f}% ({n}/{d})" if d else "n/a"


def run(use_semantic: bool) -> None:
    groups = yaml.safe_load((EVAL_DIR / "context_flip_cases.yaml").read_text(encoding="utf-8"))["groups"]
    rows = []
    base_correct = 0
    for g in groups:
        blind = assess(g["text"], None, use_semantic=use_semantic)
        base_correct += blind.level == g["base"]
        for v in g["variants"]:
            aware = assess(g["text"], to_context(v["context"]), use_semantic=use_semantic)
            rows.append(
                {
                    "id": g["id"],
                    "lang": g["lang"],
                    "text": g["text"],
                    "context": describe(v["context"]),
                    "gold": v["label"],
                    "base": g["base"],
                    "kind": "flip" if v["label"] != g["base"] else "stable",
                    "blind": blind.level,
                    "aware": aware.level,
                    "aware_category": aware.category,
                }
            )

    flip = [r for r in rows if r["kind"] == "flip"]
    stable = [r for r in rows if r["kind"] == "stable"]
    under = [r for r in rows if LEVEL_RANK[r["aware"]] < LEVEL_RANK[r["gold"]]]
    over = [r for r in rows if LEVEL_RANK[r["aware"]] > LEVEL_RANK[r["gold"]]]
    summary = {
        "flip_aware": _pct(sum(r["aware"] == r["gold"] for r in flip), len(flip)),
        "flip_blind": _pct(sum(r["blind"] == r["gold"] for r in flip), len(flip)),
        "stable_aware": _pct(sum(r["aware"] == r["gold"] for r in stable), len(stable)),
        "stable_blind": _pct(sum(r["blind"] == r["gold"] for r in stable), len(stable)),
        "all_aware": _pct(sum(r["aware"] == r["gold"] for r in rows), len(rows)),
        "all_blind": _pct(sum(r["blind"] == r["gold"] for r in rows), len(rows)),
        "base": _pct(base_correct, len(groups)),
        "under": len(under),
        "over": len(over),
    }

    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    mode = "rules + semantic" if use_semantic else "rules only"
    md = [
        "# Context-flip evaluation (cycle- and stage-aware triage)",
        "",
        f"Generated {stamp} by `evaluation/run_context_eval.py` ({mode}) on `evaluation/context_flip_cases.yaml`: "
        f"{len(groups)} messages, {len(rows)} message+context items ({len(flip)} flip, {len(stable)} stable).",
        "",
        "| | context-blind | context-aware |",
        "|---|---:|---:|",
        f"| **Flip items** (context changes the correct level) | {summary['flip_blind']} | **{summary['flip_aware']}** |",
        f"| Stable items (context must not change the level) | {summary['stable_blind']} | {summary['stable_aware']} |",
        f"| All items | {summary['all_blind']} | {summary['all_aware']} |",
        "",
        f"Messages with no context (sanity check): {summary['base']}. "
        f"Context-aware errors: {summary['under']} under-triaged (unsafe), {summary['over']} over-triaged.",
        "",
        "## Items",
        "",
        "| id | lang | message | context | gold | blind | aware |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        mark = "" if r["aware"] == r["gold"] else " ✗"
        md.append(f"| {r['id']} | {r['lang']} | {r['text']} | {r['context']} | {r['gold']} | {r['blind']} | {r['aware']}{mark} |")
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    slug = "semantic" if use_semantic else "rules"
    (DOCS_DIR / f"context-flip-{slug}.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    (DOCS_DIR / f"context-flip-{slug}.json").write_text(json.dumps({"summary": summary, "rows": rows}, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\n".join(md[:12]))
    if under or over:
        print("\nErrors:")
        for r in under + over:
            print(f"  {r['id']} [{r['context']}] gold={r['gold']} aware={r['aware']}: {r['text']}")
    print(f"\nwritten to {DOCS_DIR / f'context-flip-{slug}.md'}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-semantic", action="store_true")
    args = parser.parse_args()
    run(not args.no_semantic)
