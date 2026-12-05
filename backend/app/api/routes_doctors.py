"""Doctor Connect: real hand-offs, no fictional doctors.

SakhiSahay does not book appointments itself. There is no public API for
private booking platforms (Practo offers none to third parties), so the app
hands the user over to:
  * eSanjeevani OPD - the Government of India's free video consultation service
    (https://esanjeevani.mohfw.gov.in), where she can upload her visit summary;
  * Practo's public city + specialty listing pages (verified pattern
    https://www.practo.com/<city>/gynecologist and /general-physician);
  * a Google Maps search, for towns Practo does not cover.
SakhiSahay is not affiliated with any of these services.
"""

from __future__ import annotations

import re
from typing import Literal
from urllib.parse import quote_plus

from fastapi import APIRouter, Query
from pydantic import BaseModel

from app.services.emergency_contacts import INDIA_EMERGENCY

router = APIRouter(prefix="/api/doctors", tags=["doctor-connect"])

Specialty = Literal["gynecologist", "general-physician"]
SPECIALTY_LABEL = {"gynecologist": "gynaecologist", "general-physician": "general physician"}
ESANJEEVANI_URL = "https://esanjeevani.mohfw.gov.in"


class HandOff(BaseModel):
    id: str
    name: str
    url: str
    cost: str
    how: list[str]
    note: str


class HandOffs(BaseModel):
    city: str | None
    specialty: Specialty
    options: list[HandOff]
    notice: str = "SakhiSahay is not affiliated with these services and does not book appointments or share your data with them."


class Helpline(BaseModel):
    number: str
    name: str
    when: str


HELPLINES = [
    Helpline(number="108", name="Ambulance (emergency)", when="Heavy bleeding, fainting, severe pain, fits, breathing trouble"),
    Helpline(number=INDIA_EMERGENCY, name="National emergency number", when="Any emergency, including danger to your safety"),
    Helpline(number="102", name="Mother and child transport (JSSK)", when="Free transport for pregnant women and sick infants"),
    Helpline(number="181", name="Women helpline", when="Violence, harassment or needing support"),
    Helpline(number="14416", name="Tele-MANAS", when="Free mental-health support, 24x7"),
]


def city_slug(city: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", city.strip().lower()).strip("-")


@router.get("/options", response_model=HandOffs)
def options(city: str | None = Query(None, max_length=60), specialty: Specialty = "gynecologist") -> HandOffs:
    label = SPECIALTY_LABEL[specialty]
    opts = [
        HandOff(
            id="esanjeevani",
            name="eSanjeevani OPD (Government of India)",
            url=ESANJEEVANI_URL,
            cost="Free",
            how=[
                "Open the site and register as a patient with your mobile number (OTP).",
                "Log in, choose your state's OPD and a specialty, and request a consultation.",
                "Upload your SakhiSahay visit summary (saved as PDF) as a previous report.",
                "Wait for the video call and download your e-prescription afterwards.",
            ],
            note="Video consultation with a government doctor from home.",
        )
    ]
    if city and city_slug(city):
        slug = city_slug(city)
        opts.append(
            HandOff(
                id="practo",
                name=f"Practo: {label}s in {city.strip().title()}",
                url=f"https://www.practo.com/{slug}/{specialty}",
                cost="Paid (the doctor's fee is shown on Practo)",
                how=["Pick a doctor, then book an in-clinic visit or an online consultation on Practo.", "Bring or share your visit summary."],
                note="If Practo shows no doctors for your town, use the map search.",
            )
        )
        opts.append(
            HandOff(
                id="maps",
                name=f"Nearby {label}s and government hospitals on Google Maps",
                url=f"https://www.google.com/maps/search/{quote_plus(label + ' near ' + city.strip())}",
                cost="Varies; government hospitals are free or low-cost",
                how=["Check opening hours and call before you go."],
                note="Works for any town.",
            )
        )
    return HandOffs(city=city.strip() if city else None, specialty=specialty, options=opts)


@router.get("/helplines", response_model=list[Helpline])
def helplines() -> list[Helpline]:
    return HELPLINES
