"""Turn the official PIB annexure PDF into data/medicines/jan_aushadhi_medicines.csv.

    python -m app.medicines.build_list --pdf ~/Downloads/doc202626781701.pdf

The annexure is a table: S. No. | Drug Code | Generic Name of Item | Unit Size. Rows are rebuilt from word
positions page by page; names that wrap over two lines are joined. The script checks the row count
against the 2110 the title states and stops if many rows are missing.
"""
from __future__ import annotations

import argparse
import csv
import re
from pathlib import Path

from app.medicines.jan_aushadhi import LIST_PATH

EXPECTED = 2110


def clean(cell: object) -> str:
    return re.sub(r"\s+", " ", str(cell or "")).strip()


def read_rows(pdf: Path) -> list[dict]:
    """Rebuild the 4-column table from word positions (the PDF's table borders are too loose for a table finder).

    Column edges come from the header words on each page ("Drug", "Generic", "Unit"). A row starts where the
    S. No. column holds a number; lines below it without one continue the wrapped name or pack size."""
    import pymupdf

    rows: dict[int, dict] = {}
    with pymupdf.open(pdf) as doc:
        for page in doc:
            words = page.get_text("words")  # x0, y0, x1, y1, text, block, line, word
            head = {w[4]: w[0] for w in words if w[4] in ("Drug", "Generic", "Unit")}
            if len(head) < 3:
                continue
            edges = [head["Drug"] - 3, head["Generic"] - 3, head["Unit"] - 3]
            header_y = max(w[3] for w in words if w[4] in ("Generic", "Unit"))
            lines: dict[int, list] = {}
            for w in words:
                if w[1] <= header_y + 1:
                    continue
                lines.setdefault(round(w[1] / 3), []).append(w)
            current: dict | None = None
            for key in sorted(lines):
                cols = ["", "", "", ""]
                for w in sorted(lines[key], key=lambda w: w[0]):
                    c = sum(w[0] >= e for e in edges)
                    cols[c] = (cols[c] + " " + w[4]).strip()
                if cols[0].isdigit():
                    current = {"sno": int(cols[0]), "drug_code": cols[1], "name": cols[2], "unit_size": cols[3]}
                    rows[current["sno"]] = current
                elif current is not None and not cols[0]:
                    current["drug_code"] = (current["drug_code"] + cols[1]).strip()
                    current["name"] = (current["name"] + " " + cols[2]).strip()
                    current["unit_size"] = (current["unit_size"] + " " + cols[3]).strip()
    out = []
    for k in sorted(rows):
        r = rows[k]
        if r["name"]:
            out.append({"drug_code": clean(r["drug_code"]), "name": clean(r["name"]), "unit_size": clean(r["unit_size"])})
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf", type=Path, required=True)
    ap.add_argument("--out", type=Path, default=LIST_PATH)
    a = ap.parse_args()
    rows = read_rows(a.pdf.expanduser())
    print(f"{len(rows)} rows read (title says {EXPECTED})")
    if len(rows) < EXPECTED * 0.97:
        print("Too many rows missing; not writing the list.")
        return 1
    a.out.parent.mkdir(parents=True, exist_ok=True)
    with a.out.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["drug_code", "name", "unit_size"])
        w.writeheader()
        w.writerows(rows)
    print(f"-> {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
