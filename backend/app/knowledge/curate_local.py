"""Build local-only text snapshots for copyrighted Indian sources from PDFs the user downloaded.

    python -m app.knowledge.curate_local fogsi --pdf ~/Downloads/Fogsi-Focus-PCOS-Practice-Points_PCOS-and-Lifestyle-Modification.pdf
    python -m app.knowledge.curate_local icmr-nin --pdf ~/Downloads/DGI24thJune2024fin.pdf
    python -m app.knowledge.ingest --offline --only fogsi-pcos-lifestyle-2024 icmr-nin-dietary-guidelines-2024

Permission: ICMR-NIN and FOGSI allowed their use in this major project, including the public demo, as long as it
is not sold (December 2026; see docs/knowledge-sources.md). That covers using the text in the app, not
republishing it, so the text is written to data/knowledge/local/ (git-ignored) and indexed on the machine that
runs the backend; the public repository holds these selection rules, not the text. Answers cite and link the original.

What is kept: patient-relevant guidance on diet, physical activity, weight, sleep and stress. What is left out,
on purpose: drug and supplement sections and doses (the app gives no dosing), study statistics, methodology,
committee lists and references.
"""
from __future__ import annotations

import argparse
import json
import re
from datetime import date
from pathlib import Path

from app.config import get_settings

DRUGS = re.compile(r"\b(metformin|myo-?inositol|inositol|letrozole|clomiphene|\bCC\b|gonadotropin|IVF|"
                   r"supplementation|supplementing|mg\b|IU\b|mcg\b|tablets?|capsules?)|\d\s*(mg|µg|mcg|IU)\b", re.I)
STATS = re.compile(r"(95% ?CI|\bp ?[<=]|\bMD ?=|I²|HOMA|\bRCTs?\b|meta-analysis|randomi[sz]ed|odds ratio|"
                   r"systematic review|\(n=\d+\))", re.I)
STATS_CASED = re.compile(r"\bOR\b")  # odds ratio; case-sensitive so the word "or" is kept


def local_dir() -> Path:
    d = get_settings().knowledge_dir / "local"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _lines(pdf: Path, pages: range | None = None) -> list[str]:
    import pymupdf

    out: list[str] = []
    with pymupdf.open(pdf) as doc:
        for i, page in enumerate(doc):
            if pages is not None and i not in pages:
                continue
            for b in page.get_text("blocks"):
                t = re.sub(r"\s+", " ", b[4]).strip()
                if t:
                    out.append(t)
    return out


def _join(lines: list[str]) -> str:
    text = " ".join(lines)
    text = re.sub(r"\s*[•·]\s*", " ", text)                   # stray bullet glyphs
    text = re.sub(r"(\w)- (\w)", r"\1-\2", text)          # words hyphenated across lines
    text = re.sub(r"(?<=[a-z\.\)])\d{1,2}(,\d{1,2})*(?=[\s\.]|$)", "", text)  # reference numbers after words
    return re.sub(r"\s+", " ", text).strip()


def _keep(paragraph: str) -> bool:
    return not DRUGS.search(paragraph) and not STATS.search(paragraph) and not STATS_CASED.search(paragraph)


def _sentences_kept(paragraph: str) -> str:
    sents = re.split(r"(?<=[.!?])\s+", paragraph)
    return " ".join(s for s in sents if _keep(s)).strip()


# ---- FOGSI Focus: PCOS and Lifestyle Modification ----------------------------------------------------------

FOGSI_ID = "fogsi-pcos-lifestyle-2024"
FOGSI_SECTIONS = [
    "Lifestyle modifications and PCOS: Elucidating the link",
    "Weight reduction in PCOS women",
    "Role of macronutrients in PCOS women",
    "Carbohydrates",
    "Proteins",
    "Fats",
    "Indian perspective on diet in PCOS",
    "Benefits of dietary patterns for PCOS",
    "Effectiveness of physical activity in PCOS",
    "Behavioural interventions for PCOS",
    "Psychological aspects in PCOS",
    "Sleep and PCOS",
]
FOGSI_STOP = ("Clinical evidence", "Micronutrients for PCOS", "Practice points")
FOGSI_SKIP = ("PCOS practice Points",)  # running page header


def curate_fogsi(pdf: Path) -> tuple[str, list[str]]:
    lines = _lines(pdf)
    parts: list[str] = ["# PCOS and lifestyle: FOGSI practice points (lifestyle sections)"]
    warnings = ["drug, supplement, statistics, methodology and reference sections left out"]
    for i, title in enumerate(FOGSI_SECTIONS):
        try:
            start = lines.index(title) + 1
        except ValueError:
            warnings.append(f"section not found: {title}")
            continue
        body: list[str] = []
        for line in lines[start:]:
            if re.fullmatch(r"\d{1,2}", line) or line in FOGSI_SKIP:
                continue  # page numbers and running headers
            if line in FOGSI_SECTIONS or line.startswith(FOGSI_STOP):
                break
            body.append(line)
        text = _sentences_kept(_join(body))
        if text:
            parts.append(f"## {title}\n\n{text}")
    # The lifestyle practice points (the drug and supplement points are left out).
    try:
        pp = lines.index("Practice points", lines.index("Sleep and PCOS"))
    except ValueError:
        pp = -1
    if pp >= 0:
        tail = []
        for l in lines[pp + 1:]:
            if l.startswith("References"):
                break
            if not re.fullmatch(r"\d{1,2}", l) and l != "Practice points":
                tail.append(l)
        bullets = _join(tail)
        points = [p.strip() for p in re.split(r"\(Grade [ABC], level \w+\)", bullets, flags=re.I) if p.strip()]
        kept = [p for p in (re.sub(r"\s*•\s*", " ", p).strip() for p in points) if _keep(p) and len(p) > 30
                and not p.startswith("References")]
        if kept:
            parts.append("## Practice points on lifestyle\n\n" + "\n\n".join(re.sub(r"\s+", " ", k) for k in kept))
    return "\n\n".join(parts) + "\n", warnings


# ---- ICMR-NIN Dietary Guidelines for Indians (2024) ---------------------------------------------------------

ICMR_ID = "icmr-nin-dietary-guidelines-2024"
# Printed page number -> PDF page index is +16 (printed page 1 is PDF page 17). Ranges are PDF page indexes.
# Kept: the guidelines on women's health questions (balanced diet, pregnancy and breastfeeding, adolescent girls,
# weight, physical activity). Left out, so one long book does not crowd out the other sources: vegetables, fats,
# protein, salt, water, processed foods, infant feeding, food safety, cooking, the elderly, food labels, diet
# charts, tables and annexures. Those topics stay reachable through the linked original.
ICMR_SECTIONS: list[tuple[str, range]] = [
    ("Current diet and nutrition scenario in India", range(13, 15)),
    ("Guideline 1: Eat a variety of foods to ensure a balanced diet", range(17, 29)),
    ("Guideline 2: Ensure provision of extra food and healthcare during pregnancy and lactation", range(29, 37)),
    ("Guideline 3: Ensure exclusive breastfeeding for the first six months and continue breastfeeding till two "
     "years and beyond", range(37, 42)),
    ("Guideline 5: Ensure adequate and appropriate diets for children and adolescents both in health and sickness",
     range(53, 63)),
    ("Guideline 9: Adopt a healthy lifestyle to prevent abdominal obesity, overweight and overall obesity",
     range(78, 85)),
    ("Guideline 10: Be physically active and exercise regularly to maintain good health", range(85, 89)),
]
ICMR_HEADER = re.compile(r"^(ICMR-National Institute of Nutrition|Dietary Guidelines for Indians|RATIONALE|"
                         r"GUIDELINE ?\d+|\d{1,3})$", re.I)
ICMR_CAPTION = re.compile(r"^(Table|Figure|Fig\.|Source|Note|\*|Annexure)", re.I)


def _prose(block: str) -> bool:
    words = block.split()
    if len(words) < 8 or any(len(w) > 28 for w in words):
        return False  # fragments, table cells, and headings printed without spaces
    digits = sum(c.isdigit() for c in block)
    lower = sum(1 for w in words if w[:1].islower())
    return digits / max(len(block), 1) < 0.08 and lower / len(words) > 0.5


def curate_icmr(pdf: Path) -> tuple[str, list[str]]:
    import pymupdf

    parts = ["# Dietary Guidelines for Indians (2024): ICMR-National Institute of Nutrition (selected guidelines)"]
    warnings = ["tables, diet charts, figures, annexures, supplement doses and sections not about adult women left out"]
    with pymupdf.open(pdf) as doc:
        if doc.page_count != 148:
            warnings.append(f"expected 148 pages, found {doc.page_count}; check the page ranges")
        for title, pages in ICMR_SECTIONS:
            main: list[str] = []
            points: list[str] = []
            target = main
            for i in pages:
                for b in doc[i].get_text("blocks"):
                    block = re.sub(r"\s+", " ", b[4]).strip()
                    if not block or ICMR_HEADER.match(block):
                        continue
                    if block.upper().startswith("POINTS TO REGISTER"):
                        target = points
                        block = block[len("POINTS TO REGISTER"):].strip()
                        if not block:
                            continue
                    if ICMR_CAPTION.match(block) or not _prose(block):
                        continue
                    target.append(block)
            body = _sentences_kept(_join(main))
            pts = _sentences_kept(_join(points))
            if not body and not pts:
                warnings.append(f"no prose kept: {title}")
                continue
            section = f"## {title}"
            if body:
                section += f"\n\n{body}"
            if pts:
                section += f"\n\n## {title.split(':')[0]}: points to register\n\n{pts}"
            parts.append(section)
    return "\n\n".join(parts) + "\n", warnings


CURATORS = {"fogsi": (FOGSI_ID, curate_fogsi), "icmr-nin": (ICMR_ID, curate_icmr)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("source", choices=sorted(CURATORS))
    ap.add_argument("--pdf", type=Path, required=True)
    a = ap.parse_args()
    source_id, fn = CURATORS[a.source]
    pdf = a.pdf.expanduser()
    text, warnings = fn(pdf)
    d = local_dir()
    (d / f"{source_id}.txt").write_text(text, encoding="utf-8")
    meta = {
        "source_id": source_id,
        "accessed_date": date.today().isoformat(),
        "content_type": "pdf",
        "extraction_method": f"local curation (app/knowledge/curate_local.py) from {pdf.name}",
        "char_count": len(text),
        "warnings": warnings,
        "local_only": True,
    }
    (d / f"{source_id}.meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"{source_id}: {len(text)} chars -> {d / (source_id + '.txt')}")
    for w in warnings:
        print("  note:", w)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
