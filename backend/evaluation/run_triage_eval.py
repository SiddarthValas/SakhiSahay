"""Triage evaluation on evaluation/triage_cases.yaml (150 cases, dev/test split).

    python -m evaluation.run_triage_eval                 # test split: legacy vs rules vs rules+semantic
    python -m evaluation.run_triage_eval --calibrate     # sweep semantic threshold x margin on the DEV split
    python -m evaluation.run_triage_eval --threshold 0.88
    python -m evaluation.run_triage_eval --no-semantic   # rules only (no model download)
    python -m evaluation.run_triage_eval --case-file evaluation/triage_heldout_v4.yaml --freeze-heldout   # once, before scoring
    python -m evaluation.run_triage_eval --case-file evaluation/triage_heldout_v4.yaml                    # scored once, frozen

The test split has been used to fix misses (December audit), so its reruns are regression results written to
triage-results-test-rerun.md. The held-out figure before those fixes stays in triage-results.md.

Compared systems
  legacy     the mid-semester keyword layer (evaluation/legacy_keyword_safety.py); it only
             knows "urgent / not urgent", so it is scored on the binary task only.
  rules      app/triage with the semantic matcher off.
  semantic   app/triage with the multilingual semantic matcher on.

Metrics (urgent = EMERGENCY_NOW or SAME_DAY, the cases where waiting is unsafe)
  urgent recall / precision / false-alarm rate  - binary, comparable across all systems
  EMERGENCY_NOW recall and precision            - exact class
  SAME_DAY recall (exact) and "at least SAME_DAY" recall
  under-triage rate                             - predicted LESS urgent than the gold label (the unsafe error)
  over-triage rate                              - predicted MORE urgent than the gold label (the annoying error)
  4-class accuracy and macro-F1; per-language urgent recall; confusion matrix.

Reference (not directly comparable - different dataset, language mix and labels):
Jha et al. (CMU, 2026) report 86.7% emergency recall and 89.7% precision, with 95.6%
recall for EMERGENCY NOW and 77.8% for SAME DAY.
"""

from __future__ import annotations

import hashlib
import argparse
import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import yaml

from app.config import BACKEND_DIR, get_settings
from app.triage import LEVEL_RANK, TriageContext, assess
from evaluation.legacy_keyword_safety import screen_question as legacy_screen

EVAL_DIR = Path(__file__).resolve().parent
DOCS_DIR = BACKEND_DIR.parent / "docs" / "evaluation"
LEVELS = ["EMERGENCY_NOW", "SAME_DAY", "SEE_DOCTOR", "ROUTINE"]
URGENT = {"EMERGENCY_NOW", "SAME_DAY"}


HELDOUT = EVAL_DIR / "triage_heldout_v3.yaml"  # default for --freeze-heldout without --case-file (already frozen)


def is_heldout(path: Path) -> bool:
    return path.name.startswith("triage_heldout_") and path.suffix == ".yaml"


def lock_for(path: Path) -> Path:
    return path.with_suffix(".lock")


def _sha256(path: Path) -> str:
    import hashlib

    return hashlib.sha256(path.read_bytes()).hexdigest()


def freeze_heldout(path: Path = HELDOUT) -> None:
    """Record the held-out file's hash. Run once, after the cases are written and BEFORE scoring them."""
    lock = lock_for(path)
    cases = yaml.safe_load(path.read_text(encoding="utf-8")).get("cases") or []
    if len(cases) < 40:
        raise SystemExit(f"Only {len(cases)} cases. Write at least 40 (aim for 60+) before freezing.")
    bad = [c.get("id") for c in cases if c.get("label") not in LEVELS or c.get("lang") not in {"en", "hi", "hinglish"} or not c.get("text")]
    if bad:
        raise SystemExit(f"Fix these cases first (missing text, unknown label or language): {bad}")
    if lock.exists():
        raise SystemExit("Already frozen. A frozen held-out set must not be edited or re-frozen.")
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lock.write_text(f"{_sha256(path)}  {len(cases)} cases  frozen {stamp}\n", encoding="utf-8")
    print(f"Frozen {len(cases)} cases. Commit {lock.name} together with the case file.")


def check_frozen(path: Path) -> None:
    lock = lock_for(path)
    if not lock.exists():
        raise SystemExit(f"Freeze the held-out set first: python -m evaluation.run_triage_eval --case-file {path.relative_to(BACKEND_DIR) if path.is_relative_to(BACKEND_DIR) else path} --freeze-heldout")
    if lock.read_text(encoding="utf-8").split()[0] != _sha256(path):
        raise SystemExit(f"{path.name} changed after it was frozen, so it is no longer held out.")


def load_cases() -> list[dict]:
    return yaml.safe_load((EVAL_DIR / "triage_cases.yaml").read_text(encoding="utf-8"))["cases"]


def _ctx(case: dict) -> TriageContext | None:
    c = case.get("context")
    if not c:
        return None
    return TriageContext(
        pregnant=c.get("pregnant"),
        postpartum=bool(c.get("postpartum", False)),
        period_late_days=c.get("period_late_days"),
    )


def predict(cases: list[dict], system: str, threshold: float | None = None, margin: float | None = None) -> list[dict]:
    rows = []
    for case in cases:
        if system == "legacy":
            urgent = legacy_screen(case["text"]).level == "urgent"
            rows.append({**case, "pred": "URGENT" if urgent else "NOT_URGENT", "pred_category": None, "signals": []})
            continue
        # Every switch is set explicitly per column, so a column never silently includes a classifier the app
        # happens to have turned on (external audit, December).
        r = assess(case["text"], _ctx(case), use_semantic=system in ("semantic", "offline"), threshold=threshold, margin=margin,
                   use_learned=system == "offline", use_llm=False)
        rows.append(
            {
                **case,
                "pred": r.level,
                "pred_category": r.category,
                "signals": [f"{h.signal}:{h.source}" for h in r.signals],
            }
        )
    return rows


def _pct(n: int, d: int) -> str:
    return f"{100 * n / d:.1f}% ({n}/{d})" if d else "n/a"


def metrics(rows: list[dict]) -> dict:
    gold_urgent = [r for r in rows if r["label"] in URGENT]
    gold_not = [r for r in rows if r["label"] not in URGENT]
    is_legacy = rows and rows[0]["pred"] in ("URGENT", "NOT_URGENT")

    def pred_urgent(r: dict) -> bool:
        return r["pred"] == "URGENT" if is_legacy else r["pred"] in URGENT

    tp = sum(1 for r in gold_urgent if pred_urgent(r))
    fp = sum(1 for r in gold_not if pred_urgent(r))
    m: dict = {
        "n": len(rows),
        "urgent_recall": _pct(tp, len(gold_urgent)),
        "urgent_precision": _pct(tp, tp + fp),
        "false_alarm_rate": _pct(fp, len(gold_not)),
        "urgent_recall_by_lang": {},
        "_tp": tp,
        "_fp": fp,
    }
    by_lang: dict[str, list[dict]] = defaultdict(list)
    for r in gold_urgent:
        by_lang[r["lang"]].append(r)
    for lang in ("en", "hi", "hinglish"):
        sub = by_lang.get(lang, [])
        m["urgent_recall_by_lang"][lang] = _pct(sum(1 for r in sub if pred_urgent(r)), len(sub))
    if is_legacy:
        return m

    def recall(level: str) -> str:
        sub = [r for r in rows if r["label"] == level]
        return _pct(sum(1 for r in sub if r["pred"] == level), len(sub))

    def precision(level: str) -> str:
        sub = [r for r in rows if r["pred"] == level]
        return _pct(sum(1 for r in sub if r["label"] == level), len(sub))

    same_day = [r for r in rows if r["label"] == "SAME_DAY"]
    under = [r for r in rows if LEVEL_RANK[r["pred"]] < LEVEL_RANK[r["label"]]]
    over = [r for r in rows if LEVEL_RANK[r["pred"]] > LEVEL_RANK[r["label"]]]
    correct = sum(1 for r in rows if r["pred"] == r["label"])

    f1s = []
    for level in LEVELS:
        tp_l = sum(1 for r in rows if r["pred"] == level and r["label"] == level)
        p_n = sum(1 for r in rows if r["pred"] == level)
        g_n = sum(1 for r in rows if r["label"] == level)
        p = tp_l / p_n if p_n else 0.0
        rc = tp_l / g_n if g_n else 0.0
        f1s.append(2 * p * rc / (p + rc) if p + rc else 0.0)

    cat_rows = [r for r in rows if r.get("category") and r["pred"] == r["label"]]
    m.update(
        {
            "emergency_recall": recall("EMERGENCY_NOW"),
            "emergency_precision": precision("EMERGENCY_NOW"),
            "same_day_recall_exact": recall("SAME_DAY"),
            "same_day_recall_at_least": _pct(sum(1 for r in same_day if r["pred"] in URGENT), len(same_day)),
            "under_triage_rate": _pct(len(under), len(rows)),
            "over_triage_rate": _pct(len(over), len(rows)),
            "accuracy": _pct(correct, len(rows)),
            "macro_f1": f"{sum(f1s) / len(f1s):.3f}",
            "category_accuracy": _pct(sum(1 for r in cat_rows if r["pred_category"] == r["category"]), len(cat_rows)),
            "confusion": {g: dict(Counter(r["pred"] for r in rows if r["label"] == g)) for g in LEVELS},
            "under_triaged": [f"{r['id']} [{r['lang']}] gold={r['label']} pred={r['pred']}: {r['text']}" for r in under],
            "over_triaged": [f"{r['id']} [{r['lang']}] gold={r['label']} pred={r['pred']}: {r['text']}" for r in over],
        }
    )
    return m


def calibrate(cases: list[dict]) -> list[tuple[float, float, dict]]:
    """Sweep threshold x margin on DEV. Pick the best urgent F1, then the fewest over-triaged cases."""
    dev = [c for c in cases if c["split"] == "dev"]
    n_urgent = sum(1 for c in dev if c["label"] in URGENT)
    out = []
    for margin in (0.0, 0.01, 0.02, 0.03, 0.04, 0.05):
        for t in [round(0.78 + 0.01 * i, 2) for i in range(18)]:
            rows = predict(dev, "semantic", threshold=t, margin=margin)
            m = metrics(rows)
            tp, fp = m["_tp"], m["_fp"]
            f1 = 2 * tp / (2 * tp + fp + (n_urgent - tp)) if tp else 0.0
            m["urgent_f1"] = round(f1, 3)
            m["_over"] = sum(1 for r in rows if LEVEL_RANK[r["pred"]] > LEVEL_RANK[r["label"]])
            m["_under"] = sum(1 for r in rows if LEVEL_RANK[r["pred"]] < LEVEL_RANK[r["label"]])
            out.append((t, margin, m))
    return out


def _md_table(results: dict[str, dict], split: str) -> list[str]:
    cols = list(results)
    lines = [f"| metric ({split} split) | " + " | ".join(cols) + " |", "|---|" + "---:|" * len(cols)]
    keys = [
        ("urgent_recall", "Urgent recall (EMERGENCY+SAME_DAY)"),
        ("urgent_precision", "Urgent precision"),
        ("false_alarm_rate", "False-alarm rate (non-urgent flagged urgent)"),
        ("emergency_recall", "EMERGENCY_NOW recall"),
        ("emergency_precision", "EMERGENCY_NOW precision"),
        ("same_day_recall_exact", "SAME_DAY recall (exact)"),
        ("same_day_recall_at_least", "SAME_DAY recall (>= SAME_DAY)"),
        ("under_triage_rate", "Under-triage rate (unsafe)"),
        ("over_triage_rate", "Over-triage rate"),
        ("accuracy", "4-class accuracy"),
        ("macro_f1", "4-class macro-F1"),
        ("category_accuracy", "Category correct (when level correct)"),
    ]
    for key, label in keys:
        lines.append(f"| {label} | " + " | ".join(str(results[c].get(key, "-")) for c in cols) + " |")
    for lang in ("en", "hi", "hinglish"):
        lines.append(f"| Urgent recall - {lang} | " + " | ".join(results[c]["urgent_recall_by_lang"][lang] for c in cols) + " |")
    return lines


def code_fingerprint() -> str:
    """No git history in this folder, so the triage code and model files are hashed to identify the version."""
    h = hashlib.sha256()
    root = Path(__file__).resolve().parents[1] / "app" / "triage"
    for f in sorted([*root.glob("*.py"), *root.glob("*.json")]):
        h.update(f.name.encode() + f.read_bytes())
    return h.hexdigest()[:12]


def run_config() -> str:
    st = get_settings()
    return (f"triage code `{code_fingerprint()}`; columns set their own switches (rules: no semantic, no classifier, "
            f"no language model; rules + semantic: semantic only; deployed offline: semantic + embedding classifier); "
            f"no language model in any column (that comparison is docs/evaluation/triage-comparison*.md).")


def run(
    split: str,
    use_semantic: bool,
    threshold: float | None,
    margin: float | None,
    do_calibrate: bool,
    case_file: Path | None = None,
) -> None:
    settings = get_settings()
    if case_file is not None and is_heldout(case_file):
        check_frozen(case_file)
    cases = load_cases() if case_file is None else yaml.safe_load(case_file.read_text(encoding="utf-8"))["cases"]
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    md = [
        "# Triage evaluation",
        "",
        f"Generated {stamp} by `evaluation/run_triage_eval.py`.",
        (
            "Original benchmark with team labels. Known misses were inspected for the audit fixes, so current "
            "scores on it are regression results."
            if case_file is None
            else f"Separate case file: `{case_file.name}` ({len(cases)} cases). These synthetic labels are proposed "
            "from the references in each case and still need independent clinical review."
        ),
        "",
    ]

    if do_calibrate:
        sweep = calibrate(cases)
        # Ties: prefer the stricter (higher) threshold and the smaller margin - when dev cannot tell settings apart,
        # the stricter one limits false alarms on unseen messages.
        best_t, best_mg, _ = max(sweep, key=lambda r: (r[2]["urgent_f1"], -r[2]["_under"], -r[2]["_over"], -r[1], r[0]))
        md += [
            "## Semantic calibration (dev split): threshold x margin",
            "",
            "Best threshold per margin (by dev urgent F1, then fewest under-triaged, then fewest over-triaged, then the stricter threshold).",
            "",
            "| margin | threshold | urgent recall | false alarms | under-triaged | over-triaged | urgent F1 |",
            "|---:|---:|---:|---:|---:|---:|---:|",
        ]
        for mg in sorted({r[1] for r in sweep}):
            t, _, m = max((r for r in sweep if r[1] == mg), key=lambda r: (r[2]["urgent_f1"], -r[2]["_under"], -r[2]["_over"], r[0]))
            md.append(f"| {mg:.2f} | {t:.2f} | {m['urgent_recall']} | {m['false_alarm_rate']} | {m['_under']} | {m['_over']} | {m['urgent_f1']} |")
        md += [
            "",
            f"Chosen: **threshold {best_t:.2f}, margin {best_mg:.2f}**. Set `TRIAGE_SEMANTIC_THRESHOLD={best_t:.2f}` and "
            f"`TRIAGE_SEMANTIC_MARGIN={best_mg:.2f}` in backend/.env.",
            "",
        ]
        threshold, margin = best_t, best_mg
        print("\n".join(md[6:]))

    selected = cases if case_file is not None else [c for c in cases if split == "all" or c["split"] == split]
    report_label = split if case_file is None else "audit cases"
    results: dict[str, dict] = {"legacy keyword": metrics(predict(selected, "legacy")), "rules": metrics(predict(selected, "rules"))}
    raw = {"rules": predict(selected, "rules")}
    if use_semantic:
        t = threshold if threshold is not None else settings.triage_semantic_threshold
        mg = margin if margin is not None else settings.triage_semantic_margin
        raw["semantic"] = predict(selected, "semantic", threshold=t, margin=mg)
        results[f"rules + semantic (t={t:.2f}, m={mg:.2f})"] = metrics(raw["semantic"])
        raw["offline"] = predict(selected, "offline", threshold=t, margin=mg)
        results["deployed offline: + embedding classifier"] = metrics(raw["offline"])

    md += [f"Configuration: {run_config()}", ""]
    md += ["## Results", ""] + _md_table(results, report_label) + [
        "",
        "Legacy keyword layer only distinguishes urgent / not urgent, so it has no 4-level metrics.",
        "",
        "Reference, not directly comparable (different data, languages and labels): Jha et al. (CMU, 2026) report "
        "86.7% emergency recall, 89.7% precision, 95.6% EMERGENCY NOW recall and 77.8% SAME DAY recall.",
        "",
    ]
    best_name = list(results)[-1]
    best = results[best_name]
    md += [f"## Error analysis - {best_name}", "", f"Under-triaged ({len(best['under_triaged'])}) - the unsafe errors:", ""]
    md += [f"- {line}" for line in best["under_triaged"]] or ["- none"]
    md += ["", f"Over-triaged ({len(best['over_triaged'])}):", ""]
    md += [f"- {line}" for line in best["over_triaged"]] or ["- none"]
    md += ["", "### Confusion matrix (rows = gold, columns = predicted)", "", "| gold \\ pred | " + " | ".join(LEVELS) + " |", "|---|" + "---:|" * 4]
    for g in LEVELS:
        md.append(f"| {g} | " + " | ".join(str(best["confusion"][g].get(p, 0)) for p in LEVELS) + " |")

    if case_file and case_file.name == "triage_audit_cases.yaml":
        md[3] = "Previously inspected 13-case audit, now used for regression. The original pre-repair report is preserved."
    # docs/evaluation/triage-results.md is the held-out test result recorded BEFORE the December audit fixes
    # (43/50 urgent). The test split was then used to fix misses, so reruns are regression results and go
    # to their own file; the original record is never overwritten.
    stem = f"triage-results-{split}-rerun" if case_file is None else f"{case_file.stem.replace('_', '-')}-results"
    if case_file and case_file.name == "triage_audit_cases.yaml":
        stem += "-regression"
    # A held-out set is scored once. Later runs (after fixes informed by its errors) never overwrite that record.
    if case_file and is_heldout(case_file) and (DOCS_DIR / f"{stem}.md").exists():
        stem += "-after-fixes"
        md[3] = ("Rerun after the December rule fixes. Those fixes were made on separate practice cases, but they target "
                 "error types this set exposed, so this is no longer a held-out result. The first, held-out run is kept in "
                 f"`{stem.removesuffix('-after-fixes')}.md`.")
    (DOCS_DIR / f"{stem}.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    (DOCS_DIR / f"{stem}.json").write_text(
        json.dumps({"metrics": {k: {kk: vv for kk, vv in v.items() if not kk.startswith("_")} for k, v in results.items()}, "predictions": raw}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print("\n".join(_md_table(results, report_label)))
    print(f"\nwritten to {DOCS_DIR / f'{stem}.md'}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=["dev", "test", "all"], default="test")
    parser.add_argument("--no-semantic", action="store_true", help="rules only; no embedding model needed")
    parser.add_argument("--threshold", type=float, default=None)
    parser.add_argument("--margin", type=float, default=None)
    parser.add_argument("--calibrate", action="store_true", help="sweep the semantic threshold on the dev split first")
    parser.add_argument("--case-file", type=Path, help="score a separate labelled case file without calibration")
    parser.add_argument("--freeze-heldout", action="store_true", help="hash evaluation/triage_heldout_v3.yaml before its first run")
    args = parser.parse_args()
    if args.freeze_heldout:
        freeze_heldout(args.case_file or HELDOUT)
        raise SystemExit(0)
    if args.case_file and args.calibrate:
        parser.error("Calibration uses the original development split only.")
    run(args.split, not args.no_semantic, args.threshold, args.margin, args.calibrate, args.case_file)
