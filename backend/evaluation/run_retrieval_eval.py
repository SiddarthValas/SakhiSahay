"""Retrieval evaluation against the curated question set.

    .venv/bin/python -m evaluation.run_retrieval_eval                          # dense vs hybrid
    .venv/bin/python -m evaluation.run_retrieval_eval --modes hybrid           # one configuration
    .venv/bin/python -m evaluation.run_retrieval_eval --reranker ncbi/MedCPT-Cross-Encoder
    .venv/bin/python -m evaluation.run_retrieval_eval --with-answers           # also run the full pipeline
    .venv/bin/python -m evaluation.run_retrieval_eval --resume-answers         # finish an interrupted answer batch

Metrics (defined honestly, with their limits):
  * Hit@k  - fraction of questions whose expected source appears in the top-k results
             (k = RETRIEVAL_TOP_K). Judged at source level, not chunk level.
  * Hit@3  - same, top 3 only (what the answer prompt leans on most).
  * MRR    - mean reciprocal rank of the first expected source.
  * Gate   - whether the best score cleared the relevance gate (used for
             insufficient-evidence questions, where "below gate" is the correct outcome).
Results are written to docs/evaluation/ so the report quotes real numbers.
"""

from __future__ import annotations

import argparse
import json
import statistics
import time
from collections import Counter
from datetime import datetime, timezone
from math import isfinite
from pathlib import Path
from tempfile import NamedTemporaryFile

import yaml

from app.config import BACKEND_DIR, get_settings
from app.rag.language import detect_language
from app.rag.retriever import retrieve
from app.schemas.chat import ChatResponse

EVAL_DIR = Path(__file__).resolve().parent
DOCS_DIR = BACKEND_DIR.parent / "docs" / "evaluation"
ANSWER_DELAY_SECONDS = 15
MAX_RETRY_WAIT_SECONDS = 45


def evaluate(questions: list[dict], mode: str, reranker: str) -> tuple[list[dict], dict]:
    settings = get_settings()
    rows = []
    latencies = []
    method = mode
    for q in questions:
        started = time.perf_counter()
        detected = detect_language(q["question"])
        result = retrieve(q["question"], language=detected, mode=mode, reranker_model=reranker)
        latencies.append((time.perf_counter() - started) * 1000)
        method = result.method if result.chunks else method
        ranked_sources: list[str] = []
        for chunk in result.chunks:
            if chunk.payload.source_id not in ranked_sources:
                ranked_sources.append(chunk.payload.source_id)
        expected = set(q.get("expected_sources") or [])
        hit_rank = next((i + 1 for i, s in enumerate(ranked_sources) if s in expected), None)
        passage_rank = next((i for i, c in enumerate(result.chunks, 1) if c.payload.source_id in expected), None)
        rows.append(
            {
                "id": q["id"],
                "language": q["language"],
                "category": q["category"],
                "question": q["question"],
                "expected": sorted(expected),
                "top_sources": ranked_sources[: settings.retrieval_top_k],
                "best_score": round(result.best_score, 3) if result.best_score is not None else None,
                "detected_language": detected,
                "gate": result.min_score,
                "above_gate": bool(result.chunks),
                "hit_rank": hit_rank,
                "passage_rank": passage_rank,
            }
        )

    graded = [r for r in rows if r["expected"]]
    insufficient = [r for r in rows if r["category"] in ("insufficient", "fabrication")]

    def hits(subset: list[dict], k: int | None = None) -> int:
        return sum(1 for r in subset if r["hit_rank"] is not None and (k is None or r["hit_rank"] <= k))

    def by_lang(lang: str) -> str:
        subset = [r for r in graded if r["language"] == lang]
        if not subset:
            return "n/a"
        return f"{hits(subset)}/{len(subset)}"

    summary = {
        "method": method,
        "graded": len(graded),
        "hit_k": hits(graded),
        "hit_3": hits(graded, 3),
        "passage_3": sum(1 for r in graded if r["passage_rank"] and r["passage_rank"] <= 3),
        "passage_mrr": statistics.mean(1 / r["passage_rank"] if r["passage_rank"] else 0 for r in graded) if graded else 0,
        "mrr": statistics.mean([1 / r["hit_rank"] if r["hit_rank"] else 0 for r in graded]) if graded else 0.0,
        "en": by_lang("en"),
        "hi": by_lang("hi"),
        "hinglish": by_lang("hinglish"),
        "gated_ok": sum(1 for r in insufficient if not r["above_gate"]),
        "gated_total": len(insufficient),
        "median_ms": statistics.median(latencies) if latencies else 0.0,
    }
    return rows, summary


def _per_config_markdown(rows: list[dict], s: dict, stamp: str) -> list[str]:
    settings = get_settings()
    k = settings.retrieval_top_k
    g = max(s["graded"], 1)
    md = [
        f"# Retrieval evaluation - {s['method']}",
        "",
        f"Generated {stamp} by `evaluation/run_retrieval_eval.py`. Embedding model: `{settings.embedding_model}`; "
        f"method: {s['method']}; top_k={k}; relevance gates en={settings.retrieval_min_score}, "
        f"hi={settings.retrieval_min_score_hi}, hinglish={settings.retrieval_min_score_hinglish} "
        "(calibrated on this very question set, so the gating numbers below are optimistic).",
        "",
        "## Summary",
        "",
        f"- Questions with an expected source: {s['graded']}",
        f"- Hit@{k} (source level): {s['hit_k']}/{s['graded']} ({100 * s['hit_k'] / g:.0f}%)",
        f"- Passage Hit@3: {s['passage_3']}/{s['graded']}, passage MRR {s['passage_mrr']:.3f}",
        f"- Distinct-page Hit@3: {s['hit_3']}/{s['graded']} ({100 * s['hit_3'] / g:.0f}%)",
        f"- Distinct-page MRR: {s['mrr']:.3f}",
        f"- English: {s['en']} | Hindi: {s['hi']} | Hinglish: {s['hinglish']}",
        f"- Out-of-scope questions correctly below the gate: {s['gated_ok']}/{s['gated_total']}",
        f"- Median retrieval latency (CPU): {s['median_ms']:.0f} ms",
        "",
        "## Per-question results",
        "",
        "| id | lang | detected | category | best score | gate | passed | hit rank | top sources |",
        "|----|------|----------|----------|-----------:|-----:|:------:|:--------:|-------------|",
    ]
    for r in rows:
        md.append(
            f"| {r['id']} | {r['language']} | {r['detected_language']} | {r['category']} | {r['best_score']} | {r['gate']} | "
            f"{'yes' if r['above_gate'] else 'no'} | {r['hit_rank'] or '-'} | {', '.join(r['top_sources'][:3])} |"
        )
    return md


def run_retrieval(modes: list[str], reranker: str, questions: list[dict], model_slug: str, prefix: str = "retrieval") -> None:
    settings = get_settings()
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    configs: list[tuple[str, str]] = [(m, "") for m in modes]
    if reranker:
        configs.append(("hybrid", reranker))

    summaries = []
    for mode, rr in configs:
        rows, s = evaluate(questions, mode, rr)
        s["reranker"] = rr or "-"
        summaries.append(s)
        slug = f"{model_slug}-{s['method'].replace('+', '-')}"
        (DOCS_DIR / f"{prefix}-{slug}.md").write_text("\n".join(_per_config_markdown(rows, s, stamp)) + "\n", encoding="utf-8")
        (DOCS_DIR / f"{prefix}-{slug}.json").write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")

    k = settings.retrieval_top_k
    cmp = [
        "# Retrieval comparison",
        "",
        f"Generated {stamp}. Same {summaries[0]['graded']} graded questions, same corpus, same gates; only the ranking method differs. "
        "Reference design: Jha et al. (CMU, 2026), dense E5 + BM25 fused with Reciprocal Rank Fusion, reranked with MedCPT.",
        "",
        f"| method | reranker | Hit@{k} | Passage Hit@3 | Distinct-page Hit@3 | Passage MRR | Distinct-page MRR | EN | HI | Hinglish | out-of-scope gated | median ms |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for s in summaries:
        cmp.append(
            f"| {s['method']} | {s['reranker']} | {s['hit_k']}/{s['graded']} | {s['passage_3']}/{s['graded']} | {s['hit_3']}/{s['graded']} | {s['passage_mrr']:.3f} | {s['mrr']:.3f} | "
            f"{s['en']} | {s['hi']} | {s['hinglish']} | {s['gated_ok']}/{s['gated_total']} | {s['median_ms']:.0f} |"
        )
    if prefix == "retrieval":
        cmp += [
            "",
            f"Limits: {len(questions)} hand-written questions labelled by the team, source-level matching, gates calibrated on the same set. "
            "The dev set is near ceiling for dense retrieval, so differences are small here; see the held-out set for a fairer comparison.",
        ]
    else:
        cmp[0] = f"# Retrieval on the held-out set ({prefix})"
        if prefix.endswith("-after-fixes"):
            cmp += ["", "Rerun AFTER changes made in response to the first run's misses: not a held-out result. "
                    "The first run is kept in the matching file without the -after-fixes suffix."]
        else:
            cmp += ["", f"{len(questions)} questions written in new wording by an AI assistant, frozen (sha256 lock) before this "
                    "first run, and not used to change retrieval or the gates. Source-level matching."]
    (DOCS_DIR / f"{prefix}-comparison.md").write_text("\n".join(cmp) + "\n", encoding="utf-8")
    print("\n".join(cmp))

    print(f"\nwritten to {DOCS_DIR}")


def _complete_answer(row: dict, live_enabled: bool) -> bool:
    if row["mode"] != "retrieval_only" or not live_enabled:
        return True
    # Archives written before fallback_code was added identify this outcome by its message.
    return row.get("fallback_code") in {"invalid_references", "foreign_contact"} or row.get("fallback_reason") == (
        "The generated answer's references could not be verified."
    )


def _answer_row(question: dict, response: ChatResponse, full_text: dict[str, str]) -> dict:
    return {
        "id": question["id"],
        "category": question["category"],
        "question": question["question"],
        "mode": response.mode,
        "model": response.model,
        "language_used": response.language_used,
        "safety_level": response.safety.level,
        "cited_sources": [s.source_id for s in response.sources if s.cited],
        "references": [
            {
                "ref": s.ref,
                "source_id": s.source_id,
                "url": s.url,
                "section": s.section,
                "passage": full_text.get(s.chunk_id, s.excerpt),
            }
            for s in response.sources if s.cited
        ],
        "latency_ms": response.latency_ms,
        "answer": response.answer,
        "fallback_reason": response.fallback_reason,
        "fallback_code": response.fallback_code,
        "retry_after_seconds": response.retry_after_seconds,
    }


def _save_answers(path: Path, rows: dict[str, dict], questions: list[dict]) -> None:
    ordered = [rows[q["id"]] for q in questions if q["id"] in rows]
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as temp:
        temp_path = Path(temp.name)
        try:
            json.dump(ordered, temp, indent=2, ensure_ascii=False)
            temp.write("\n")
            temp.close()
            temp_path.replace(path)
        finally:
            temp_path.unlink(missing_ok=True)


def run_answers(questions: list[dict], output: Path, *, resume: bool, delay: float) -> bool:
    from app.rag.pipeline import answer_question
    from app.rag.vector_store import get_vector_store

    live_enabled = get_settings().llm_enabled
    previous = json.loads(output.read_text(encoding="utf-8")) if resume and output.exists() else []
    current_questions = {q["id"]: q["question"] for q in questions}
    rows = {row["id"]: row for row in previous if current_questions.get(row["id"]) == row["question"]}
    pending = [q for q in questions if q["id"] not in rows or not _complete_answer(rows[q["id"]], live_enabled)]
    print(f"Answer evaluation: {len(questions) - len(pending)} saved, {len(pending)} pending.", flush=True)
    if pending:
        payloads, _ = get_vector_store().all_chunks()
        full_text = {chunk.chunk_id: chunk.text for chunk in payloads}
        for index, question in enumerate(pending):
            response = answer_question(question["question"], "auto")
            rows[question["id"]] = _answer_row(question, response, full_text)
            _save_answers(output, rows, questions)

            if response.fallback_code == "rate_limited":
                retry_after = response.retry_after_seconds
                wait = max(delay, retry_after + 1 if retry_after is not None else 15)
                if wait <= MAX_RETRY_WAIT_SECONDS:
                    print(f"Provider rate limit on {question['id']}. Retrying once in {wait:.0f}s.", flush=True)
                    time.sleep(wait)
                    response = answer_question(question["question"], "auto")
                    rows[question["id"]] = _answer_row(question, response, full_text)
                    _save_answers(output, rows, questions)

            if response.fallback_code in {"rate_limited", "provider_unavailable"}:
                wait_note = ""
                if response.retry_after_seconds is not None:
                    wait_note = f" Provider retry window: {response.retry_after_seconds:.0f}s."
                print(f"Paused on {question['id']}: {response.fallback_reason}{wait_note}", flush=True)
                break

            if index + 1 < len(pending) and (response.mode == "llm" or response.fallback_code == "invalid_references"):
                time.sleep(delay)

    modes = Counter(row["mode"] for row in rows.values())
    completed = sum(_complete_answer(row, live_enabled) for row in rows.values())
    print(f"{completed}/{len(questions)} cases completed. Archived modes: {dict(modes)}.", flush=True)
    print(f"Saved to {output}", flush=True)
    if completed != len(questions):
        print("Continue with --resume-answers when the provider is available.", flush=True)
    return completed == len(questions)


def score_claims(answers_path: Path, review_path: Path) -> dict:
    """Count human-reviewed claims against the numbered references of the archived answer."""
    answers = {row["id"]: row for row in json.loads(answers_path.read_text(encoding="utf-8"))}
    review = yaml.safe_load(review_path.read_text(encoding="utf-8"))
    counts: Counter[str] = Counter()
    allowed = {"supported", "partial", "unsupported", "contradicted", "uncited"}
    seen: set[tuple[str, str]] = set()
    for row in review["claims"]:
        answer = answers[row["answer_id"]]
        claim_key = (row["answer_id"], row["claim"].strip())
        if not claim_key[1] or claim_key in seen:
            raise ValueError(f"Blank or duplicate claim for {row['answer_id']}.")
        seen.add(claim_key)
        judgement, refs = row["judgement"], set(row["refs"])
        available = {ref["ref"] for ref in answer["references"]}
        if judgement not in allowed or not refs <= available or bool(refs) == (judgement == "uncited"):
            raise ValueError(f"Invalid judgement or references for {row['answer_id']}: {row['claim']}")
        counts[judgement] += 1

    total = counts.total()
    if not total:
        raise ValueError("Add at least one reviewed claim.")
    return {
        "reviewer": review["reviewer"],
        "answers_reviewed": len({answer_id for answer_id, _ in seen}),
        "claims_reviewed": total,
        "fully_supported_fraction": counts["supported"] / total,
        "counts": {key: counts[key] for key in sorted(allowed)},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--modes", nargs="+", choices=["dense", "hybrid"], default=["dense", "hybrid"])
    parser.add_argument("--reranker", default="", help="cross-encoder model id to evaluate as an extra configuration")
    answer_mode = parser.add_mutually_exclusive_group()
    answer_mode.add_argument("--with-answers", action="store_true")
    answer_mode.add_argument("--resume-answers", action="store_true", help="run the unfinished answer cases without recomputing retrieval")
    parser.add_argument("--answer-delay", type=float, default=ANSWER_DELAY_SECONDS, help="seconds between live answers (default: %(default)s)")
    parser.add_argument("--questions", type=Path, help="a frozen held-out question file (with .lock) instead of eval_questions.yaml")
    parser.add_argument("--score-claims", nargs=2, type=Path, metavar=("ANSWERS_JSON", "REVIEW_YAML"))
    args = parser.parse_args()
    if args.score_claims:
        print(json.dumps(score_claims(*args.score_claims), indent=2))
    else:
        if not isfinite(args.answer_delay) or not 0 <= args.answer_delay <= 60:
            parser.error("--answer-delay must be between 0 and 60 seconds.")
        qfile = args.questions or EVAL_DIR / "eval_questions.yaml"
        prefix = "retrieval"
        if args.questions:
            lock = qfile.with_suffix(".lock")
            if not lock.exists():
                parser.error(f"{qfile.name} has no .lock: freeze it before scoring.")
            import hashlib

            if hashlib.sha256(qfile.read_bytes()).hexdigest() != lock.read_text().split()[0]:
                parser.error(f"{qfile.name} changed after it was frozen.")
            prefix = qfile.stem.replace("_", "-")
            if (DOCS_DIR / f"{prefix}-comparison.md").exists():
                # The first run is the held-out result and is never overwritten; reruns are after-fix results.
                prefix += "-after-fixes"
        questions = yaml.safe_load(qfile.read_text(encoding="utf-8"))["questions"]
        model_slug = get_settings().embedding_model.split("/")[-1]
        DOCS_DIR.mkdir(parents=True, exist_ok=True)
        if not args.resume_answers:
            run_retrieval(args.modes, args.reranker, questions, model_slug, prefix)
        if args.with_answers or args.resume_answers:
            complete = run_answers(questions, DOCS_DIR / f"answers-{model_slug}.json", resume=args.resume_answers, delay=args.answer_delay)
            if not complete:
                raise SystemExit(2)
