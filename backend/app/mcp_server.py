"""SakhiSahay as an MCP server: read-only tools over the local SakhiSahay API.

    python -m app.mcp_server        # stdio transport; the SakhiSahay backend must be running locally

Any MCP client (Claude Desktop, an IDE, an agent) can then read her cycle overview and symptoms, ask a health
question, list the sources, find a doctor or helpline, and look up a medicine on the Jan Aushadhi list.
Setup for Claude Desktop: docs/mcp.md.

Design choices
- A thin client over the app's own HTTP API, not a second path to the database. Every question therefore goes
  through the same safety triage, retrieval gates, citation checks and privacy rules as the app; the MCP client
  cannot skip the triage or read records the API would not return.
- Read-only. No tool creates, edits or deletes a record.
- Local only. The API address must be on this machine (loopback), so her records never leave it through MCP.
- Questions are sent with Live AI off unless the tool call asks for it, and never with her tracker summary.
"""
from __future__ import annotations

import os
from datetime import date, timedelta
from ipaddress import ip_address
from typing import Any, Literal
from urllib.parse import urlparse

import httpx
from mcp.server.fastmcp import FastMCP

DEFAULT_API = "http://127.0.0.1:8000"
TIMEOUT_S = 60.0

mcp = FastMCP(
    "SakhiSahay",
    instructions=(
        "Women's health companion for India (English, Hindi, Hinglish). Tools are read-only and talk to the "
        "SakhiSahay app running on this computer. When ask_health_question returns a triage level of "
        "EMERGENCY_NOW or SAME_DAY, pass its guidance on as written and do not soften it. Answers are general "
        "information from cited public sources, not a diagnosis."
    ),
)


class ApiUnavailable(RuntimeError):
    pass


def api_base() -> str:
    """The SakhiSahay API address; refuses anything that is not on this machine."""
    base = os.environ.get("SAKHISAHAY_API", DEFAULT_API).rstrip("/")
    host = urlparse(base).hostname or ""
    try:
        local = host == "localhost" or ip_address(host).is_loopback
    except ValueError:
        local = False
    if not local:
        raise ApiUnavailable(f"SAKHISAHAY_API must point to this computer (got {host!r}); records never leave it.")
    return base


_client: httpx.Client | None = None


def client() -> httpx.Client:
    global _client
    if _client is None:
        _client = httpx.Client(base_url=api_base(), timeout=TIMEOUT_S)
    return _client


def call(method: str, path: str, **kwargs: Any) -> Any:
    try:
        r = client().request(method, path, **kwargs)
    except httpx.HTTPError as exc:
        raise ApiUnavailable(
            f"Cannot reach the SakhiSahay API at {api_base()} ({type(exc).__name__}). Start the backend first: "
            "cd backend && uvicorn app.main:app --port 8000"
        ) from exc
    if r.status_code >= 400:
        try:
            detail = r.json().get("detail")
        except ValueError:
            detail = r.text[:200]
        raise ApiUnavailable(f"SakhiSahay API returned {r.status_code}: {detail}")
    return r.json()


# ---- tools ---------------------------------------------------------------------------------------------------


@mcp.tool()
def cycle_overview() -> dict:
    """Her logged periods, cycle statistics and next-period prediction (date, 80% range and how it was made).
    Descriptive only; nothing here is a diagnosis."""
    data = call("GET", "/api/insights")
    stats, pred = data.get("stats") or {}, data.get("prediction")
    out: dict[str, Any] = {
        "logged_periods": stats.get("logged_periods"),
        "completed_cycles": stats.get("completed_cycles"),
        "median_cycle_length_days": stats.get("median_cycle_length"),
        "average_period_length_days": stats.get("average_period_duration"),
        "last_period_start": stats.get("last_period_start"),
        "insights": [{"title": i["title"], "statement": i["statement"], "basis": i["basis"]}
                     for i in data.get("insights", [])],
        "still_needed": [r.get("message") for r in data.get("requirements", [])],
        "note": data.get("generated_from"),
    }
    if pred:
        out["prediction"] = {k: pred.get(k) for k in (
            "predicted_start", "window_start", "window_end", "days_until", "status", "expected_cycle_length",
            "cycles_used", "method", "basis", "symptom_hint") if k in pred}
    return out


@mcp.tool()
def recent_symptoms(days: int = 30) -> list[dict]:
    """Symptoms she logged in the last `days` days (1-365), newest first. Notes are not included."""
    days = max(1, min(int(days), 365))
    start = (date.today() - timedelta(days=days)).isoformat()
    rows = call("GET", "/api/tracker/symptoms", params={"start": start})
    rows = sorted(rows, key=lambda s: s.get("record_date", ""), reverse=True)
    return [{"date": s.get("record_date"), "symptom": s.get("symptom"), "severity": s.get("severity")} for s in rows]


@mcp.tool()
def ask_health_question(
    question: str,
    language: Literal["auto", "en", "hi", "hinglish"] = "auto",
    use_live_ai: bool = False,
) -> dict:
    """Ask SakhiSahay a women's health question. The app's safety triage runs first: urgent messages get its
    prepared guidance (for example: call 108), otherwise an answer from cited WHO / NHS / CDC / Government of
    India passages, plus links to Indian guidelines (ICMR-NIN, FOGSI) on the topic. use_live_ai=False keeps the
    text inside the app (no language model)."""
    body = {"question": question, "language": language, "allow_live_model": bool(use_live_ai),
            "include_tracker_context": False}
    data = call("POST", "/api/chat", json=body)
    triage = data.get("triage") or {}
    return {
        "answer": data.get("answer"),
        "triage_level": triage.get("level", "ROUTINE"),
        "triage_title": triage.get("title"),
        "triage_source": triage.get("source_url"),
        "mode": data.get("mode"),
        "language": data.get("language_used"),
        "sources": [{"ref": s.get("ref"), "title": s.get("title"), "publisher": s.get("publisher"), "url": s.get("url")}
                    for s in data.get("sources", []) if s.get("cited")],
        "further_reading": [{"title": r.get("title"), "publisher": r.get("publisher"), "url": r.get("url")}
                            for r in data.get("further_reading", [])],
        "disclaimer": data.get("disclaimer"),
    }


@mcp.tool()
def health_sources() -> list[dict]:
    """The curated public sources SakhiSahay answers from (publisher, title, link)."""
    rows = call("GET", "/api/knowledge/sources")
    return [{"publisher": s.get("publisher"), "title": s.get("title"), "url": s.get("url"), "topic": s.get("topic")}
            for s in rows]


@mcp.tool()
def helplines() -> list[dict]:
    """Indian emergency and support numbers (108 ambulance, 112, 181 women's helpline and others)."""
    return call("GET", "/api/doctors/helplines")


@mcp.tool()
def find_doctor(city: str = "", specialty: Literal["gynecologist", "general-physician"] = "gynecologist") -> dict:
    """Ways to see a doctor: free eSanjeevani video OPD, Practo, and nearby clinics and government hospitals."""
    params = {"specialty": specialty}
    if city.strip():
        params["city"] = city.strip()[:60]
    return call("GET", "/api/doctors/options", params=params)


@mcp.tool()
def jan_aushadhi_lookup(medicine: str, city: str = "") -> dict:
    """Check whether a medicine her doctor prescribed is on the Government of India's Jan Aushadhi generic list,
    and how to find the nearest Jan Aushadhi Kendra. Does not recommend medicines."""
    params = {"q": medicine.strip()[:80]}
    if city.strip():
        params["city"] = city.strip()[:60]
    return call("GET", "/api/medicines/jan-aushadhi", params=params)


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
