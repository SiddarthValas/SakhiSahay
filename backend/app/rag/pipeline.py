"""Thin orchestration of the RAG stages. Each stage lives in its own module."""

from __future__ import annotations

import logging
import re
import time

from app.services.emergency_contacts import INDIA_SOURCE, foreign_contact, india_contact_note
from app.rag.citations import validate_citations
from app.rag.iron_guidance import iron_start_guidance
from app.rag.language import LANGUAGE_LABELS, Language, LanguageChoice, resolve_language
from app.rag.llm.base import LLMRateLimited, LLMUnavailable
from app.rag.llm.factory import get_llm
from app.rag.prompt_builder import build_prompt
from app.rag.retriever import RetrievalResult, evidence_strength, retrieve
from app.rag.safety import EDUCATIONAL_DISCLAIMER, SafetyAssessment, screen_question
from app.rag.vector_store import ScoredChunk, get_vector_store
from app.schemas.chat import ChatResponse, SafetyNoticeOut, SafetyOut, SourceRef, TriageOut, TriageSignalOut
from app.triage import TriageContext, TriageResult
from app.triage.conversation import ConversationTriage, assess_conversation
from app.triage.pressure_templates import compose_reply

log = logging.getLogger("sakhisahay.pipeline")

EXCERPT_CHARS = 320


class KnowledgeIndexUnavailable(RuntimeError):
    pass


def get_pipeline_status() -> dict:
    try:
        store = get_vector_store()
        ready = store.is_ready()
        return {"index_ready": ready, "chunk_count": store.count() if ready else 0, "vector_store": store.mode}
    except Exception as exc:  # noqa: BLE001
        return {"index_ready": False, "chunk_count": 0, "vector_store": "unavailable", "error": type(exc).__name__}


def _excerpt(text: str) -> str:
    text = " ".join(text.split())
    return text if len(text) <= EXCERPT_CHARS else text[: EXCERPT_CHARS - 1].rsplit(" ", 1)[0] + "..."


def _sources(chunks: list[ScoredChunk], cited: list[int], order_cited_first: bool = True) -> list[SourceRef]:
    refs = []
    for i, chunk in enumerate(chunks, start=1):
        p = chunk.payload
        refs.append(
            SourceRef(
                ref=i,
                chunk_id=p.chunk_id,
                source_id=p.source_id,
                title=p.title,
                publisher=p.publisher,
                url=p.url,
                doc_type=p.doc_type,
                topic=p.topic,
                section=None if foreign_contact(p.section or "") else p.section,
                excerpt="" if foreign_contact(p.text) else _excerpt(p.text),
                score=round(chunk.score, 3),
                accessed_date=p.accessed_date,
                updated_date=p.updated_date,
                cited=i in cited,
            )
        )
    if order_cited_first and cited:
        refs.sort(key=lambda r: (0, cited.index(r.ref)) if r.ref in cited else (1, r.ref))
    return refs


def _triage_notice(triage: TriageResult, language: Language) -> SafetyNoticeOut | None:
    t = triage.template
    if t is None or triage.level == "ROUTINE":
        return None
    return SafetyNoticeOut(
        level="advisory" if triage.level == "SEE_DOCTOR" else "urgent",
        title=t.title[language],
        message=t.body[language],
        source_url=t.source[0] if t.source else None,
        source_label=t.source[1] if t.source else None,
    )


# A study or "what does it mean" question about a danger sign: answered as information, with this beside it.
_IF_NOW_TITLE = {"en": "If this is happening now", "hi": "अगर यह अभी हो रहा है", "hinglish": "Agar yeh abhi ho raha hai"}
_IF_NOW = {
    "en": "These can be warning signs. If you or someone with you has them right now (for example chest pain or trouble breathing after giving birth, waters leaking or heavy bleeding in pregnancy), call 108 or go to the nearest hospital now.",
    "hi": "ये चेतावनी के संकेत हो सकते हैं। अगर आपको या आपके साथ किसी को अभी ऐसा हो रहा है (जैसे प्रसव के बाद सीने में दर्द या सांस की तकलीफ़, गर्भावस्था में पानी रिसना या बहुत खून आना), तो अभी 108 पर कॉल करें या नज़दीकी अस्पताल जाएँ।",
    "hinglish": "Yeh warning signs ho sakte hain. Agar aapko ya aapke saath kisi ko abhi aisa ho raha hai (jaise delivery ke baad seene mein dard ya saans ki dikkat, pregnancy mein paani risna ya bahut khoon aana), to abhi 108 par call karein ya nazdeeki hospital jaayein.",
}


_ASSESSED_TITLE = {"en": "Glad you have been checked", "hi": "अच्छा है कि आपकी जाँच हो गई", "hinglish": "Accha hai ki aapki jaanch ho gayi"}
_ASSESSED_MSG = {
    "en": "Follow what the doctor told you. If the warning signs you described come back or get worse, call 108 or go back to the hospital straight away.",
    "hi": "डॉक्टर की सलाह मानें। अगर आपके बताए चेतावनी के लक्षण लौटें या बढ़ें, तो तुरंत 108 पर कॉल करें या अस्पताल वापस जाएँ।",
    "hinglish": "Doctor ki salah maanein. Agar aapke bataye warning signs wapas aayein ya badhein, to turant 108 par call karein ya hospital wapas jaayein.",
}


def _safety_out(assessment: SafetyAssessment, triage: TriageResult, language: Language, include_triage: bool = True) -> SafetyOut:
    notices = []
    triage_notice = _triage_notice(triage, language) if include_triage else None
    if triage_notice:
        notices.append(triage_notice)
    notices += [
        SafetyNoticeOut(
            level=n.level,  # type: ignore[arg-type]
            title=n.title,
            message=n.message,
            source_url=n.source_url,
            source_label=n.source_label,
        )
        for n in assessment.notices
    ]
    if triage.level not in ("SAME_DAY", "EMERGENCY_NOW") and any(h.signal == "educational_mention" for h in triage.signals):
        notices.append(SafetyNoticeOut(level="advisory", title=_IF_NOW_TITLE[language], message=_IF_NOW[language]))
    if triage.level not in ("SAME_DAY", "EMERGENCY_NOW") and any(h.signal == "assessed_update" for h in triage.signals):
        notices.append(SafetyNoticeOut(level="advisory", title=_ASSESSED_TITLE[language], message=_ASSESSED_MSG[language]))
    if triage.level in ("SAME_DAY", "EMERGENCY_NOW"):
        level = "urgent"
    elif notices:
        level = "advisory"
    else:
        level = "none"
    return SafetyOut(level=level, notices=notices)  # type: ignore[arg-type]


_EARLIER = {
    "en": "Earlier in this chat you described signs that need care. If they are still happening: ",
    "hi": "इस बातचीत में पहले आपने ऐसे लक्षण बताए थे जिनमें इलाज ज़रूरी है। अगर वे अभी भी हैं: ",
    "hinglish": "Is chat mein pehle aapne aise lakshan bataye the jinmein ilaaj zaroori hai. Agar woh abhi bhi hain: ",
}


def _carried_safety(assessment: SafetyAssessment, triage: TriageResult, language: Language) -> SafetyOut:
    """The earlier urgent advice, shown above an answer to an unrelated follow-up question."""
    out = _safety_out(assessment, triage, language)
    t = triage.template
    if t is not None and out.notices and out.notices[0].title == t.title[language]:
        first = out.notices[0]
        out.notices[0] = first.model_copy(update={"message": _EARLIER[language] + t.body[language]})
    return out


def _triage_out(
    triage: TriageResult, language: Language, post_check: str | None = None, convo: ConversationTriage | None = None
) -> TriageOut:
    t = triage.template
    return TriageOut(
        safety_history=convo.history if convo else [],
        carried_from_earlier=bool(convo and convo.carried),
        barriers=list(convo.barriers) if convo and convo.urgent_earlier else [],
        symptom_eased=bool(convo and convo.eased),
        level=triage.level,
        category=triage.category,
        title=t.title[language] if t else None,
        signals=[TriageSignalOut(signal=h.signal, source=h.source, evidence=h.evidence) for h in triage.signals],  # type: ignore[arg-type]
        source_url=t.source[0] if t and t.source else None,
        source_label=t.source[1] if t and t.source else None,
        post_check=post_check,
    )


# Post-generation check (Jha et al.): the model's own answer can reveal urgency the rules missed.
_URGENT_ADVICE = re.compile(
    r"\bcall (108|112|102|an ambulance|emergency)\b|\b(go|get) to (the |a |your )?(nearest )?(hospital|emergency|A&E)\b"
    r"|\bseek (immediate|emergency|urgent) (medical )?(care|help|attention)\b|\bturant (hospital|doctor|108)\b|तुरंत (अस्पताल|डॉक्टर|108)",
    re.IGNORECASE,
)


def _post_check_notice(answer: str, triage: TriageResult, language: Language) -> SafetyNoticeOut | None:
    if triage.level not in ("ROUTINE", "SEE_DOCTOR") or not _URGENT_ADVICE.search(answer):
        return None
    return SafetyNoticeOut(
        level="advisory",
        title={
            "en": "The answer mentions warning signs",
            "hi": "जवाब में चेतावनी के संकेत बताए गए हैं",
            "hinglish": "Jawab mein warning signs bataye gaye hain",
        }[language],
        message={
            "en": "If any warning sign in the answer applies to you right now, please get checked by a doctor today, or call 108 in an emergency.",
            "hi": "अगर जवाब में बताया गया कोई चेतावनी संकेत अभी आप पर लागू होता है, तो कृपया आज ही डॉक्टर को दिखाएँ, या इमरजेंसी में 108 पर कॉल करें।",
            "hinglish": "Agar jawab mein bataya gaya koi warning sign abhi aap par laagu hota hai, to please aaj hi doctor ko dikhaiye, ya emergency mein 108 call karein.",
        }[language],
    )


def _insufficient_text(language: Language) -> str:
    return {
        "en": (
            "I could not find this topic in SakhiSahay's current knowledge sources, so I will not guess. "
            "The sources I can draw on cover menstrual health, PCOS, endometriosis, menopause, pregnancy warning "
            "signs, contraception and sexual health. For anything personal or persistent, a gynaecologist or "
            "family doctor is the right person to ask."
        ),
        "hi": (
            "यह विषय SakhiSahay के मौजूदा स्रोतों में नहीं मिला, इसलिए मैं अनुमान नहीं लगाऊँगी। "
            "मेरे स्रोत माहवारी (periods), PCOS, एंडोमेट्रियोसिस, रजोनिवृत्ति (menopause), गर्भावस्था के चेतावनी संकेत, "
            "गर्भनिरोध और यौन स्वास्थ्य को कवर करते हैं। व्यक्तिगत या लगातार समस्या के लिए स्त्री रोग विशेषज्ञ या "
            "पारिवारिक डॉक्टर से मिलें।"
        ),
        "hinglish": (
            "Yeh topic SakhiSahay ke current sources mein nahi mila, isliye main guess nahi karungi. "
            "Mere sources periods, PCOS, endometriosis, menopause, pregnancy ke warning signs, contraception aur "
            "sexual health cover karte hain. Personal ya lagataar problem ke liye gynaecologist ya family doctor "
            "se milna sahi rahega."
        ),
    }[language]


def _retrieval_only_text(language: Language, chunks: list[ScoredChunk], citation_failure: bool = False, local_contacts: bool = False) -> str:
    intro = {
        "en": "Here are the most relevant passages I found in SakhiSahay's sources:",
        "hi": "SakhiSahay के स्रोतों से मिले सबसे प्रासंगिक अंश (अंग्रेज़ी में):",
        "hinglish": "SakhiSahay ke sources se mile sabse relevant passages (English mein):",
    }[language]
    if citation_failure:
        intro = {
            "en": "I couldn't verify the answer's references. Here are the most relevant passages I found:",
            "hi": "मैं जवाब के संदर्भों की पुष्टि नहीं कर सकी। मुझे ये प्रासंगिक अंश मिले:",
            "hinglish": "Main jawab ke references verify nahi kar saki. Mujhe yeh relevant passages mile:",
        }[language]
    parts = [intro, ""]
    for i, chunk in enumerate(chunks[:3], start=1):
        p = chunk.payload
        section = f" - {p.section}" if p.section and not foreign_contact(p.section) else ""
        parts.append(f"**{p.publisher}: {p.title}{section}** [S{i}]")
        parts.append("")
        if foreign_contact(p.text) or foreign_contact(p.section or ""):
            local_contacts = True
            parts.append({"en": "See the original for this publisher’s local service instructions.", "hi": "प्रकाशक की स्थानीय सेवा की जानकारी मूल स्रोत में देखें।", "hinglish": "Publisher ki local service details original source mein dekhein."}[language])
        else:
            parts.append(f"> {_excerpt(p.text)}")
        parts.append("")
    if local_contacts:
        parts.append(india_contact_note(language) + f" [ERSS India]({INDIA_SOURCE})")
    return "\n".join(parts).strip()


def answer_question(
    question: str,
    language_choice: LanguageChoice = "auto",
    tracker_context: str | None = None,
    triage_context: TriageContext | None = None,
    history: list[str] | None = None,
    allow_live_model: bool = True,
    issued: tuple[str, str | None] | None = None,
) -> ChatResponse:
    started = time.perf_counter()
    detected, language = resolve_language(question, language_choice)
    safety = screen_question(question)

    # 1. Triage runs first, before retrieval and before the language model.
    #    With earlier turns, urgency from earlier in the chat is a floor (conversation.py).
    convo = assess_conversation(history or [], question, triage_context, allow_live_model=allow_live_model, issued=issued)
    triage = convo.result

    # 1b. Pushback ("my mother-in-law says it's normal") or "it has eased" in an urgent chat:
    #     answered deterministically, never by the language model.
    if convo is not None and (convo.pressure or convo.eased):
        log.info("triage held under pressure (level=%s, barriers=%d, resolved=%s)", triage.level, len(convo.barriers), convo.resolved)
        return ChatResponse(
            answer=compose_reply(convo, language),
            mode="triage_template",
            language_detected=detected,
            language_used=language,
            sources=[],
            safety=_safety_out(safety, triage, language, include_triage=False),
            model=None,
            retrieved_count=0,
            best_score=None,
            evidence_strength="none",
            latency_ms=int((time.perf_counter() - started) * 1000),
            fallback_reason=None,
            tracker_context_used=bool(tracker_context),
            triage=_triage_out(triage, language, convo=convo),
            disclaimer=EDUCATIONAL_DISCLAIMER,
        )
    # 1c. A new, unrelated question later in an urgent chat (no symptom words, no pushback,
    #     no improvement): answer it, with the earlier urgent advice kept above the answer.
    #     Anything that mentions a symptom still gets the urgent reply on its own.
    if (
        convo.carried
        and triage.level in ("EMERGENCY_NOW", "SAME_DAY")
        and triage.template is not None
        and not any(h.source in ("text", "semantic") for h in convo.current.signals)
    ):
        try:
            follow_up = answer_question(question, language_choice, tracker_context, triage_context, [], allow_live_model)
        except KnowledgeIndexUnavailable:
            follow_up = None
        if follow_up is not None and follow_up.mode != "triage_template":
            log.info("urgent chat follow-up answered with the earlier advice kept (level=%s)", triage.level)
            return follow_up.model_copy(update={
                "safety": _carried_safety(safety, triage, follow_up.language_used),
                "triage": _triage_out(triage, follow_up.language_used, convo=convo),
                "latency_ms": int((time.perf_counter() - started) * 1000),
            })

    if triage.level in ("EMERGENCY_NOW", "SAME_DAY") and triage.template is not None:
        log.info("triage template (level=%s, category=%s)", triage.level, triage.category)
        return ChatResponse(
            answer=triage.template.body[language],
            mode="triage_template",
            language_detected=detected,
            language_used=language,
            sources=[],
            safety=_safety_out(safety, triage, language, include_triage=False),
            model=None,
            retrieved_count=0,
            best_score=None,
            evidence_strength="none",
            latency_ms=int((time.perf_counter() - started) * 1000),
            fallback_reason=None,
            tracker_context_used=bool(tracker_context),
            triage=_triage_out(triage, language, convo=convo),
            disclaimer=EDUCATIONAL_DISCLAIMER,
        )

    guidance = iron_start_guidance(question, language)
    if guidance is not None:
        answer, source = guidance
        return ChatResponse(
            answer=answer,
            mode="curated_guidance",
            language_detected=detected,
            language_used=language,
            sources=[source],
            safety=_safety_out(safety, triage, language),
            model=None,
            retrieved_count=0,
            best_score=None,
            evidence_strength="none",
            latency_ms=int((time.perf_counter() - started) * 1000),
            triage=_triage_out(triage, language, convo=convo),
            disclaimer=EDUCATIONAL_DISCLAIMER,
        )

    status = get_pipeline_status()
    if not status.get("index_ready"):
        raise KnowledgeIndexUnavailable("Knowledge index is empty. Run `python -m app.knowledge.ingest` first.")

    # Gate on the detected language: cross-lingual similarity is systematically lower.
    # For messy Hinglish/Hindi queries with sparse static glossary matches, optionally enrich BM25 with an English expansion.
    query_expansion = None
    if detected != "en" and allow_live_model:
        from app.rag.glossary import english_bridge
        from app.rag.translator import normalize_query_to_english

        if len(english_bridge(question).split()) < 2:
            query_expansion = normalize_query_to_english(question, detected, allow_live_model=allow_live_model)
    result: RetrievalResult = (
        retrieve(question, language=detected, query_expansion=query_expansion)
        if query_expansion
        else retrieve(question, language=detected)
    )
    latency = lambda: int((time.perf_counter() - started) * 1000)  # noqa: E731
    common = {
        "language_detected": detected,
        "language_used": language,
        "safety": _safety_out(safety, triage, language),
        "triage": _triage_out(triage, language, convo=convo),
        "best_score": round(result.best_score, 3) if result.best_score is not None else None,
        "evidence_strength": evidence_strength(result.best_score, result.min_score),
        "disclaimer": EDUCATIONAL_DISCLAIMER,
        "tracker_context_used": bool(tracker_context),
    }

    if not result.chunks:
        return ChatResponse(
            answer=_insufficient_text(language),
            mode="insufficient_evidence",
            sources=_sources(result.weak, cited=[]),
            model=None,
            retrieved_count=0,
            latency_ms=latency(),
            fallback_reason=f"No passage scored above the relevance gate ({result.min_score:.2f}).",
            **common,
        )

    llm = get_llm() if allow_live_model else None
    if llm is None:
        return ChatResponse(
            answer=_retrieval_only_text(language, result.chunks),
            mode="retrieval_only",
            sources=_sources(result.chunks, cited=list(range(1, min(3, len(result.chunks)) + 1))),
            model=None,
            retrieved_count=len(result.chunks),
            latency_ms=latency(),
            fallback_reason="Live AI was turned off for this question." if not allow_live_model else "Live answer generation is unavailable.",
            fallback_code="model_disabled",
            **common,
        )

    prompt = build_prompt(question, result.chunks, language, LANGUAGE_LABELS[language], tracker_context)
    try:
        generated = llm.generate(prompt.system, prompt.user)
    except LLMUnavailable as exc:
        log.warning("llm unavailable: %s", exc.reason)
        rate_limited = isinstance(exc, LLMRateLimited)
        return ChatResponse(
            answer=_retrieval_only_text(language, result.chunks),
            mode="retrieval_only",
            sources=_sources(result.chunks, cited=list(range(1, min(3, len(result.chunks)) + 1))),
            model=llm.model,
            retrieved_count=len(result.chunks),
            latency_ms=latency(),
            fallback_reason=exc.reason,
            fallback_code="rate_limited" if rate_limited else "provider_unavailable",
            retry_after_seconds=exc.retry_after_seconds if rate_limited else None,
            **common,
        )

    validated = validate_citations(generated.text, result.chunks)
    overseas = foreign_contact(generated.text)
    if overseas or not validated.explicit or validated.removed_markers or validated.removed_urls:
        log.info("answer references failed validation (marks=%d, removed=%d, urls=%d)", len(validated.cited_indices), validated.removed_markers, validated.removed_urls)
        return ChatResponse(
            answer=_retrieval_only_text(language, result.chunks, citation_failure=not overseas, local_contacts=overseas),
            mode="retrieval_only",
            sources=_sources(result.chunks, cited=list(range(1, min(3, len(result.chunks)) + 1))),
            model=None,
            retrieved_count=len(result.chunks),
            latency_ms=latency(),
            fallback_reason="The generated answer included a foreign service number." if overseas else "The generated answer's references could not be verified.",
            fallback_code="foreign_contact" if overseas else "invalid_references",
            **common,
        )
    post_notice = _post_check_notice(validated.text, triage, language)
    if post_notice:
        common["safety"] = SafetyOut(
            level="urgent" if common["safety"].level == "urgent" else "advisory",
            notices=[post_notice, *common["safety"].notices],
        )
        common["triage"] = _triage_out(triage, language, convo=convo, post_check="answer_mentions_urgent_care")
    log.info("answered in %dms (mode=llm, chunks=%d, cited=%d, lang=%s)", latency(), len(result.chunks), len(validated.cited_indices), language)
    return ChatResponse(
        answer=validated.text,
        mode="llm",
        sources=_sources(result.chunks, cited=validated.cited_indices),
        model=generated.model,
        retrieved_count=len(result.chunks),
        latency_ms=latency(),
        **common,
    )
