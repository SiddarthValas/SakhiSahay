"""Build the anemia feature table from the Eyes-defy-anemia dataset.

Usage:
    python -m evaluation.anemia_build_features --data-dir "/path/to/dataset anemia"

Writes backend/data/anemia/features.csv (one row per subject) and an audit log.

Design decisions (all documented in docs/evaluation/anemia-results.md):
* Colour is read from the ORIGINAL photo (JPG); the hand-segmented PNG is used
  only as a mask. The PNGs are the same frame resized to 800x1067, so masks line
  up with the photo after resizing. Reading colour from the JPG means training
  data goes through the same decoding path as a user's upload.
* Two ROI settings per subject:
    expert : the dataset's hand-drawn palpebral mask
    auto   : a simulated user crop (mask bounding box + 15% margin on each side)
             segmented automatically with features.auto_mask. This is what the
             app actually does, so it is the realistic number.
* Labels: WHO thresholds for non-pregnant adults: Hb < 12.0 g/dL (women),
  Hb < 13.0 g/dL (men).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

from app.anemia.features import FEATURE_NAMES, TooFewPixels, auto_mask, extract_features

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "data" / "anemia"
WHO_THRESHOLD = {"F": 12.0, "M": 13.0}
BOX_MARGIN = 0.15

# Subjects whose mask is not a segmentation of their own photo (found in the audit:
# a rectangular crop that does not line up with the JPG).
KNOWN_BAD_MASKS = {("India", 2)}


def load_mask(path: Path) -> np.ndarray:
    a = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    if a is None:
        raise ValueError(f"cannot read {path}")
    if a.dtype == np.uint16:
        a = (a / 257).astype(np.uint8)
    if a.ndim == 2:
        return a > 0
    rgb = a[..., :3]
    if a.shape[2] == 4 and (a[..., 3] == 0).any():
        return a[..., 3] > 0                      # transparent background
    return ~(rgb >= 250).all(axis=-1)             # white background


def parse_hb(v) -> float | None:
    try:
        return float(str(v).replace(",", "."))
    except ValueError:
        return None


def subject_files(folder: Path) -> tuple[Path | None, Path | None]:
    jpg = next((f for f in folder.iterdir() if f.suffix.lower() == ".jpg"), None)
    pal = next(
        (f for f in folder.iterdir() if f.name.endswith("palpebral.png") and "forniceal" not in f.name),
        None,
    )
    return jpg, pal


def simulate_user_box(mask: np.ndarray, margin: float = BOX_MARGIN) -> tuple[int, int, int, int]:
    ys, xs = np.nonzero(mask)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    dy, dx = int((y1 - y0) * margin), int((x1 - x0) * margin)
    h, w = mask.shape
    return max(0, y0 - dy), min(h, y1 + dy), max(0, x0 - dx), min(w, x1 + dx)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", required=True)
    args = ap.parse_args()
    data = Path(args.data_dir)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    rows, audit = [], []
    for cohort in ("India", "Italy"):
        meta = pd.read_excel(data / cohort / f"{cohort}.xlsx")
        for _, m in meta.iterrows():
            num = int(m["Number"])
            hb = parse_hb(m["Hgb"])
            sex = str(m["Gender"]).strip().upper()[:1]
            rec = {"cohort": cohort, "number": num}
            if hb is None:
                audit.append({**rec, "excluded": "no Hb value"})
                continue
            if (cohort, num) in KNOWN_BAD_MASKS:
                audit.append({**rec, "excluded": "mask is not a segmentation of the photo"})
                continue
            jpg, pal = subject_files(data / cohort / str(num))
            if jpg is None or pal is None:
                audit.append({**rec, "excluded": "no photo or no palpebral mask"})
                continue
            mask = load_mask(pal)
            img = cv2.imread(str(jpg), cv2.IMREAD_COLOR)  # applies EXIF orientation
            img = cv2.resize(img, (mask.shape[1], mask.shape[0]), interpolation=cv2.INTER_AREA)
            rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
            try:
                f_exp = extract_features(rgb, mask)
            except TooFewPixels as e:
                audit.append({**rec, "excluded": f"expert mask: {e}"})
                continue
            y0, y1, x0, x1 = simulate_user_box(mask)
            crop = rgb[y0:y1, x0:x1]
            am = auto_mask(crop)
            em = mask[y0:y1, x0:x1]
            inter, union = (am & em).sum(), (am | em).sum()
            try:
                f_auto = extract_features(crop, am)
                auto_ok = 1
            except TooFewPixels:
                f_auto, auto_ok = {k: np.nan for k in FEATURE_NAMES + ["n_pixels"]}, 0
            row = {
                **rec,
                "hb": hb,
                "sex": sex,
                "age": int(m["Age"]),
                "anemic": int(hb < WHO_THRESHOLD.get(sex, 12.0)),
                **{f"exp_{k}": v for k, v in f_exp.items()},
                **{f"auto_{k}": v for k, v in f_auto.items()},
                "auto_ok": auto_ok,
                "auto_iou": float(inter / union) if union else 0.0,
            }
            rows.append(row)
            audit.append({**rec, "excluded": ""})

    df = pd.DataFrame(rows)
    df.to_csv(OUT_DIR / "features.csv", index=False)
    pd.DataFrame(audit).to_csv(OUT_DIR / "audit.csv", index=False)
    summary = {
        "subjects_used": len(df),
        "by_cohort": df.groupby("cohort").size().to_dict(),
        "anemic_by_cohort": df.groupby("cohort")["anemic"].sum().to_dict(),
        "excluded": [a for a in audit if a["excluded"]],
        "auto_ok": int(df["auto_ok"].sum()),
        "auto_iou_median": float(df["auto_iou"].median()),
    }
    print(json.dumps(summary, indent=2, default=int))
    return 0


if __name__ == "__main__":
    sys.exit(main())
