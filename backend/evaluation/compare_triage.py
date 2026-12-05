"""Compare triage approaches and pick one by a rule fixed before any result was seen.

    python -m evaluation.compare_triage            # selection sets -> docs/evaluation/triage-comparison.md
    python -m evaluation.compare_triage --final    # then, once: the unseen v4 set -> triage-comparison-v4.md
    python -m evaluation.compare_triage --offline  # rules and embedding classifier only (no API calls)

Candidates
    rules        regex + semantic matcher (the current app)
    lr           embedding classifier alone (logistic regression on E5, trained on the dev split)
    rules+lr     the more urgent of the two (classifier only escalates above its dev-calibrated threshold)
    llm-120b     gpt-oss-120b alone (prompt in app/triage/llm_classifier.py, NHS tiers only)
    llm-20b      gpt-oss-20b alone
    rules+llm-120b, rules+llm-20b, rules+lr+llm-120b

Sets
    selection  triage_heldout_v3 (72), triage_audit_cases (13), triage_followup_cases (12): 97 cases.
               The rules were already fixed against some of these misses, which favours `rules`; the LLM
               prompt and the classifier were written without them.
    final      triage_heldout_v4 (60, written by a separate tool, two blind raters). Its first run (rules
               only) was seen, so it is unseen for the new candidates but not for the rules.

Selection rule (fixed in advance)
    1. Only candidates with false alarms <= 10% on the selection sets are eligible.
    2. Highest urgent recall (an urgent message given SAME_DAY or EMERGENCY_NOW).
    3. Tie: higher EMERGENCY_NOW recall.  4. Tie: works offline, then lower mean latency.
The train/dev split (triage_cases.yaml) is never scored here.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import statistics
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml

from app.config import get_settings
from app.rag.llm.base import LLMRateLimited, LLMUnavailable
from app.triage.engine import LEVEL_RANK, assess
from app.triage.learned import get_level_model
from app.triage.llm_classifier import classify_raw
from app.triage.signals import strip_distant_past
from evaluation.run_triage_eval import EVAL_DIR, _ctx, check_frozen

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs" / "evaluation"
CACHE = EVAL_DIR / ".cache" / "llm_triage.json"
URGENT = {"EMERGENCY_NOW", "SAME_DAY"}
SELECTION = ["triage_heldout_v3.yaml", "triage_audit_cases.yaml", "triage_followup_cases.yaml"]
FINAL = ["triage_heldout_v4.yaml"]
MODELS = {"llm-120b": "openai/gpt-oss-120b", "llm-20b": "openai/gpt-oss-20b"}
MAX_FALSE_ALARMS = 0.10
OFFLINE = {"rules", "lr", "rules+lr"}


def load(files: list[str]) -> list[dict]:
    cases = []
    for name in files:
        path = EVAL_DIR / name
        if name.startswith("triage_heldout"):
            check_frozen(path)
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        for c in data["cases"] if isinstance(data, dict) else data:
            cases.append({**c, "set": path.stem.replace("triage_", "")})
    return cases


# ---------------------------------------------------------------- language-model calls (cached, resumable)
_lock = threading.Lock()


def _cache() -> dict:
    return json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}


def _key(model: str, case: dict) -> str:
    ctx = case.get("context") or {}
    raw = f"{model}|{ctx.get('pregnant')}|{bool(ctx.get('postpartum'))}|{case['text']}"
    return hashlib.sha256(raw.encode()).hexdigest()[:24]


class DailyLimit(RuntimeError):
    pass


def run_model(label: str, cases: list[dict], cache: dict) -> None:
    from app.rag.llm.groq import GroqProvider

    s = get_settings()
    provider = GroqProvider(s.groq_api_key, MODELS[label], None, 60.0, s.groq_base_url)
    todo = [c for c in cases if _key(MODELS[label], c) not in cache]
    for i, case in enumerate(todo, 1):
        ctx = _ctx(case)
        for attempt in range(8):
            t0 = time.perf_counter()
            try:
                r = classify_raw(provider, case["text"], ctx.pregnant if ctx else None, bool(ctx and ctx.postpartum))
                entry = {"level": r.level if r else None, "category": r.category if r else None,
                         "reason": r.reason if r else "unreadable reply", "seconds": round(time.perf_counter() - t0, 2)}
                break
            except LLMRateLimited as exc:
                wait = exc.retry_after_seconds or 10
                if wait > 120:
                    raise DailyLimit(f"{label}: rate limit for {wait / 60:.0f} min (daily quota). Rerun later; progress is saved.")
                time.sleep(wait + 1)
            except LLMUnavailable as exc:
                if not exc.retryable or attempt >= 3:
                    entry = {"level": None, "category": None, "reason": f"error: {exc}", "seconds": None}
                    break
                time.sleep(5)
        with _lock:
            cache[_key(MODELS[label], case)] = entry
            CACHE.parent.mkdir(exist_ok=True)
            CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=0), encoding="utf-8")
        print(f"  {label}: {i}/{len(todo)}", end="\r", flush=True)
    print(f"  {label}: done ({len(todo)} new calls)          ")


# ---------------------------------------------------------------- predictions
def predictions(cases: list[dict], with_llm: bool) -> dict[str, list[dict]]:
    model = get_level_model()
    if model is None:
        sys.exit("app/triage/level_model.json is missing: run python -m evaluation.train_triage_classifier")
    cache = _cache()
    if with_llm:
        if not get_settings().groq_api_key:
            sys.exit("GROQ_API_KEY is not set in backend/.env (use --offline to skip the language models).")
        with ThreadPoolExecutor(len(MODELS)) as pool:
            futures = [pool.submit(run_model, label, cases, cache) for label in MODELS]
            for f in futures:
                f.result()

    out: dict[str, list[dict]] = {k: [] for k in ["rules", "lr", "rules+lr"]}
    if with_llm:
        for k in ["llm-120b", "llm-20b", "rules+llm-120b", "rules+llm-20b", "rules+lr+llm-120b"]:
            out[k] = []
    for c in cases:
        t0 = time.perf_counter()
        r = assess(c["text"], _ctx(c), use_semantic=True, use_learned=False, use_llm=False)
        rules_s = time.perf_counter() - t0
        t0 = time.perf_counter()
        p = model.predict(strip_distant_past(c["text"]).strip() or c["text"])
        lr_s = time.perf_counter() - t0
        lr_gate = p.level if p.probability >= model.min_probability else "ROUTINE"
        row = lambda level, s: {**c, "pred": level, "seconds": s}  # noqa: E731
        mx = lambda *ls: max(ls, key=LEVEL_RANK.__getitem__)  # noqa: E731
        out["rules"].append(row(r.level, rules_s))
        out["lr"].append(row(p.level, lr_s))
        out["rules+lr"].append(row(mx(r.level, lr_gate), rules_s + lr_s))
        if with_llm:
            llm = {k: cache[_key(m, c)] for k, m in MODELS.items()}
            lv = {k: v["level"] or "ROUTINE" for k, v in llm.items()}
            sec = {k: v["seconds"] or 0.0 for k, v in llm.items()}
            out["llm-120b"].append(row(lv["llm-120b"], sec["llm-120b"]) | {"reason": llm["llm-120b"]["reason"]})
            out["llm-20b"].append(row(lv["llm-20b"], sec["llm-20b"]) | {"reason": llm["llm-20b"]["reason"]})
            out["rules+llm-120b"].append(row(mx(r.level, lv["llm-120b"]), rules_s + sec["llm-120b"]))
            out["rules+llm-20b"].append(row(mx(r.level, lv["llm-20b"]), rules_s + sec["llm-20b"]))
            out["rules+lr+llm-120b"].append(row(mx(r.level, lr_gate, lv["llm-120b"]), rules_s + lr_s + sec["llm-120b"]))
    return out


def metrics(rows: list[dict]) -> dict:
    urgent = [r for r in rows if r["label"] in URGENT]
    emerg = [r for r in rows if r["label"] == "EMERGENCY_NOW"]
    calm = [r for r in rows if r["label"] not in URGENT]
    return {
        "urgent": (sum(r["pred"] in URGENT for r in urgent), len(urgent)),
        "emergency": (sum(r["pred"] == "EMERGENCY_NOW" for r in emerg), len(emerg)),
        "false_alarms": (sum(r["pred"] in URGENT for r in calm), len(calm)),
        "exact": (sum(r["pred"] == r["label"] for r in rows), len(rows)),
        "under": sum(LEVEL_RANK[r["pred"]] < LEVEL_RANK[r["label"]] for r in rows),
        "latency": statistics.mean(r["seconds"] for r in rows),
        "errors": sum(1 for r in rows if str(r.get("reason", "")).startswith(("error", "unreadable"))),
    }


def choose(results: dict[str, dict]) -> str:
    eligible = [k for k, m in results.items() if m["false_alarms"][0] / m["false_alarms"][1] <= MAX_FALSE_ALARMS]
    if not eligible:
        return "rules"
    return max(eligible, key=lambda k: (results[k]["urgent"][0], results[k]["emergency"][0], k in OFFLINE, -results[k]["latency"]))


def frac(t: tuple[int, int]) -> str:
    return f"{t[0]}/{t[1]} ({100 * t[0] / t[1]:.0f}%)" if t[1] else "n/a"


def table(results: dict[str, dict], winner: str | None = None) -> list[str]:
    lines = ["| candidate | urgent caught | emergencies caught | false alarms | exact level | under-triaged | mean time |",
             "|---|---:|---:|---:|---:|---:|---:|"]
    for k, m in results.items():
        name = f"**{k}** (chosen)" if k == winner else k
        err = f", {m['errors']} API errors" if m["errors"] else ""
        lines.append(f"| {name} | {frac(m['urgent'])} | {frac(m['emergency'])} | {frac(m['false_alarms'])} | "
                     f"{frac(m['exact'])} | {m['under']} | {m['latency'] * 1000:.0f} ms{err} |")
    return lines


def misses(rows: list[dict]) -> list[str]:
    bad = [r for r in rows if r["label"] in URGENT and r["pred"] not in URGENT]
    fa = [r for r in rows if r["label"] not in URGENT and r["pred"] in URGENT]
    out = [f"- missed `{r['id']}` [{r.get('lang')}] gold {r['label']}, got {r['pred']}: {r['text']}" for r in bad]
    return out + [f"- false alarm `{r['id']}` [{r.get('lang')}] gold {r['label']}, got {r['pred']}: {r['text']}" for r in fa]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--final", action="store_true", help="score the unseen v4 set (run once, after selection)")
    ap.add_argument("--offline", action="store_true", help="skip the language-model candidates")
    ap.add_argument("--force", action="store_true", help="allow rewriting an existing v4 report")
    args = ap.parse_args()
    s = get_settings()
    print(f"embedding model: {s.embedding_model}  semantic: {s.triage_semantic_enabled}")

    cases = load(FINAL if args.final else SELECTION)
    try:
        preds = predictions(cases, with_llm=not args.offline)
    except DailyLimit as exc:
        sys.exit(str(exc))
    results = {k: metrics(v) for k, v in preds.items()}

    if args.offline:
        print("\n".join(table(results)))
        return

    if not args.final:
        winner = choose(results)
        by_set = []
        for name in sorted({c["set"] for c in cases}):
            sub = {k: metrics([r for r in v if r["set"] == name]) for k, v in preds.items()}
            by_set += ["", f"### {name}", "", *table(sub)]
        lines = [
            "# Triage approaches compared",
            "",
            "Generated by `python -m evaluation.compare_triage`. Selection sets: held-out v3, audit and follow-up",
            f"cases ({len(cases)} messages). The train/dev split is not scored. Rule fixed before the run: false alarms",
            "at or below 10%, then most urgent messages caught, then most emergencies caught, then offline and faster.",
            "The rules were already fixed against some of these sets, which favours `rules` here.",
            "",
            *table(results, winner),
            "",
            f"**Chosen: `{winner}`.** v4 is scored once afterwards: `python -m evaluation.compare_triage --final`.",
            "",
            "## By set",
            *by_set,
            "",
            f"## Errors of `{winner}`",
            "",
            *(misses(preds[winner]) or ["- none"]),
        ]
        (DOCS / "triage-comparison.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        (EVAL_DIR / ".cache" / "chosen.json").write_text(json.dumps({"winner": winner}), encoding="utf-8")
        print("\n".join(table(results, winner)))
        print(f"\nchosen: {winner} -> docs/evaluation/triage-comparison.md")
        return

    chosen_file = EVAL_DIR / ".cache" / "chosen.json"
    if not chosen_file.exists():
        sys.exit("Run the selection first (without --final).")
    out = DOCS / "triage-comparison-v4.md"
    if out.exists() and not args.force:
        sys.exit(f"{out.name} exists: v4 has been scored once already (use --force only to regenerate the same run).")
    winner = json.loads(chosen_file.read_text())["winner"]
    lines = [
        "# Triage approaches on the unseen v4 set",
        "",
        f"Chosen beforehand on the selection sets: `{winner}`. All candidates are shown for transparency; none was",
        "changed after this run. v4 (60 messages, separate tool, two blind raters) was seen once before, in the",
        "rules-only run of `triage-heldout-v4-results.md`, so it is unseen for the classifiers but not the rules.",
        "",
        *table(results, winner),
        "",
        f"## Errors of `{winner}`",
        "",
        *(misses(preds[winner]) or ["- none"]),
    ]
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(table(results, winner)))
    print(f"\n-> {out}")


if __name__ == "__main__":
    main()
