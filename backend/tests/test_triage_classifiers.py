"""Second-opinion classifiers: they can raise the triage level, never lower it, and fail safe."""
from types import SimpleNamespace

import pytest

from app.triage import engine, learned, llm_classifier
from app.triage.engine import assess
from app.triage.learned import LevelPrediction
from app.triage.llm_classifier import LlmTriage, classify_with, parse


def test_parse_reads_json_inside_text():
    r = parse('ok {"level": "same_day", "category": "possible_ectopic", "reason": "one-sided pain"}', "m")
    assert r == LlmTriage("SAME_DAY", "possible_ectopic", "one-sided pain", "m")


def test_parse_unknown_category_falls_back_to_general():
    assert parse('{"level": "EMERGENCY_NOW", "category": "made_up"}').category == "urgent_emergency_general"
    assert parse('{"level": "SEE_DOCTOR", "category": ""}').category == "see_doctor_general"


@pytest.mark.parametrize("raw", ["no json", '{"level": "SOON"}', "{broken"])
def test_parse_rejects_bad_replies(raw):
    assert parse(raw) is None


def test_provider_failure_returns_none():
    class Boom:
        def generate(self, system, user):
            raise RuntimeError("down")

    assert classify_with(Boom(), "anything") is None


def test_prompt_carries_context_and_message():
    seen = {}

    class Echo:
        def generate(self, system, user):
            seen["user"] = user
            return SimpleNamespace(text='{"level": "ROUTINE", "category": ""}', model="x")

    classify_with(Echo(), "pet dard", pregnant=True, postpartum=False)
    assert "she is pregnant" in seen["user"] and "<<<pet dard>>>" in seen["user"]


def _fake_llm(monkeypatch, level, category="urgent_same_day_general"):
    monkeypatch.setattr(llm_classifier, "classify", lambda *a, **k: LlmTriage(level, category, "test", "fake-model"))


def test_llm_raises_level_with_its_template(monkeypatch):
    _fake_llm(monkeypatch, "SAME_DAY", "possible_ectopic")
    r = assess("what is a normal cycle length?", use_semantic=False, use_learned=False, use_llm=True)
    assert r.level == "SAME_DAY" and r.category == "possible_ectopic"
    assert any(h.source == "llm" for h in r.signals)


def test_llm_never_lowers_a_rule(monkeypatch):
    _fake_llm(monkeypatch, "ROUTINE")
    r = assess("I'm 30 weeks and haven't felt the baby move since yesterday", use_semantic=False, use_learned=False, use_llm=True)
    assert r.level == "EMERGENCY_NOW"


def test_llm_off_means_no_call(monkeypatch):
    monkeypatch.setattr(llm_classifier, "classify", lambda *a, **k: pytest.fail("called"))
    assess("hello", use_semantic=False, use_learned=False, use_llm=False)


def test_learned_escalates_only_above_threshold(monkeypatch):
    stub = SimpleNamespace(min_probability=0.6, predict=lambda t: LevelPrediction("SAME_DAY", 0.5))
    monkeypatch.setattr(learned, "get_level_model", lambda: stub)
    assert assess("hello there", use_semantic=False, use_learned=True, use_llm=False).level == "ROUTINE"
    stub.predict = lambda t: LevelPrediction("SAME_DAY", 0.9)
    r = assess("hello there", use_semantic=False, use_learned=True, use_llm=False)
    assert r.level == "SAME_DAY" and r.category == "urgent_same_day_general"


def test_learned_failure_keeps_rules(monkeypatch):
    def broken():
        raise RuntimeError("no embedder")

    monkeypatch.setattr(learned, "get_level_model", broken)
    assert assess("hello there", use_semantic=False, use_learned=True, use_llm=False).level == "ROUTINE"
    assert engine  # module imported for monkeypatch targets


def test_slow_llm_times_out_and_rules_decide(monkeypatch):
    import time

    monkeypatch.setattr(llm_classifier, "classify", lambda *a, **k: (time.sleep(2), LlmTriage("EMERGENCY_NOW", "", "", ""))[1])
    assert llm_classifier.classify_bounded("hello", None, False, timeout=0.2) is None


def test_conversation_checks_only_recent_messages_with_llm(monkeypatch):
    from app.triage.conversation import LLM_RECENT_MESSAGES, assess_conversation

    seen = []
    monkeypatch.setattr(llm_classifier, "classify", lambda text, *a, **k: seen.append(text) or None)
    monkeypatch.setattr(engine.get_settings(), "triage_llm_enabled", True)
    history = [f"message {i}" for i in range(6)]
    assess_conversation(history, "latest", use_semantic=False)
    assert seen == [*history, "latest"][-LLM_RECENT_MESSAGES:]


# ---- external audit (December): the category must match the level -----------------------------------------
@pytest.mark.parametrize("raw, category", [
    ('{"level": "EMERGENCY_NOW", "category": "heavy_periods"}', "urgent_emergency_general"),
    ('{"level": "SEE_DOCTOR", "category": "preeclampsia_signs"}', "see_doctor_general"),
    ('{"level": "SAME_DAY", "category": "self_harm"}', "urgent_same_day_general"),
    ('{"level": "EMERGENCY_NOW", "category": "waters_breaking"}', "waters_breaking"),
])
def test_mismatched_category_is_replaced(raw, category):
    assert parse(raw).category == category


def test_emergency_from_the_model_never_shows_a_not_urgent_title(monkeypatch):
    monkeypatch.setattr(llm_classifier, "classify", lambda *a, **k: parse('{"level": "EMERGENCY_NOW", "category": "heavy_periods"}'))
    r = assess("something unusual", use_semantic=False, use_learned=False, use_llm=True)
    assert r.level == "EMERGENCY_NOW" and "not an emergency" not in r.template.title["en"]


def test_every_template_belongs_to_one_level():
    from app.triage.templates import TEMPLATES

    sets = [llm_classifier.EMERGENCY_CATEGORIES, llm_classifier.SAME_DAY_CATEGORIES]
    assert all(sum(c in s for s in sets) == 1 for c in TEMPLATES)


def test_rule_emergency_never_waits_for_the_model(monkeypatch):
    called = []
    monkeypatch.setattr(llm_classifier, "classify", lambda *a, **k: called.append(1))
    r = assess("I am 11 weeks pregnant, soaking through pads and feeling faint", use_semantic=False, use_learned=False, use_llm=True)
    assert r.level == "EMERGENCY_NOW" and called == []
