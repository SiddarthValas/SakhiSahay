"""MCP server: read-only, loopback-only, and every question goes through the app's own API (and so its triage)."""
from __future__ import annotations

import asyncio
import json

import httpx
import pytest

pytest.importorskip("mcp")

from app import mcp_server as srv  # noqa: E402


@pytest.fixture
def fake_api(monkeypatch):
    seen: list[httpx.Request] = []
    replies = {
        ("GET", "/api/insights"): {
            "stats": {"logged_periods": 3, "completed_cycles": 2, "median_cycle_length": 29.0,
                      "average_period_duration": 5.0, "last_period_start": "2026-11-03"},
            "insights": [{"kind": "cycle_length", "title": "Cycle length", "statement": "29 days", "basis": "2 cycles"}],
            "requirements": [{"metric": "x", "message": "Log one more period"}],
            "prediction": {"predicted_start": "2026-12-02", "window_start": "2026-11-29", "window_end": "2026-12-05",
                           "days_until": -4, "status": "due", "method": "history", "basis": "b", "notes": "never sent"},
            "generated_from": "Your stored records only.",
        },
        ("GET", "/api/tracker/symptoms"): [
            {"record_date": "2026-12-01", "symptom": "cramps", "severity": 2, "notes": "private note"},
            {"record_date": "2026-12-04", "symptom": "fatigue", "severity": None, "notes": None},
        ],
        ("POST", "/api/chat"): {
            "answer": "Call 108 now.", "mode": "triage_template", "language_used": "en", "disclaimer": "d",
            "triage": {"level": "EMERGENCY_NOW", "title": "Heavy bleeding", "source_url": "https://nhs.uk"},
            "sources": [{"ref": 1, "title": "A", "publisher": "NHS", "url": "u1", "cited": True},
                        {"ref": 2, "title": "B", "publisher": "WHO", "url": "u2", "cited": False}],
        },
    }

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        key = (request.method, request.url.path)
        if key not in replies:
            return httpx.Response(404, json={"detail": "not found"})
        return httpx.Response(200, json=replies[key])

    monkeypatch.setattr(srv, "_client", httpx.Client(transport=httpx.MockTransport(handler), base_url=srv.DEFAULT_API))
    yield seen
    monkeypatch.setattr(srv, "_client", None)


def test_api_must_be_local(monkeypatch):
    for ok in ("http://127.0.0.1:8000", "http://localhost:8000", "http://[::1]:8000"):
        monkeypatch.setenv("SAKHISAHAY_API", ok)
        assert srv.api_base() == ok
    for bad in ("https://sakhisahay.example.com", "http://192.168.1.5:8000", "http://10.0.0.2"):
        monkeypatch.setenv("SAKHISAHAY_API", bad)
        with pytest.raises(srv.ApiUnavailable):
            srv.api_base()


def test_cycle_overview_shape(fake_api):
    out = srv.cycle_overview()
    assert out["median_cycle_length_days"] == 29.0
    assert out["prediction"]["predicted_start"] == "2026-12-02"
    assert "notes" not in out["prediction"]
    assert out["still_needed"] == ["Log one more period"]


def test_recent_symptoms_drop_notes_and_sort(fake_api):
    rows = srv.recent_symptoms(days=10_000)
    assert [r["date"] for r in rows] == ["2026-12-04", "2026-12-01"]
    assert all("notes" not in r for r in rows)
    assert fake_api[-1].url.params["start"]  # bounded window


def test_question_goes_through_app_with_live_ai_off(fake_api):
    out = srv.ask_health_question("soaked 2 pads in an hour and feel faint")
    body = json.loads(fake_api[-1].content)
    assert body["allow_live_model"] is False and body["include_tracker_context"] is False
    assert out["triage_level"] == "EMERGENCY_NOW" and out["answer"] == "Call 108 now."
    assert [s["ref"] for s in out["sources"]] == [1]  # only cited sources


def test_only_reads(fake_api):
    srv.cycle_overview(); srv.recent_symptoms(); srv.ask_health_question("what is pcos")
    assert {r.method for r in fake_api} <= {"GET", "POST"}
    assert {r.url.path for r in fake_api if r.method == "POST"} == {"/api/chat"}


def test_api_down_gives_clear_message(monkeypatch):
    def boom(request):
        raise httpx.ConnectError("refused")
    monkeypatch.setattr(srv, "_client", httpx.Client(transport=httpx.MockTransport(boom), base_url=srv.DEFAULT_API))
    with pytest.raises(srv.ApiUnavailable, match="Start the backend"):
        srv.helplines()
    monkeypatch.setattr(srv, "_client", None)


def test_tools_registered():
    names = {t.name for t in asyncio.run(srv.mcp.list_tools())}
    assert names == {"cycle_overview", "recent_symptoms", "ask_health_question", "health_sources", "helplines",
                     "find_doctor", "jan_aushadhi_lookup"}
