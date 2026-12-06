"""Jan Aushadhi lookup: matching, scope (prescribed medicines only), and the API shape."""
from __future__ import annotations

from app.medicines import jan_aushadhi as ja
from app.medicines.jan_aushadhi import Medicine

MEDS = (
    Medicine("1", "Aceclofenac 100mg and Paracetamol 325mg Tablets", "10's"),
    Medicine("40", "Metformin Hydrochloride Tablets IP 500 mg", "10's"),
    Medicine("41", "Metformin Hydrochloride Prolonged Release Tablets IP 1000 mg", "10's"),
    Medicine("77", "Ferrous Sulphate 335mg and Folic Acid 1.5mg Tablets", "10's"),
    Medicine("90", "Paracetamol Tablets IP 500 mg", "10's"),
    Medicine("91", "Mefenamic Acid Tablets IP 500 mg", "10's"),
)


def test_generic_name_matches():
    names = [m.name for m in ja.search("metformin", MEDS)]
    assert names[0].startswith("Metformin Hydrochloride Tablets") and len(names) == 2


def test_multiword_and_partial():
    assert [m.drug_code for m in ja.search("folic acid", MEDS)] == ["77"]
    assert [m.drug_code for m in ja.search("paracetamol 500", MEDS)][0] == "90"


def test_typo_tolerated():
    assert [m.drug_code for m in ja.search("metformn", MEDS)][:1] == ["40"]
    assert [m.drug_code for m in ja.search("mefenamik acid", MEDS)] == ["91"]


def test_no_match_and_brand_names():
    assert ja.search("Crocin", MEDS) == []
    assert ja.search("", MEDS) == []
    assert ja.search("tablets 500 mg", MEDS) == []  # only stop words and numbers


def test_lookup_shape_without_list(monkeypatch, tmp_path):
    ja.load_list.cache_clear()
    monkeypatch.setattr(ja, "LIST_PATH", tmp_path / "missing.csv")
    monkeypatch.setattr(ja, "load_list", lambda path=None: ())
    out = ja.lookup("metformin", "Dehradun")
    assert out["list_available"] is False and out["matches"] == []
    assert "Dehradun" in out["kendra"]["maps_url"].replace("+", " ")
    assert out["kendra"]["helpline"] == "1800-180-8080"
    assert all(f["url"].startswith("https://") for f in out["facts"])
    assert "prescribed" in out["advice"]


def test_committed_list_if_present():
    meds = ja.load_list()
    if not meds:
        return
    assert len(meds) >= 2000
    assert ja.search("paracetamol", meds)
    assert ja.search("folic acid", meds)


def test_api_route():
    from fastapi.testclient import TestClient
    from app.main import app

    r = TestClient(app).get("/api/medicines/jan-aushadhi", params={"q": "paracetamol", "city": "Dehradun"})
    assert r.status_code == 200
    body = r.json()
    assert {"matches", "kendra", "facts", "advice", "list_source"} <= body.keys()
    assert TestClient(app).get("/api/medicines/jan-aushadhi", params={"q": "x" * 81}).status_code == 422


def test_pharmacy_links_encoded_and_only_with_a_query():
    links = ja.pharmacy_links("Folic Acid 5mg")
    assert [l["name"] for l in links] == ["Tata 1mg", "PharmEasy", "Apollo Pharmacy"]
    assert links[0]["url"] == "https://www.1mg.com/search/all?name=Folic+Acid+5mg"
    assert links[2]["url"] == "https://www.apollopharmacy.in/search-medicines/folic%20acid%205mg"
    assert ja.pharmacy_links("ab") == []
    assert ja.lookup(None)["online_pharmacies"] == []
    out = ja.lookup("crocin")  # brand names still get pharmacy links
    assert out["online_pharmacies"] and "not linked" in out["pharmacy_note"]
