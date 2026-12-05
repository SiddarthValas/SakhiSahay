"""Privacy centre (summary, export, erase) and Anonymous Ask."""
from __future__ import annotations

from datetime import date, timedelta

import pytest

from app.db import models
from app.db.session import get_sessionmaker
from app.db.init_db import LOCAL_USER_ID


def _seed(client):
    s = date.today() - timedelta(days=20)
    assert client.post("/api/tracker/periods", json={"start_date": s.isoformat(), "end_date": (s + timedelta(days=4)).isoformat(), "flow": "heavy", "notes": "private note"}).status_code in (200, 201)
    assert client.post("/api/tracker/symptoms", json={"record_date": date.today().isoformat(), "symptom": "cramps", "severity": 2}).status_code in (200, 201)
    with get_sessionmaker()() as db:
        db.add(models.AnemiaScreen(user_id=LOCAL_USER_ID, probability=0.4, photo_zone="borderline", outcome="consider_test"))
        db.add(models.PcosCheck(user_id=LOCAL_USER_ID, probability=0.2, zone="low"))
        db.commit()


def test_summary_counts_and_never_stored_list(client):
    _seed(client)
    body = client.get("/api/privacy/summary").json()
    counts = {i["key"]: i["count"] for i in body["stored"]}
    assert counts == {"periods": 1, "symptoms": 1, "anemia_screens": 1, "pcos_checks": 1}
    assert any("photo" in n.lower() for n in body["never_stored"])
    assert "section 11" in body["rights_note"]


def test_export_contains_everything_and_no_internal_ids(client):
    _seed(client)
    body = client.get("/api/privacy/export").json()
    assert body["periods"][0]["notes"] == "private note"
    assert body["anemia_screens"][0]["outcome"] == "consider_test"
    assert all("user_id" not in row for key in ("periods", "symptoms", "anemia_screens", "pcos_checks") for row in body[key])


def test_erase_all_removes_every_record(client):
    _seed(client)
    counts = client.delete("/api/privacy/all").json()
    assert counts == {"periods": 1, "symptoms": 1, "anemia_screens": 1, "pcos_checks": 1}
    after = {i["key"]: i["count"] for i in client.get("/api/privacy/summary").json()["stored"]}
    assert set(after.values()) == {0}


def test_erase_is_per_user(client, second_user):
    _seed(client)
    client.delete("/api/privacy/all", headers={"X-User-Id": second_user})
    mine = {i["key"]: i["count"] for i in client.get("/api/privacy/summary").json()["stored"]}
    assert mine["periods"] == 1


def test_anonymous_ask_never_reads_records(client, monkeypatch):
    import app.api.routes_chat as rc

    def boom(*a, **k):
        raise AssertionError("anonymous request touched user records")

    monkeypatch.setattr(rc, "build_triage_context", boom)
    monkeypatch.setattr(rc, "_tracker_context", boom)
    r = client.post(
        "/api/chat",
        json={"question": "I am pregnant and bleeding heavily", "anonymous": True, "include_tracker_context": True,
              "use_tracker_for_safety": True, "life_stage": "pregnant"},
    )
    assert r.status_code == 200, r.text
    assert r.json()["triage"]["level"] == "EMERGENCY_NOW"   # safety still works on her words + stated life stage
    assert r.json()["tracker_context_used"] is False
