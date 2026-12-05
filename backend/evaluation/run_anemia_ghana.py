"""Does a second conjunctiva dataset (Ghana) help the eyelid anaemia check for Indian women?

    python -m evaluation.run_anemia_ghana /path/to/nt7r8hv2pz-1.zip   (or a folder of the dataset's images)

Data: Appiahene, Asare, Donkoh, "Application of Machine Learning in Detecting Iron Deficiency Anemia Using
Conjunctiva image Dataset from Ghana", Mendeley Data v1 (2022), doi:10.17632/nt7r8hv2pz.1, CC BY 4.0.
Children aged 5 and under, 10 Ghanaian hospitals, ambient light, 12 MP tablet camera. Images are conjunctiva
crops (transparent background) labelled anaemic / non-anaemic from laboratory Hb; Hb values, age and sex are
not in the download. The download also holds augmented copies.

Protocol (fixed before any Ghana result was seen)
* Use only un-augmented files (no " (n)" suffix). Labels from the file name: "Anemic-..." = anaemic,
  "Non-..." = not. "Anemic-Conj-N-..." is ambiguous and is left out. Images whose colour features are
  identical to an earlier one are dropped (duplicates).
* Conjunctiva mask = the crop's opaque pixels, so the matching Eyes-defy features are the expert-mask ones
  (exp_*), colour only (no sex: Ghana has none). Same 12 colour features, glare and shadow removed as in the app.
* A. Baseline: LR on Eyes-defy only, 20 x stratified 5-fold CV (same splits as run_anemia_eval).
  B. Same splits, all Ghana images added to every training fold (never to a test fold).
  Headline: within-India AUC, B vs A. C. External: Eyes-defy model scored on Ghana. D. Ghana-only CV.
* Decision rule: the app changes only if B beats A on India by >= 0.03 AUC; otherwise reported, not deployed.
"""
from __future__ import annotations

import io
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold

from app.anemia.features import FEATURE_NAMES, TooFewPixels, extract_features
from evaluation.run_anemia_eval import DATA, FOLDS, REPEATS, SEED, auc_ci, fmt_auc, lr

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT.parent / "docs" / "evaluation" / "anemia-ghana.md"


def label_for(name: str) -> int | None:
    n = name.lower()
    if n.startswith("anemic-conj-n"):
        return None
    if n.startswith("non"):
        return 0
    if n.startswith("anemic"):
        return 1
    return None


def load_ghana(zip_path: Path) -> tuple[pd.DataFrame, dict]:
    rows, stats = [], {"files": 0, "augmented": 0, "ambiguous": 0, "too_few_pixels": 0, "duplicates": 0}
    seen = set()
    if zip_path.is_dir():
        entries = [(p.name, p.read_bytes) for p in sorted(zip_path.iterdir())]
    else:
        z = zipfile.ZipFile(zip_path)
        entries = [(Path(i.filename).name, (lambda i=i: z.read(i))) for i in sorted(z.infolist(), key=lambda i: i.filename)]
    if True:
        for name, read in entries:
            if not name.lower().endswith((".png", ".jpg", ".jpeg")):
                continue
            stats["files"] += 1
            if " (" in name:
                stats["augmented"] += 1
                continue
            y = label_for(name)
            if y is None:
                stats["ambiguous"] += 1
                continue
            im = Image.open(io.BytesIO(read()))
            rgba = np.array(im.convert("RGBA"))
            mask = rgba[:, :, 3] > 200 if im.mode in ("RGBA", "LA", "P") else rgba[:, :, :3].sum(2) > 30
            try:
                f = extract_features(rgba[:, :, :3], mask)
            except TooFewPixels:
                stats["too_few_pixels"] += 1
                continue
            key = tuple(round(f[c], 6) for c in FEATURE_NAMES)
            if key in seen:
                stats["duplicates"] += 1
                continue
            seen.add(key)
            rows.append({"file": name, "anemic": y, **{c: f[c] for c in FEATURE_NAMES}})
    return pd.DataFrame(rows), stats


def main() -> int:
    zip_path = Path(sys.argv[1])
    gh, stats = load_ghana(zip_path)
    ed = pd.read_csv(DATA)
    x_ed = ed[[f"exp_{c}" for c in FEATURE_NAMES]].to_numpy(float)
    y_ed = ed["anemic"].to_numpy(int)
    strata = (ed["cohort"] + "_" + ed["anemic"].astype(str)).to_numpy()
    india = (ed["cohort"] == "India").to_numpy()
    italy = ~india
    x_gh, y_gh = gh[FEATURE_NAMES].to_numpy(float), gh["anemic"].to_numpy(int)

    pa, pb = np.zeros((REPEATS, len(y_ed))), np.zeros((REPEATS, len(y_ed)))
    for r in range(REPEATS):
        for tr, te in StratifiedKFold(FOLDS, shuffle=True, random_state=SEED + r).split(x_ed, strata):
            pa[r, te] = lr().fit(x_ed[tr], y_ed[tr]).predict_proba(x_ed[te])[:, 1]
            xb, yb = np.vstack([x_ed[tr], x_gh]), np.concatenate([y_ed[tr], y_gh])
            pb[r, te] = lr().fit(xb, yb).predict_proba(x_ed[te])[:, 1]
    rng = np.random.default_rng(SEED)
    a, b = pa.mean(0), pb.mean(0)
    res = {k: (auc_ci(y_ed[m], a[m], rng), auc_ci(y_ed[m], b[m], rng)) for k, m in (("India", india), ("Italy", italy))}
    ext = auc_ci(y_gh, lr().fit(x_ed, y_ed).predict_proba(x_gh)[:, 1], rng)
    pg = np.zeros((REPEATS, len(y_gh)))
    for r in range(REPEATS):
        for tr, te in StratifiedKFold(FOLDS, shuffle=True, random_state=SEED + r).split(x_gh, y_gh):
            pg[r, te] = lr().fit(x_gh[tr], y_gh[tr]).predict_proba(x_gh[te])[:, 1]
    own = auc_ci(y_gh, pg.mean(0), rng)
    gain = res["India"][1][0] - res["India"][0][0]
    decision = "adopt" if gain >= 0.03 else "do not adopt"

    L = [
        "# Eyelid anaemia check: does a second dataset (Ghana) help?",
        "",
        "Generated by `python -m evaluation.run_anemia_ghana`. Protocol and decision rule are in the script header,",
        "fixed before any Ghana result was seen.",
        "",
        f"Ghana download: {stats['files']} image files; {stats['augmented']} augmented copies, {stats['ambiguous']} "
        f"ambiguous labels, {stats['too_few_pixels']} too small, {stats['duplicates']} duplicates left out. "
        f"Used: {len(gh)} children ({int(y_gh.sum())} anaemic, {y_gh.mean():.0%}).",
        "",
        "Features: 12 colour features of the hand/automatically cropped conjunctiva (Eyes-defy expert mask, Ghana crop),",
        "logistic regression, no sex (Ghana has none). 20 x 5-fold CV on Eyes-defy; AUC with 95% bootstrap CI.",
        "",
        "| Evaluated on | A: trained on Eyes-defy only | B: + Ghana in every training fold |",
        "|---|---|---|",
        f"| India (Eyes-defy, {int(india.sum())} women and men) | {fmt_auc(res['India'][0])} | {fmt_auc(res['India'][1])} |",
        f"| Italy (Eyes-defy, {int(italy.sum())}) | {fmt_auc(res['Italy'][0])} | {fmt_auc(res['Italy'][1])} |",
        "",
        f"- External test, Eyes-defy model on Ghana children: AUC {fmt_auc(ext)}.",
        f"- Ghana alone, 5-fold CV: AUC {fmt_auc(own)}.",
        f"- Change on India: {gain:+.3f} AUC. Decision rule (>= +0.03 to change the app): **{decision}**.",
        "",
        "## Limits",
        "",
        "- Ghana subjects are children under 6 (WHO cut-off 11 g/dL), photographed under ambient light; Eyes-defy",
        "  subjects are adults photographed with a macro lens under controlled light. Hb values are not available,",
        "  so only the binary label is used. File names are the only label source; the ambiguous group is excluded.",
        "- One image per file name is used; augmented copies are dropped so no image appears in train and test twice.",
    ]
    REPORT.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
