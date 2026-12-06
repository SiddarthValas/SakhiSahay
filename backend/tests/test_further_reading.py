"""ICMR-NIN and FOGSI are linked, never indexed, and only beside routine answers on their topic."""
from __future__ import annotations

import yaml

from app.config import get_settings
from app.knowledge.further_reading import READINGS, all_readings, readings_for


def ids(q, mode="llm", level="ROUTINE"):
    return [r["id"] for r in readings_for(q, mode, level)]


def test_topics_en_hi_hinglish():
    assert set(ids("What should I eat for PCOS?")) == {"fogsi-pcos-lifestyle-2024", "icmr-nin-dietary-guidelines-2024"}
    assert ids("pcod me kya karein") == ["fogsi-pcos-lifestyle-2024"]
    assert ids("iron rich foods in pregnancy") == ["icmr-nin-dietary-guidelines-2024"]
    assert ids("khoon ki kami ke liye kya khana chahiye") == ["icmr-nin-dietary-guidelines-2024"]
    assert ids("गर्भावस्था में क्या आहार लें") == ["icmr-nin-dietary-guidelines-2024"]
    assert ids("पीसीओएस क्या है") == ["fogsi-pcos-lifestyle-2024"]
    assert ids("Is it normal to have cramps on day one?") == []


def test_never_beside_urgent_replies():
    assert ids("bleeding heavily and dizzy, what to eat", mode="triage_template", level="EMERGENCY_NOW") == []
    assert ids("pcos and fainting", mode="llm", level="SAME_DAY") == []


def test_not_in_the_index_manifest():
    manifest = yaml.safe_load((get_settings().knowledge_dir / "sources.yaml").read_text(encoding="utf-8"))
    indexed = {s["id"] for s in manifest["sources"]}
    assert not indexed & {r.id for r in READINGS}
    assert all(r["terms"].startswith("Linked, not indexed") for r in all_readings())


def test_chat_response_field_and_route(client):
    r = client.get("/api/knowledge/further-reading")
    assert r.status_code == 200 and len(r.json()) == 2
