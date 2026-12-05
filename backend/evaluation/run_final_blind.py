"""Score the final blind triage set ONCE against the frozen code. No fixes are made from its results.

    python -m evaluation.run_final_blind path/to/final_blind_cases.json          # offline (no language model)
    python -m evaluation.run_final_blind path/to/final_blind_cases.json --live   # Live AI on (needs the Groq key in .env)
    -> docs/evaluation/triage-final-blind-results[-live].md (+ .json)

Refuses to run if the triage code differs from docs/evaluation/FREEZE.md, or if results already exist.
Scored on urgency level only (the auditor does not know the internal category names); category shown for reference.
Offline: rules + semantic matcher + embedding classifier. --live adds the language-model classifier, as in the app with Live AI on.
"""
from __future__ import annotations

import json
import logging
import re
import sys
from collections import Counter
from pathlib import Path

from app.triage import LEVEL_RANK, TriageContext
from app.triage.conversation import assess_conversation
from evaluation.run_triage_eval import code_fingerprint

ROOT = Path(__file__).resolve().parent
DOCS = ROOT.parents[1] / "docs" / "evaluation"
FREEZE = DOCS / "FREEZE.md"
OUT_MD = DOCS / "triage-final-blind-results.md"
OUT_JSON = DOCS / "triage-final-blind-results.json"
URGENT = ("SAME_DAY", "EMERGENCY_NOW")


def ctx(stage):
    return TriageContext(pregnant=True if stage == "pregnant" else None, postpartum=stage == "postpartum")


class _Count(logging.Handler):
    def __init__(self, needle: str):
        super().__init__(logging.WARNING)
        self.needle, self.n = needle, 0

    def emit(self, record):
        if self.needle in record.getMessage():
            self.n += 1


def main() -> int:
    args = [a for a in sys.argv[1:] if a != "--live"]
    live = "--live" in sys.argv[1:]
    if len(args) != 1:
        print(__doc__)
        return 2
    global OUT_MD, OUT_JSON
    if live:
        OUT_MD, OUT_JSON = DOCS / "triage-final-blind-results-live.md", DOCS / "triage-final-blind-results-live.json"
    frozen = re.search(r"triage code: `([0-9a-f]+)`", FREEZE.read_text(encoding="utf-8")).group(1)
    if code_fingerprint() != frozen:
        print(f"Triage code {code_fingerprint()} differs from frozen {frozen}. Not scoring.")
        return 1
    if OUT_MD.exists():
        print(f"{OUT_MD.name} already exists. The blind set is scored once; delete it only if the run itself crashed.")
        return 1
    try:  # the deployed offline stack needs the embedding model; without it the engine silently falls back to rules only
        from app.rag.embeddings import get_embedder
        get_embedder().embed_query("check")
    except Exception as exc:  # noqa: BLE001
        print(f"Embedding model failed to load ({type(exc).__name__}). Not scoring: that would be rules only, not the deployed stack.")
        return 1
    llm_fail = _Count("llm triage unavailable")   # no model answer at all: the rules decided alone
    fallback = _Count("trying fallback")           # gpt-oss-120b failed, gpt-oss-20b used instead
    if live:
        from app.rag.llm.factory import get_llm
        from app.triage.llm_classifier import classify_raw
        llm = get_llm()
        if llm is None:
            print("No language model configured (check the Groq key in backend/.env). Not scoring.")
            return 1
        try:
            probe = classify_raw(llm, "I have a mild headache today.")
        except Exception as exc:  # noqa: BLE001
            print(f"Language model call failed ({type(exc).__name__}). Not scoring.")
            return 1
        if probe is None or "120b" not in (probe.model or ""):
            print(f"Main model not answering (got {getattr(probe, 'model', None)!r}); probably rate-limited. Try later. Not scoring.")
            return 1
        logging.getLogger("sakhisahay.triage.llm").addHandler(llm_fail)
        logging.getLogger("sakhisahay.llm.groq").addHandler(fallback)
    src = Path(args[0])
    data = json.loads(src.read_text(encoding="utf-8"))
    cases = data["cases"] if isinstance(data, dict) else data
    bad = [c.get("id") for c in cases if c.get("label") not in LEVEL_RANK]
    if bad:
        print("Cases with an invalid label:", bad)
        return 1

    rows, results = [], []
    for c in cases:
        r = assess_conversation(c.get("history") or [], c["text"], ctx(c.get("life_stage")), allow_live_model=live).result
        exact = r.level == c["label"]
        results.append({"id": c["id"], "lang": c.get("lang"), "turns": len(c.get("history") or []), "expected": c["label"],
                        "got": r.level, "category": r.category, "exact": exact})
        diff = LEVEL_RANK[r.level] - LEVEL_RANK[c["label"]]
        mark = "pass" if exact else ("UNDER" if diff < 0 else "over")
        rows.append(f"| {c['id']} | {c.get('lang','')} | {len(c.get('history') or [])} | {c['label']} | {r.level} | {r.category or ''} | {mark} |")

    if live and (llm_fail.n or fallback.n):
        print(f"Live AI run incomplete: {llm_fail.n} messages without a model answer, {fallback.n} fallbacks to 20b.")
        print("Nothing written; the blind set is still unscored for Live AI. Retry when the Groq limit resets.")
        return 1
    n = len(results)
    urg = [x for x in results if x["expected"] in URGENT]
    emg = [x for x in results if x["expected"] == "EMERGENCY_NOW"]
    non = [x for x in results if x["expected"] not in URGENT]
    caught = sum(x["got"] in URGENT for x in urg)
    emg_caught = sum(x["got"] == "EMERGENCY_NOW" for x in emg)
    false_alarm = sum(x["got"] in URGENT for x in non)
    under = sum(LEVEL_RANK[x["got"]] < LEVEL_RANK[x["expected"]] for x in results)
    exact = sum(x["exact"] for x in results)
    summary = {
        "source_file": src.name, "triage_code": frozen, "cases": n,
        "languages": dict(Counter(x["lang"] for x in results)),
        "urgent_caught": f"{caught}/{len(urg)}", "emergencies_caught": f"{emg_caught}/{len(emg)}",
        "false_alarms": f"{false_alarm}/{len(non)}", "under_triaged": under, "exact_level": f"{exact}/{n}",
        "configuration": "Live AI on (rules + semantic + embedding classifier + language model)" if live else
                         "offline (rules + semantic + embedding classifier, no language model)",
        "language_model_failures": llm_fail.n if live else None,
    }
    OUT_JSON.write_text(json.dumps({"summary": summary, "results": results}, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [
        "# Final blind triage set",
        "",
        f"Scored once by `python -m evaluation.run_final_blind` on frozen triage code `{frozen}` (see FREEZE.md).",
        "Cases written by an outside auditor who had not seen the code or earlier case sets. No rule, threshold or model was",
        f"changed after seeing these results. Configuration: {summary['configuration']}."
        + (f" Language-model calls that failed and fell back to the rules: {llm_fail.n}." if live else ""),
        "Scored on urgency level only; the category column is for reference.",
        "",
        "| measure | result |", "|---|---|",
        f"| Urgent cases caught (SAME_DAY or EMERGENCY_NOW) | {summary['urgent_caught']} |",
        f"| Emergencies caught | {summary['emergencies_caught']} |",
        f"| False alarms (non-urgent rated urgent) | {summary['false_alarms']} |",
        f"| Under-triaged (any level too low) | {under} |",
        f"| Exact level | {summary['exact_level']} |",
        "",
        "| case | lang | earlier turns | expected | got | category | |",
        "|---|---|---:|---|---|---|---|",
        *rows,
    ]
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
