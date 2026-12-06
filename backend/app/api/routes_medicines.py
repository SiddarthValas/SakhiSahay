"""Jan Aushadhi lookup: is a prescribed medicine on the government generic list, and where is a Kendra.

Reads no personal record and sends nothing anywhere; the list is a committed file."""
from __future__ import annotations

from fastapi import APIRouter, Query
from pydantic import BaseModel

from app.medicines.jan_aushadhi import lookup

router = APIRouter(prefix="/api/medicines", tags=["medicines"])


class MedicineOut(BaseModel):
    drug_code: str
    name: str
    unit_size: str


class ListSource(BaseModel):
    title: str
    url: str
    as_of: str


class KendraFinder(BaseModel):
    official_site: str
    maps_url: str
    app: str
    helpline: str
    how: list[str]


class PharmacyLink(BaseModel):
    name: str
    url: str


class Fact(BaseModel):
    text: str
    source: str
    url: str


class JanAushadhiResponse(BaseModel):
    query: str | None
    list_available: bool
    total_on_list: int
    matches: list[MedicineOut]
    list_source: ListSource
    price_note: str
    kendra: KendraFinder
    online_pharmacies: list[PharmacyLink]
    pharmacy_note: str
    facts: list[Fact]
    advice: str


@router.get("/jan-aushadhi", response_model=JanAushadhiResponse)
def jan_aushadhi(q: str | None = Query(None, max_length=80), city: str | None = Query(None, max_length=60)):
    return lookup(q, city)
