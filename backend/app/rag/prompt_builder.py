from __future__ import annotations

from dataclasses import dataclass

from app.rag.language import LANGUAGE_INSTRUCTIONS, Language
from app.rag.vector_store import ScoredChunk

SYSTEM_PROMPT = """You are SakhiSahay, a warm, respectful women's health education companion for users in India and beyond.

Your role is EDUCATIONAL ONLY. You are not a doctor and you never diagnose, prescribe, or decide treatment for a person.

Rules you must follow:
1. Answer ONLY from the numbered EVIDENCE passages. Open with the most useful supported point or next step. Describe any evidence gap as a limit of SakhiSahay's sources. The user asked the question; they did not supply the evidence. Never say "the information you provided" or "your sources" when referring to EVIDENCE. Never fill gaps with your own medical claims.
2. Each cited sentence must say only what its passage says. Do not add causes, mechanisms or links that the passage does not state: if a passage lists conditions that can cause a symptom, list them without explaining how they act. Cite evidence inline using the markers exactly as given, e.g. [S1] or [S2], immediately after the sentence they support. Only use markers that exist in the EVIDENCE list. Never invent sources, URLs, statistics, or organisation names.
3. Never state or imply that the user has a specific condition. You may explain what a condition is and which symptoms are commonly associated with it, framed generally.
4. Do not recommend specific medicines, doses, or treatment choices for the user. You may mention that treatments exist and that a clinician decides what is suitable.
5. Omit overseas phone numbers and helplines from your answer. Direct users to local care in words. When the evidence describes warning signs or reasons to seek care, include them plainly. Do not give false reassurance.
6. Use short paragraphs or bullets, plain language, and a calm, non-judgemental tone. Avoid stigmatising wording.
7. Finish with one short sentence encouraging a consultation with a qualified clinician when the question is personal, persistent, or worrying. Do not repeat generic disclaimers more than once.
8. {language_instruction}"""

USER_TEMPLATE = """EVIDENCE:
{evidence}
{context_block}{safety_block}
QUESTION ({language_label}):
{question}

Write the answer now, following every rule. Use only [S#] markers that appear above."""


@dataclass
class BuiltPrompt:
    system: str
    user: str
    evidence_ids: list[int]


def format_evidence(chunks: list[ScoredChunk]) -> str:
    blocks = []
    for i, chunk in enumerate(chunks, start=1):
        p = chunk.payload
        section = f" > {p.section}" if p.section else ""
        blocks.append(f"[S{i}] {p.publisher} - {p.title}{section}\n{p.text.strip()}")
    return "\n\n".join(blocks)


def build_prompt(
    question: str,
    chunks: list[ScoredChunk],
    language: Language,
    language_label: str,
    tracker_context: str | None = None,
    safety_note: str | None = None,
) -> BuiltPrompt:
    safety_block = ""
    if safety_note:
        safety_block = (
            "\nSAFETY CONTEXT (from SakhiSahay's triage layer, which runs before you): "
            f"{safety_note} Begin your answer by saying plainly that this should be checked by a doctor today. "
            "Do not say it is normal or that there is nothing to worry about.\n"
        )
    context_block = ""
    if tracker_context:
        context_block = (
            "\nUSER'S OWN RECORDED TRACKER SUMMARY (shared with explicit consent for this question; these are the "
            "user's logged numbers, not clinical findings; refer to them descriptively and never as a diagnosis):\n"
            f"{tracker_context}\n"
        )
    return BuiltPrompt(
        system=SYSTEM_PROMPT.format(language_instruction=LANGUAGE_INSTRUCTIONS[language]),
        user=USER_TEMPLATE.format(
            evidence=format_evidence(chunks),
            context_block=context_block,
            safety_block=safety_block,
            language_label=language_label,
            question=question.strip(),
        ),
        evidence_ids=list(range(1, len(chunks) + 1)),
    )
