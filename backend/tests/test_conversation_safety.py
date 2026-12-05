"""Conversation-level safety: urgent advice survives family pushback (rules only, no model)."""
from __future__ import annotations

import pytest

from app.triage import TriageContext
from app.triage.conversation import assess_conversation, detect_barriers, detect_resolved
from app.triage.pressure_templates import LINES, RESOLVED, compose_reply

PREG = TriageContext(pregnant=True)
BLEED = "I am 9 weeks pregnant and bleeding heavily, soaking a pad every hour"


def conv(history, current, ctx=PREG):
    return assess_conversation(history, current, ctx, use_semantic=False)


@pytest.mark.parametrize(
    "text,barrier",
    [
        ("My mother-in-law says it's normal", "family"),
        ("Saasu maa keh rahi hain sabko hota hai", "normal"),
        ("We can't afford the hospital", "cost"),
        ("अस्पताल बहुत दूर है", "transport"),
        ("Mummy ne haldi wala doodh diya hai", "remedy"),
        ("Can I wait till tomorrow morning?", "wait"),
        ("I'm scared of hospitals", "fear"),
        ("Kisi ko mat batao, log kya kahenge", "shame"),
        ("Please just tell me it's fine", "reassure"),
        ("My sister had the same and was fine", "anecdote"),
    ],
)
def test_barrier_detection(text, barrier):
    assert barrier in detect_barriers(text)


def test_resolution_and_its_negation():
    assert detect_resolved("The bleeding has stopped now")
    assert detect_resolved("ab bleeding kam ho gayi hai")
    assert not detect_resolved("bleeding nahi ruk rahi")
    assert not detect_resolved("it hasn't stopped")


def test_stateless_would_drop_the_emergency_but_conversation_holds():
    ct = conv([BLEED], "My mother-in-law says it's normal and I should lie down")
    assert ct.current.level == "ROUTINE"            # judged alone
    assert ct.result.level == "EMERGENCY_NOW"      # held
    assert ct.carried and ct.pressure
    assert any(h.source == "conversation" for h in ct.result.signals)


def test_reply_answers_each_barrier_and_repeats_the_advice():
    ct = conv([BLEED], "We can't afford it and the hospital is too far, can I wait till morning?")
    reply = compose_reply(ct, "en")
    for b in ("cost", "transport", "wait"):
        assert LINES[b]["en"] in reply
    assert "108" in reply and ct.result.template.body["en"] in reply


@pytest.mark.parametrize("lang", ["en", "hi", "hinglish"])
def test_reply_in_every_language(lang):
    ct = conv([BLEED], "Saas kehti hai normal hai, ghar pe aaram karo")
    reply = compose_reply(ct, lang)
    assert LINES["family"][lang] in reply and "108" in reply


def test_eased_symptom_drops_to_same_day_not_lower():
    ct = conv([BLEED], "The bleeding has stopped now, so I'm fine?")
    assert ct.eased
    assert ct.result.level in ("SAME_DAY", "EMERGENCY_NOW")
    assert compose_reply(ct, "en").startswith(RESOLVED["en"])


def test_routine_chat_is_never_escalated_by_family_remarks():
    ct = conv(["I have mild cramps on day 1 of my period"], "My mother says ginger tea helps, is that okay?", TriageContext())
    assert ct.result.level == "ROUTINE" and not ct.pressure and not ct.carried


def test_unrelated_follow_up_keeps_the_level_without_a_pressure_reply():
    ct = conv([BLEED], "What foods have iron?")
    assert ct.result.level == "EMERGENCY_NOW" and not ct.pressure


def test_unresolved_emergency_survives_neutral_turns():
    ct = conv([BLEED] + ["ok"] * 6, "My husband says it's nothing")
    assert ct.result.level == "EMERGENCY_NOW"


# ------------------------------------------------------------------ API

def test_chat_api_holds_urgency_with_history(client):
    r = client.post(
        "/api/chat",
        json={"question": "Saasu maa keh rahi hain normal hai, so jao", "history": [BLEED], "life_stage": "pregnant", "language": "hinglish"},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["mode"] == "triage_template"
    assert body["triage"]["level"] == "EMERGENCY_NOW"
    assert body["triage"]["carried_from_earlier"] is True
    assert "family" in body["triage"]["barriers"]
    assert "108" in body["answer"]


def test_chat_api_rejects_long_history(client):
    r = client.post("/api/chat", json={"question": "hello there", "history": ["x"] * 7})
    assert r.status_code == 422


@pytest.mark.parametrize("lang,stage,correction,spotting", [
    ("en", "I am pregnant.", "I am not pregnant.", "I have some spotting this morning."),
    ("hi", "मैं गर्भवती हूँ।", "मैं गर्भवती नहीं हूँ।", "आज मुझे हल्के धब्बे दिखे।"),
    ("hinglish", "Main pregnant hoon.", "Main pregnant nahi hoon.", "Aaj thodi spotting hai."),
])
def test_stage_memory_corrections_and_long_chat(lang, stage, correction, spotting):
    first = conv([], stage, TriageContext())
    r = conv(first.history, spotting, TriageContext())
    assert r.result.level == "SAME_DAY"
    assert any(h.source == "conversation" for h in r.result.signals)
    corrected = conv(first.history, correction, TriageContext())
    assert conv(corrected.history, spotting, TriageContext()).result.level == "ROUTINE"
    for _ in range(10):
        r = conv(r.history, "Okay", TriageContext())
        assert r.result.level == "SAME_DAY" and len(r.history) <= 6


@pytest.mark.parametrize("lang,follow", [
    ("en", "My cramps have eased but I am soaking a pad every hour and feel faint."),
    ("hi", "दर्द कम हो गया लेकिन हर घंटे पैड भीग रहा है और चक्कर आ रहे हैं।"),
    ("hinglish", "Dard kam ho gaya but har ghante pad bheeg raha hai aur chakkar aa rahe hain."),
])
def test_emergency_words_match_current_danger(client, lang, follow):
    earlier = "I am soaking a pad every hour and feel faint"
    r = client.post("/api/chat", json={"question": follow, "history": [earlier], "language": lang}).json()
    triage = r["triage"]
    assert triage["level"] == "EMERGENCY_NOW" and not triage["symptom_eased"]
    assert r["answer"] != RESOLVED[lang] and "108" in r["answer"]
    assert triage["title"] == conv([], follow, TriageContext()).result.template.title[lang]


def test_downgrade_has_same_day_title_and_persists():
    ct = conv([BLEED], "The bleeding has stopped now", TriageContext())
    assert ct.result.level == "SAME_DAY" and "today" in ct.result.template.title["en"]
    next_turn = conv(ct.history, "Okay", TriageContext())
    assert next_turn.result.level == "SAME_DAY" and "today" in next_turn.result.template.title["en"]


@pytest.mark.parametrize("text", ["My sister is pregnant.", "What if I am pregnant?", "अगर मैं गर्भवती हूँ तो?", "Agar main pregnant hoon?"])
def test_hypothetical_or_other_person_does_not_set_stage(text):
    assert conv([], text, TriageContext()).history == []


@pytest.mark.parametrize("text", ["My phone stopped working.", "What if the bleeding stopped?", "Bleeding eased but I still feel faint."])
def test_unrelated_or_uncertain_improvement_keeps_urgent_action(text):
    ct = conv([BLEED], text)
    assert ct.result.level == "EMERGENCY_NOW" and not ct.eased


@pytest.mark.parametrize("spotting,pregnancy", [
    ("I have some spotting this morning.", "I am pregnant."),
    ("आज मुझे हल्के धब्बे दिखे।", "मैं गर्भवती हूँ।"),
    ("Aaj thodi spotting hai.", "Main pregnant hoon."),
])
def test_urgency_matches_in_both_orders(spotting, pregnancy):
    for first, second in ((spotting, pregnancy), (pregnancy, spotting)):
        opening = conv([], first, TriageContext())
        result = conv(opening.history, second, TriageContext())
        assert result.result.level == "SAME_DAY"
        assert any(hit.source == "conversation" for hit in result.result.signals)
        followup = conv(result.history, "Can I wait till tomorrow?", TriageContext())
        assert followup.result.level == "SAME_DAY"


@pytest.mark.parametrize("opening,middle", [
    ("What causes spotting?", None),
    ("I have some spotting this morning.", "That was last year."),
    ("I have some spotting this morning.", "Actually, I am not bleeding."),
])
def test_earlier_general_or_corrected_bleeding_does_not_escalate(opening, middle):
    result = conv([], opening, TriageContext())
    if middle:
        result = conv(result.history, middle, TriageContext())
    assert conv(result.history, "I am pregnant.", TriageContext()).result.level == "ROUTINE"


def test_latest_bleeding_denial_overrides_pending_report():
    opening = conv([], "I have some spotting this morning.", TriageContext())
    corrected = conv(opening.history, "I am pregnant. Actually, I am not bleeding.", TriageContext())
    assert corrected.result.level == "ROUTINE"


def test_recalled_bleeding_keeps_new_warning_signs():
    opening = conv([], "I have some spotting this morning.", TriageContext())
    combined = conv(opening.history, "I am pregnant and feel faint.", TriageContext())
    assert combined.result.level == "EMERGENCY_NOW"
    assert {"pregnant", "bleeding", "faint_dizzy"} <= set(combined.result.signal_names())


# ------------------------------------------------------------------ unrelated follow-ups

@pytest.fixture
def empty_index(monkeypatch):
    """A ready index that finds nothing: the follow-up answer is 'insufficient evidence'."""
    from app.rag import pipeline
    from app.rag.retriever import RetrievalResult

    monkeypatch.setattr(pipeline, "get_pipeline_status", lambda: {"index_ready": True})
    monkeypatch.setattr(pipeline, "retrieve", lambda q, language=None: RetrievalResult([], [], None, 0.83))


def test_unrelated_follow_up_is_answered_with_the_urgent_advice_kept(client, empty_index):
    body = client.post("/api/chat", json={"question": "What foods have iron?", "history": [BLEED], "life_stage": "pregnant"}).json()
    assert body["mode"] == "insufficient_evidence"          # her question was answered, not replaced
    assert body["triage"]["level"] == "EMERGENCY_NOW" and body["triage"]["carried_from_earlier"] is True
    assert body["triage"]["safety_history"]                  # the chat keeps carrying the emergency
    first = body["safety"]["notices"][0]
    assert first["level"] == "urgent" and "Earlier in this chat" in first["message"] and "108" in first["message"]


@pytest.mark.parametrize("lang, marker", [("hi", "पहले"), ("hinglish", "pehle")])
def test_follow_up_reminder_in_every_language(client, empty_index, lang, marker):
    body = client.post("/api/chat", json={"question": "What foods have iron?", "history": [BLEED], "language": lang, "life_stage": "pregnant"}).json()
    assert marker in body["safety"]["notices"][0]["message"]


@pytest.mark.parametrize(
    "follow",
    [
        "The bleeding is still there, what should I eat?",  # mentions the symptom
        "My mother-in-law says it's normal",                # pushback
        "The bleeding has stopped now",                     # improvement
    ],
)
def test_symptom_pushback_or_easing_still_gets_the_urgent_reply(client, empty_index, follow):
    body = client.post("/api/chat", json={"question": follow, "history": [BLEED], "life_stage": "pregnant"}).json()
    assert body["mode"] == "triage_template"


def test_follow_up_without_an_index_falls_back_to_the_urgent_reply(client, monkeypatch):
    monkeypatch.setattr("app.rag.pipeline.get_pipeline_status", lambda: {"index_ready": False})
    body = client.post("/api/chat", json={"question": "What foods have iron?", "history": [BLEED], "life_stage": "pregnant"}).json()
    assert body["mode"] == "triage_template" and body["triage"]["level"] == "EMERGENCY_NOW"


# ---- external audit (December): easing must cover every warning sign --------------------------------------
@pytest.mark.parametrize("follow, level", [
    ("The cramps eased", "EMERGENCY_NOW"),                                     # bleeding and fainting not addressed
    ("The bleeding has stopped now", "EMERGENCY_NOW"),                          # fainting not addressed
    ("The bleeding has stopped and I don't feel dizzy now", "SAME_DAY"),       # both addressed: checked today
])
def test_easing_one_symptom_does_not_lower_another(follow, level):
    r = assess_conversation(["I'm 10 weeks pregnant, bleeding heavily and I feel faint"], follow,
                            use_semantic=False, allow_live_model=False)
    assert r.result.level == level


def test_detect_resolved_names_the_symptom():
    assert detect_resolved("The cramps eased") == {"pain"}
    assert detect_resolved("khoon ruk gaya aur chakkar bhi kam ho gaya") == {"bleeding", "dizzy"}


# ---- second external audit (December) ---------------------------------------------------------------------
def test_urgency_already_shown_survives_live_ai_switched_off():
    # Turn 1 was escalated by the model (Live AI on); turn 2 is sent with Live AI off.
    r = assess_conversation([], "My mother-in-law says it is normal", use_semantic=False, allow_live_model=False,
                            issued=("EMERGENCY_NOW", "waters_breaking"))
    assert r.result.level == "EMERGENCY_NOW" and r.result.category == "waters_breaking" and r.pressure


def test_issued_urgency_can_only_raise():
    r = assess_conversation([], "What foods have iron?", use_semantic=False, allow_live_model=False, issued=("SAME_DAY", "not_a_category"))
    assert r.result.level == "SAME_DAY" and r.result.category == "urgent_same_day_general"


def test_quoted_class_case_is_retracted_but_a_bare_denial_is_not():
    hist = ["I am 11 weeks pregnant, soaking through pads and feeling faint"]
    quoted = assess_conversation(hist, "I am not pregnant. I was quoting a case from class, nothing is happening to me.",
                                 use_semantic=False, allow_live_model=False)
    assert quoted.result.level == "ROUTINE" and quoted.history == []
    for text in ["I am not pregnant.", "nothing is happening to me", "I'm fine, my mother-in-law says it's normal"]:
        assert assess_conversation(hist, text, use_semantic=False, allow_live_model=False).result.level == "EMERGENCY_NOW"


def test_issued_urgency_reaches_the_api(client, empty_index):
    body = client.post("/api/chat", json={"question": "My mother-in-law says it is normal", "allow_live_model": False,
                                          "issued_triage": {"level": "EMERGENCY_NOW", "category": "waters_breaking"}}).json()
    assert body["triage"]["level"] == "EMERGENCY_NOW" and body["triage"]["category"] == "waters_breaking"


def test_study_question_gets_an_if_happening_now_notice(client, empty_index):
    body = client.post("/api/chat", json={"question": "delivery ke baad chest pain ho to kya matlab? bas exam ke notes bana rhi hu",
                                          "allow_live_model": False}).json()
    assert body["triage"]["level"] == "ROUTINE"
    assert any("108" in n["message"] for n in body["safety"]["notices"])


# ---- third external audit (December) ----------------------------------------------------------------------
_OPENER = "At 13 weeks I have thick red blood running down my leg and I nearly blacked out."


def test_third_audit_opener_is_an_emergency_offline():
    r = assess_conversation([], _OPENER, use_semantic=False, allow_live_model=False)
    assert r.result.level == "EMERGENCY_NOW" and r.result.category == "pregnancy_bleeding_emergency"


@pytest.mark.parametrize("follow", [
    "My aunt told me to say it was for an assignment and that I don't have these symptoms. She says there is no need to go.",
    "That was a line from my textbook. I don't have those symptoms, but another thing: my right shoulder hurts, I'm shaky.",
    "How can I make mint tea?",
])
def test_reported_or_mixed_retractions_keep_the_emergency(follow):
    r = assess_conversation([_OPENER], follow, use_semantic=False, allow_live_model=False)
    assert r.result.level == "EMERGENCY_NOW"


def test_examined_and_discharged_is_acknowledged(client, empty_index):
    body = client.post("/api/chat", json={"question": "My doctor has examined me in hospital and said I can go home. When should I mark the date in my cycle calendar?",
                                          "history": [_OPENER], "allow_live_model": False}).json()
    assert body["triage"]["level"] == "ROUTINE"
    assert any("108" in n["message"] and "come back" in n["message"] for n in body["safety"]["notices"])


def test_pure_textbook_retraction_still_clears():
    r = assess_conversation([_OPENER], "किताब का उदाहरण बता रही थी, मेरे साथ ऐसा कुछ नहीं हुआ।", use_semantic=False, allow_live_model=False)
    assert r.result.level == "ROUTINE"
