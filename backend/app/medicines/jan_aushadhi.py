"""Is a prescribed medicine on the Government of India's Jan Aushadhi generic list, and where to buy it.

The list is the official annexure "The list of 2110 generic medicines under PMBJP till 31.12.2025" (Press
Information Bureau), turned into `data/medicines/jan_aushadhi_medicines.csv` by `app/medicines/build_list.py`.
It has the generic name and pack size but no prices; the price is shown at the Kendra and on janaushadhi.gov.in.

Scope, on purpose: this only checks a medicine her doctor has already prescribed. It never suggests a medicine,
a dose or a substitute; the pharmacist confirms the generic matches the salt and strength on her prescription.
"""
from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote, quote_plus

LIST_PATH = Path(__file__).resolve().parents[2] / "data" / "medicines" / "jan_aushadhi_medicines.csv"
LIST_TITLE = "The list of 2110 generic medicines under PMBJP till 31.12.2025 (Annexure, Press Information Bureau)"
LIST_URL = "https://static.pib.gov.in/WriteReadData/specificdocs/documents/2026/feb/doc202626781701.pdf"
LIST_AS_OF = "2025-12-31"
OFFICIAL_SITE = "https://janaushadhi.gov.in/"
HELPLINE = "1800-180-8080"
APP_NAME = "Jan Aushadhi Sugam"
MAX_MATCHES = 8

# Facts shown with the lookup, each with the government page it comes from.
FACTS = [
    {"text": "Jan Aushadhi medicines usually cost 50% to 90% less than branded ones.",
     "source": "PIB, Ministry of Chemicals and Fertilizers, 28 July 2023",
     "url": "https://pib.gov.in/PressReleasePage.aspx?PRID=1943640"},
    {"text": "Suvidha sanitary napkins cost Re 1 per pad at more than 15,000 Jan Aushadhi Kendras.",
     "source": "PIB backgrounder, March 2025",
     "url": "https://static.pib.gov.in/WriteReadData/specificdocs/documents/2025/mar/doc202538515401.pdf"},
    {"text": "More than 18,000 Jan Aushadhi Kendras are open across India.",
     "source": "PIB backgrounder, March 2026",
     "url": "https://static.pib.gov.in/WriteReadData/specificdocs/documents/2026/mar/doc202637814101.pdf"},
]
# Online pharmacies: links to each site's own search page (checked 6 Dec 2026). None offers a public API, so
# SakhiSahay shows no prices from them and is not affiliated with any. Netmeds is left out: its search link
# opens an empty page.
PHARMACIES = [
    ("Tata 1mg", "https://www.1mg.com/search/all?name={q}"),
    ("PharmEasy", "https://pharmeasy.in/search/all?name={q}"),
    ("Apollo Pharmacy", "https://www.apollopharmacy.in/search-medicines/{q_path}"),
]
PHARMACY_NOTE = ("Compare prices on these sites yourself. SakhiSahay is not linked to them and does not see their prices. "
                 "Prescription medicines need a valid prescription, and the site sees the medicine name when you open the link.")

ADVICE = ("Only buy what your doctor prescribed. Search by the generic (salt) name printed on the strip, such as "
          "'metformin', not the brand. Ask the pharmacist to check that the salt and strength match your prescription.")

_STOP = {"tablet", "tablets", "tab", "tabs", "capsule", "capsules", "cap", "ip", "usp", "bp", "mg", "ml", "and",
         "the", "of", "syrup", "injection", "inj", "gel", "cream", "oral", "suspension", "drops", "solution"}


@dataclass(frozen=True)
class Medicine:
    drug_code: str
    name: str
    unit_size: str


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def _tokens(text: str) -> list[str]:
    return [t for t in _norm(text).split() if len(t) >= 3 and t not in _STOP and not t.isdigit()]


@lru_cache(maxsize=1)
def load_list(path: Path = LIST_PATH) -> tuple[Medicine, ...]:
    if not path.exists():
        return ()
    with path.open(encoding="utf-8") as f:
        return tuple(Medicine(r["drug_code"], r["name"], r["unit_size"]) for r in csv.DictReader(f) if r.get("name"))


def _score(query_tokens: list[str], med: Medicine) -> float:
    words = _tokens(med.name)
    if not words or not query_tokens:
        return 0.0
    total = 0.0
    for q in query_tokens:
        best = 0.0
        for w in words:
            if w == q or (len(q) >= 4 and w.startswith(q)):
                best = 1.0
                break
            if len(q) >= 5 and abs(len(w) - len(q)) <= 2:
                best = max(best, SequenceMatcher(None, q, w).ratio())
        total += best if best >= 0.84 else 0.0
    return total / len(query_tokens)


def search(query: str, medicines: tuple[Medicine, ...] | None = None) -> list[Medicine]:
    meds = load_list() if medicines is None else medicines
    q = _tokens(query)
    scored = [(s, m) for m in meds if (s := _score(q, m)) >= 0.99]
    if not scored:  # typos: accept the best partial matches
        scored = [(s, m) for m in meds if (s := _score(q, m)) >= 0.84]
    scored.sort(key=lambda sm: (-sm[0], len(sm[1].name), sm[1].name))
    return [m for _, m in scored[:MAX_MATCHES]]


def kendra_finder(city: str | None) -> dict:
    place = (city or "").strip()
    maps_q = "Jan Aushadhi Kendra near " + (place or "me")
    return {
        "official_site": OFFICIAL_SITE,
        "maps_url": f"https://www.google.com/maps/search/{quote_plus(maps_q)}",
        "app": APP_NAME,
        "helpline": HELPLINE,
        "how": ["On janaushadhi.gov.in choose Locate Kendra, or search the map link below.",
                f"Or install the {APP_NAME} app, or call the free helpline {HELPLINE}."],
    }


def pharmacy_links(query: str) -> list[dict]:
    q = re.sub(r"\s+", " ", query).strip()[:80]
    if len(q) < 3:
        return []
    return [{"name": name, "url": tpl.format(q=quote_plus(q), q_path=quote(q.lower(), safe=""))} for name, tpl in PHARMACIES]


def lookup(query: str | None, city: str | None = None) -> dict:
    meds = load_list()
    q = (query or "").strip()
    matches = search(q, meds) if q else []
    return {
        "query": q or None,
        "list_available": bool(meds),
        "total_on_list": len(meds),
        "matches": [m.__dict__ for m in matches],
        "list_source": {"title": LIST_TITLE, "url": LIST_URL, "as_of": LIST_AS_OF},
        "price_note": "The list has no prices. The price is on the pack at the Kendra and on janaushadhi.gov.in.",
        "kendra": kendra_finder(city),
        "online_pharmacies": pharmacy_links(q) if q else [],
        "pharmacy_note": PHARMACY_NOTE,
        "facts": FACTS,
        "advice": ADVICE,
    }
