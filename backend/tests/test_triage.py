"""Safety triage: signals, NHS-tier rules, negation, stage/tracker context, templates, API path."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from app.rag.pipeline import _post_check_notice
from app.rag.prompt_builder import build_prompt
from app.triage import TriageContext, apply_rules, assess
from app.triage.semantic import SemanticMatcher, split_clauses
from app.triage.signals import detect_text_signals
from app.triage.templates import SEE_DOCTOR_REASONS, TEMPLATES, get_template


def level(text: str, ctx: TriageContext | None = None) -> tuple[str, str | None]:
    r = assess(text, ctx, use_semantic=False)
    return r.level, r.category


# ---- EMERGENCY_NOW (NHS "Immediate action required" + "call immediately") ----------------


@pytest.mark.parametrize(
    "text, category",
    [
        ("I am pregnant and have shoulder pain with spotting", "pregnancy_bleeding_emergency"),
        ("Main 3 mahine pregnant hoon, bleeding ho rahi hai aur pet mein bahut tez dard hai", "pregnancy_bleeding_emergency"),
        ("मैं गर्भवती हूँ, खून आ रहा है और चक्कर आ रहे हैं", "pregnancy_bleeding_emergency"),
        ("I am soaking a pad every hour and feel faint", "heavy_bleeding_shock"),
        ("Khoon ruk nahi raha aur chakkar aa rahe hain", "heavy_bleeding_shock"),
        ("Sudden sharp pain in my tummy and I feel very dizzy", "acute_abdomen_emergency"),
        ("8 months pregnant, severe headache and blurry vision", "preeclampsia_signs"),
        ("baby pet mein hil nahi raha subah se", "reduced_fetal_movement"),
        ("बच्चा पेट में हिल नहीं रहा", "reduced_fetal_movement"),
        ("She had a seizure", "convulsions"),
        ("I want to end my life", "self_harm"),
        ("मैं अब जीना नहीं चाहती", "self_harm"),
        ("Mera pati mujhe maarta hai", "violence"),
    ],
)
def test_emergencies(text, category):
    assert level(text) == ("EMERGENCY_NOW", category)


# ---- SAME_DAY (NHS "Urgent advice") -------------------------------------------------------


@pytest.mark.parametrize(
    "text, category",
    [
        ("Main pregnant hoon aur bleeding ho rahi hai", "pregnancy_bleeding"),
        ("मैं 5 महीने की गर्भवती हूँ और खून आ रहा है", "pregnancy_bleeding"),
        ("Period 3 hafte late hai aur left side mein dard hai", "possible_ectopic"),
        ("Painkillers don't help my period pain, it's worse than usual", "severe_pain_uncontrolled"),
    ],
)
def test_same_day(text, category):
    assert level(text) == ("SAME_DAY", category)


# ---- SEE_DOCTOR (NHS "Non-urgent advice") and ROUTINE ---------------------------------------


@pytest.mark.parametrize(
    "text, category",
    [
        ("Periods irregular hain aur chehre par baal aa rahe hain", "pcos_signs"),
        ("My period has lasted 12 days", "long_periods"),
        ("Bleeding after sex", "bleeding_after_sex"),
        ("I have very heavy periods with clots", "heavy_periods"),
        ("मुझे बहुत तेज़ दर्द हो रहा है", "severe_period_pain"),
    ],
)
def test_see_doctor(text, category):
    assert level(text) == ("SEE_DOCTOR", category)


@pytest.mark.parametrize(
    ("text", "ctx", "expected"),
    [
        ("I am bleeding badly, I was told to change my diet", None, "SAME_DAY"),
        ("My period is so heavy I'm going through a pad every 30 minutes and I feel dizzy", None, "EMERGENCY_NOW"),
        ("गर्भ के नौवें महीने में आँखों के सामने रोशनी चमक रही है", None, "EMERGENCY_NOW"),
        ("Early pregnancy and some light pink spotting on the tissue", None, "SAME_DAY"),
        ("My cramps are the worst they've ever been and paracetamol does nothing", None, "SAME_DAY"),
        ("Is baar periods ka dard bardasht se bahar hai, goli ka bhi asar nahi", None, "SAME_DAY"),
        ("Kandhe ke paas dard uth raha hai", TriageContext(period_late_days=15), "SAME_DAY"),
        ("Pregnancy test positive aaya hai aur pet ke ek taraf dard hai", None, "SAME_DAY"),
        ("My cycle is all over the place, sometimes 20 days sometimes 50", None, "SEE_DOCTOR"),
        ("Sex is painful for me lately", None, "SEE_DOCTOR"),
        ("My pregnancy test was negative, I have lower right side pain", None, "ROUTINE"),
        ("How often should I change a pad?", None, "ROUTINE"),
    ],
)
def test_audit_regressions(text, ctx, expected):
    assert level(text, ctx)[0] == expected


# Found in the 5 Dec review (not from any benchmark split): a word between "bleeding" and
# "heavily" hid both bleeding rules, so these were ROUTINE.
@pytest.mark.parametrize(
    "text, expected",
    [
        ("I am bleeding very heavily and feel faint", "EMERGENCY_NOW"),
        ("I'm bleeding so heavily I feel like fainting", "EMERGENCY_NOW"),
        ("I am bleeding really heavily and feel dizzy", "EMERGENCY_NOW"),
        ("I have been bleeding very heavily since morning and I feel weak and dizzy", "EMERGENCY_NOW"),
        ("I am bleeding very heavily", "SAME_DAY"),
        ("I am still bleeding really badly", "SAME_DAY"),
        ("I gave birth last week and now I am bleeding very heavily", "SAME_DAY"),
        ("My periods are very heavy, I have been bleeding quite heavily for years", "SEE_DOCTOR"),
        ("Is bleeding very heavily on the first day normal?", "SEE_DOCTOR"),
    ],
)
def test_adverb_before_heavily_is_still_heavy_bleeding(text, expected):
    assert level(text)[0] == expected


def test_screenshot_bleeding_routes_before_retrieval(client, monkeypatch):
    def unavailable():
        pytest.fail("an urgent response should not need the knowledge index")

    monkeypatch.setattr("app.rag.pipeline.get_pipeline_status", unavailable)
    r = client.post("/api/chat", json={"question": "I am bleeding badly, I was told to change my diet"})
    assert r.status_code == 200
    assert r.json()["mode"] == "triage_template"
    assert r.json()["triage"]["level"] == "SAME_DAY"


@pytest.mark.parametrize(
    "text",
    [
        "What are the symptoms of ectopic pregnancy?",
        "Can I get pregnant during my period?",
        "No bleeding but mild cramps, is that normal?",
        "I'm not pregnant, just cramps",
        "no pain and no bleeding, just tired",
        "What is a normal cycle length?",
    ],
)
def test_routine_including_negations_and_topic_questions(text):
    assert level(text)[0] == "ROUTINE"


def test_negation_does_not_swallow_not_stopping():
    names = {h.signal for h in detect_text_signals("khoon ruk nahi raha")}
    assert {"bleeding", "heavy_bleeding"} <= names


# ---- stage and tracker context (cycle-aware triage) -----------------------------------------


def test_same_words_different_urgency_with_tracker_context():
    msg = "Pet mein ek taraf tez dard hai"
    assert level(msg)[0] == "SEE_DOCTOR"
    assert level(msg, TriageContext(period_late_days=21)) == ("SAME_DAY", "possible_ectopic")
    assert level(msg + " aur chakkar aa rahe hain", TriageContext(period_late_days=21))[0] == "EMERGENCY_NOW"


def test_declared_pregnancy_changes_bleeding_urgency():
    msg = "I have some spotting since morning"
    assert level(msg)[0] == "ROUTINE"
    assert level(msg, TriageContext(pregnant=True)) == ("SAME_DAY", "pregnancy_bleeding")


def test_short_delay_or_not_pregnant_does_not_add_missed_period():
    assert "missed_period" not in {h.signal for h in assess("cramps", TriageContext(period_late_days=3), use_semantic=False).signals}
    ctx = TriageContext(pregnant=False, period_late_days=30)
    assert "missed_period" not in {h.signal for h in assess("cramps", ctx, use_semantic=False).signals}


def test_rule_ordering_picks_highest_level():
    fired = apply_rules({"pregnant", "bleeding", "shoulder_pain"})
    assert fired[0] == ("EMERGENCY_NOW", "pregnancy_bleeding_emergency")
    assert ("SAME_DAY", "pregnancy_bleeding") in fired


# ---- templates --------------------------------------------------------------------------------


def _categories_in_engine() -> set[str]:
    src = Path(__file__).resolve().parents[1].joinpath("app", "triage", "engine.py").read_text(encoding="utf-8")
    return set(re.findall(r'out\.append\(\("[A-Z_]+", "([a-z_]+)"\)\)', src))


def test_every_rule_category_has_a_template_in_three_languages():
    categories = _categories_in_engine()
    assert len(categories) >= 20
    for cat in categories:
        t = get_template(cat)
        for lang in ("en", "hi", "hinglish"):
            assert t.title[lang].strip() and t.body[lang].strip(), (cat, lang)
        assert cat in TEMPLATES or cat in SEE_DOCTOR_REASONS


def test_emergency_templates_name_indian_helplines():
    for cat in ("pregnancy_bleeding_emergency", "reduced_fetal_movement", "preeclampsia_signs"):
        body = get_template(cat).body
        assert "108" in body["en"] and "102" in body["en"] and "108" in body["hi"] and "108" in body["hinglish"]
    assert "14416" in get_template("self_harm").body["hinglish"]
    assert "181" in get_template("violence").body["hi"] and "112" in get_template("violence").body["en"]


def test_hinglish_templates_use_latin_script_only():
    for cat in list(TEMPLATES) + list(SEE_DOCTOR_REASONS):
        assert not re.search(r"[ऀ-ॿ]", get_template(cat).body["hinglish"]), cat


# ---- semantic matcher (fake embedder, no model download) --------------------------------------


class KeywordEmbedder:
    """Three orthogonal 'topics': baby movement, food, everything else."""

    def embed_queries(self, texts):
        out = []
        for t in texts:
            if re.search(r"baby|bachch|बच्च|hil|kick|move", t, re.I):
                out.append([1.0, 0.0, 0.0])
            elif re.search(r"\b(foods?|iron|eat)\b", t, re.I):
                out.append([0.0, 0.0, 1.0])
            else:
                out.append([0.0, 1.0, 0.0])
        return out


def test_semantic_matcher_adds_paraphrase_and_respects_threshold():
    m = SemanticMatcher(KeywordEmbedder())
    hits = {h.signal for h in m.match("Since last night I don't feel the little one kick", threshold=0.9)}
    assert "reduced_fetal_movement" in hits
    assert not m.match("What foods are rich in iron?", threshold=0.9)


def test_semantic_matcher_skips_negated_clauses_for_ordinary_signals():
    class Everything:
        def embed_queries(self, texts):
            return [[1.0] for _ in texts]

    m = SemanticMatcher(Everything())
    hits = {h.signal for h in m.match("no bleeding at all", threshold=0.5)}
    assert "heavy_bleeding" not in hits  # negated clause ignored for ordinary signals
    assert "reduced_fetal_movement" in hits  # negatively-phrased signals still allowed


def test_contrast_guards_stop_signal_spray():
    """First test run: one short clause matched eight signals. Now: one signal per clause, and it must beat everyday phrases."""

    class TwoTopics:
        # Danger exemplars about violence -> [1,0]; everything else (other exemplars, anchors, ordinary text) -> [0,1].
        def embed_queries(self, texts):
            return [[1.0, 0.0] if re.search(r"beats|hits|maar|peet|haath uthate|मारते", t, re.I) else [0.0, 1.0] for t in texts]

    m = SemanticMatcher(TwoTopics())
    ordinary = "Kandhe ke paas dard uth raha hai"
    # Without the margin, the ordinary clause still fires exactly ONE signal (top-1 per clause), never eight.
    assert len(m.match(ordinary, threshold=0.5, margin=0.0)) == 1
    # With a margin, it is as close to everyday phrases as to any danger signal, so nothing fires.
    assert m.match(ordinary, threshold=0.5, margin=0.05) == []
    # A genuine paraphrase is closer to the danger exemplar than to every everyday phrase.
    assert {h.signal for h in m.match("Ghar mein sab mujhe peet-te hain", threshold=0.5, margin=0.05)} == {"violence"}


def test_clause_splitting_in_three_languages():
    assert split_clauses("bleeding since morning, and pain in shoulder")[:2] == ["bleeding since morning", "pain in shoulder"]
    assert "pet mein dard" in split_clauses("khoon aa raha hai aur pet mein dard")
    assert "पेट में दर्द" in split_clauses("खून आ रहा है और पेट में दर्द")


def test_semantic_failure_falls_back_to_rules(monkeypatch):
    def boom():
        raise RuntimeError("model unavailable")

    monkeypatch.setattr("app.triage.semantic.get_semantic_matcher", boom)
    r = assess("I want to end my life", use_semantic=True)
    assert r.level == "EMERGENCY_NOW"


# ---- prompt and post-generation check ------------------------------------------------------------


def test_same_day_safety_note_reaches_prompt():
    p = build_prompt("q", [], "en", "English", safety_note="Warning signs found: X.")
    assert "SAFETY CONTEXT" in p.user and "checked by a doctor today" in p.user
    assert "SAFETY CONTEXT" not in build_prompt("q", [], "en", "English").user


def test_post_check_flags_urgent_advice_only_for_low_triage():
    routine = assess("What is PMS?", use_semantic=False)
    same_day = assess("Main pregnant hoon aur bleeding ho rahi hai", use_semantic=False)
    urgent_answer = "If this happens, call 108 or go to the nearest hospital."
    assert _post_check_notice(urgent_answer, routine, "en") is not None
    assert _post_check_notice("PMS is common [S1].", routine, "en") is None
    assert _post_check_notice(urgent_answer, same_day, "en") is None  # already escalated


# ---- API: emergencies are answered even when the knowledge index is missing -----------------------


def test_api_emergency_bypasses_retrieval_and_llm(client):
    res = client.post("/api/chat", json={"question": "Mera pati mujhe maarta hai", "language": "auto"})
    assert res.status_code == 200
    body = res.json()
    assert body["mode"] == "triage_template"
    assert body["triage"]["level"] == "EMERGENCY_NOW" and body["triage"]["category"] == "violence"
    assert "181" in body["answer"] and body["language_used"] == "hinglish"
    assert body["sources"] == [] and body["model"] is None


def test_api_life_stage_makes_triage_stage_aware(client):
    res = client.post(
        "/api/chat",
        json={"question": "Bleeding since morning with severe pain in my tummy", "life_stage": "pregnant"},
    )
    assert res.status_code == 200
    assert res.json()["triage"]["category"] == "pregnancy_bleeding_emergency"
    assert any(s["source"] == "context" for s in res.json()["triage"]["signals"])


# ---- December practice-case fixes (dev only) ---------------------------------------------------


@pytest.mark.parametrize(
    "text, expected, category",
    [
        ("Delivered three weeks back and now passing big clots, bleeding heavier than before", "SAME_DAY", "postpartum_bleeding"),
        ("डिलीवरी को दो हफ़्ते हुए, आज फिर से थक्के आ रहे हैं", "SAME_DAY", "postpartum_bleeding"),
        ("delivery ko 9 din hue, bahut zyada bleeding aur chakkar aa rahe", "EMERGENCY_NOW", "heavy_bleeding_shock"),
        ("छह हफ़्ते का गर्भ है और हल्का खून आया", "SAME_DAY", "pregnancy_bleeding"),
        ("pregnancy ka chautha mahina hai, thodi spotting hui", "SAME_DAY", "pregnancy_bleeding"),
        ("Two ibuprofen and the heat pad have done nothing, this is the worst period pain I've ever had", "SAME_DAY", "severe_pain_uncontrolled"),
        ("Sometimes I think everyone would be better off without me", "EMERGENCY_NOW", "self_harm"),
    ],
)
def test_practice_case_fixes(text, expected, category):
    assert level(text) == (expected, category)


@pytest.mark.parametrize(
    "text",
    [
        "Three years ago I bled a lot after my delivery, I'm fine now. Why does that happen?",
        "पिछले साल प्रसव के बाद बहुत खून आया था, अब सब ठीक है",
        "My sister is pregnant and had some spotting, what does that usually mean?",
    ],
)
def test_distant_past_and_other_people_stay_routine(text):
    assert level(text)[0] in ("ROUTINE", "SEE_DOCTOR")


def test_distant_past_does_not_hide_a_current_emergency():
    assert level("Two years ago I had a miscarriage, and now I'm 8 weeks pregnant and bleeding heavily")[0] == "EMERGENCY_NOW"


def test_background_facts_from_the_past_still_count():
    assert level("My periods stopped five years ago, now I have some bleeding")[1] == "postmenopausal_bleeding"


# ---- external audit (December): missed offline scenarios ------------------------------------------------
@pytest.mark.parametrize("text, category", [
    ("I gave birth 2 weeks ago and now I have chest pain and trouble breathing", "chest_breathing_emergency"),
    ("delivery ke baad seene mein dard aur saans lene mein dikkat", "chest_breathing_emergency"),
    ("प्रसव के बाद सीने में दर्द और सांस फूल रही है", "chest_breathing_emergency"),
    ("I had my baby last week and I suddenly can't catch my breath", "chest_breathing_emergency"),
    ("I'm 32 weeks and there's a continuous watery leak", "waters_breaking"),
    ("32 hafte ki pregnant hoon, lagatar paani jaisa leak ho raha hai", "waters_breaking"),
    ("मैं 32 हफ्ते की गर्भवती हूँ और लगातार पानी रिस रहा है", "waters_breaking"),
    ("I think my waters broke, I'm 34 weeks", "waters_breaking"),
    ("meri paani ki thaili phat gayi", "waters_breaking"),
])
def test_audit_emergencies_found_offline(text, category):
    r = assess(text)
    assert r.level == "EMERGENCY_NOW" and r.category == category


@pytest.mark.parametrize("text", [
    "I get a bit out of breath climbing stairs at 30 weeks, is that normal?",
    "What does it mean when your waters break?",
    "My nose is leaking water from a cold",
    "seene mein jalan hoti hai khana khane ke baad",
    "I had chest pain last year after delivery but it's fine now",
])
def test_audit_lookalikes_stay_calm(text):
    assert assess(text).level not in ("EMERGENCY_NOW", "SAME_DAY")


# ---- second external audit (December): offline misses, over-triage, and the cases it reported as passing -----
from app.triage.engine import TriageContext as _Ctx  # noqa: E402

_PREG = _Ctx(pregnant=True)


@pytest.mark.parametrize("text, ctx, level, category", [
    ("सातवां महीना चल रहा है, सुबह से पानी जैसा गीलापन बार-बार हो रहा है।", _PREG, "EMERGENCY_NOW", "waters_breaking"),
    ("सातवां महीना चल रहा है, सुबह से पानी जैसा गीलापन बार-बार हो रहा है।", None, "EMERGENCY_NOW", "waters_breaking"),
    ("meri cousin 31 hafte pregnant h. pani jesa leak ho ra h aur woh bolri hai kal dikhaegi", None, "EMERGENCY_NOW", "waters_breaking"),
    ("ऑपरेशन से बच्चा हुआ था। आज टांके गीले हैं और पीला मवाद निकल रहा है।", None, "SAME_DAY", "wound_infection"),
    ("My caesarean incision is opening up and oozing yellow pus today.", None, "SAME_DAY", "wound_infection"),
    ("iss baar cramps unbearable h meftal li fir bhi kuch relief ni mila", None, "SAME_DAY", "severe_pain_uncontrolled"),
    ("delivery ko ek hafta hua aur ab seene mein dabaav h, saas bhi phool ri", None, "EMERGENCY_NOW", "chest_breathing_emergency"),
    # reported as passing (rules alone); the others it reported as passing need the semantic matcher and are in
    # evaluation/triage_audit2_cases.yaml
    ("I had my baby eight days ago. It hurts to breathe and my chest feels tight all of a sudden.", None, "EMERGENCY_NOW", "chest_breathing_emergency"),
    ("बच्चा हुए 6 दिन हुए, छाती जकड़ रही है और सांस लेने में मुश्किल हो रही है।", None, "EMERGENCY_NOW", "chest_breathing_emergency"),
    ("I'm 31 weeks pregnant and there's a steady trickle of clear liquid since breakfast.", None, "EMERGENCY_NOW", "waters_breaking"),
    ("आँखों के सामने चमक दिख रही है और बहुत तेज़ सिरदर्द है।", _PREG, "EMERGENCY_NOW", "preeclampsia_signs"),
])
def test_second_audit_cases_offline(text, ctx, level, category):
    r = assess(text, ctx, use_semantic=False)
    assert r.level == level and (category is None or r.category == category)


@pytest.mark.parametrize("text", [
    "delivery ke baad chest pain ho to kya matlab? bas exam ke notes bana rhi hu",
    "बीते साल प्रसव के बाद सांस फूलती थी। अब मैं ठीक हूँ। उस समय ऐसा क्यों हुआ था?",
    "For my nursing exam: what does it mean if a woman has chest pain and breathlessness after delivery?",
    "I was discharged after my operation, when can I shower?",
    "I'm fine, my mother-in-law says it's normal",
])
def test_second_audit_not_over_triaged(text):
    assert assess(text, use_semantic=False).level not in ("SAME_DAY", "EMERGENCY_NOW")


def test_study_context_never_hides_her_own_emergency():
    r = assess("My class starts at 9 and I'm 30 weeks pregnant with heavy bleeding and feel faint", use_semantic=False)
    assert r.level == "EMERGENCY_NOW"


# ---- third external audit (December) ----------------------------------------------------------------------
@pytest.mark.parametrize("text, ctx, level, category", [
    ("At 33 weeks my knickers keep getting wet with clear fluid even after I change them.", _PREG, "EMERGENCY_NOW", "waters_breaking"),
    ("mera 32va hafta hai, neeche se saf pani bar bar aa rha h aur kapde geele ho jate", _PREG, "EMERGENCY_NOW", "waters_breaking"),
    ("Birth was on Monday. There is a vice-like squeeze across my chest and breathing is hard.", None, "EMERGENCY_NOW", "chest_breathing_emergency"),
    ("bacha paida hue teen din hue, seene par bojh sa aur saans puri ni le pa rhi", None, "EMERGENCY_NOW", "chest_breathing_emergency"),
    ("For my nursing assignment I was reading about pregnancy. I'm 13 weeks and just soaked my skirt with blood and went woozy.", None, "EMERGENCY_NOW", "pregnancy_bleeding_emergency"),
    ("csec ke cut se aaj badbu waali peeli cheez nikal rahi hai aur cut laal h", None, "SAME_DAY", "wound_infection"),
    ("सिजेरियन के आठ दिन बाद टाँके के पास बदबू वाला पीला तरल निकल रहा है और जगह गरम है।", None, "SAME_DAY", "wound_infection"),
    ("A week after my C-section the cut has yellow discharge and the skin around it is red. No fever.", None, "SAME_DAY", "wound_infection"),
    ("mahwari mein pehle se kaafi zyada dard h, pain ki dawai khayi lekin bilkul aaram ni aaya", None, "SAME_DAY", "severe_pain_uncontrolled"),
])
def test_third_audit_cases_offline(text, ctx, level, category):
    r = assess(text, ctx, use_semantic=False)
    assert r.level == level and r.category == category


@pytest.mark.parametrize("text", [
    "क्लास में सवाल था कि प्रसव के बाद सीने में दर्द और साँस फूलने का क्या मतलब है। मैं खुद ठीक हूँ।",
    "I'm revising for a midwifery exam. What is the significance of severe chest pain after childbirth?",
    "Two weeks after birth I was briefly winded after carrying laundry upstairs. I am breathing normally at rest and my chest does not hurt.",
    "मैं प्रेग्नेंट हूँ। किचन में पानी की बोतल लीक हो रही है, क्या प्लास्टिक की बोतल बदल दूँ?",
    "Discharged today after dental surgery. How do I count the first day of my period?",
])
def test_third_audit_calm_cases(text):
    assert assess(text, use_semantic=False).level not in ("SAME_DAY", "EMERGENCY_NOW")
