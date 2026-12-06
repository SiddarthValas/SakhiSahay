"""Do pretrained CNN image features beat the colour features for eyelid-photo anaemia screening?

    python -m evaluation.anemia_cnn_eval crops --data-dir "/path/to/dataset anemia"   # 1. crops (needs opencv)
    python -m evaluation.anemia_cnn_eval embed      # 2. embeddings (needs torch + torchvision; ImageNet weights)
    python -m evaluation.anemia_cnn_eval evaluate   # 3. CV evaluation -> docs/evaluation/anemia-cnn.md

Same 214 subjects, same crop (the auto ROI the app uses: palpebral-mask bounding box + 15%), same protocol as
run_anemia_eval.py (20 x repeated stratified 5-fold CV, stratified on cohort x anaemic, AUC with 95% bootstrap CI).
The CNNs are frozen ImageNet backbones (ResNet-50, EfficientNet-B0); only a logistic regression is trained on top,
with PCA fitted inside each training fold, because 214 photos are far too few to fine-tune a network.

Decision rule, fixed before the first run: a CNN model replaces the deployed colour model only if its India AUC
is at least 0.05 higher AND the lower end of its 95% CI is at least 0.65. Otherwise the colour model stays and the
CNN result is reported as tried.
"""
from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.decomposition import PCA
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from app.anemia.features import FEATURE_NAMES
from evaluation.run_anemia_eval import DATA, SEED, auc_ci, cv_classify, design, fmt_auc, lr

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "evaluation" / ".cache"
REPORT = ROOT.parent / "docs" / "evaluation" / "anemia-cnn.md"
BACKBONES = ("resnet50", "efficientnet_b0")
MIN_GAIN, MIN_LOWER = 0.05, 0.65


def _crops(df: pd.DataFrame, data_dir: Path):
    import cv2

    from evaluation.anemia_build_features import load_mask, simulate_user_box, subject_files

    for cohort, number in zip(df["cohort"], df["number"]):
        jpg, pal = subject_files(data_dir / cohort / str(number))
        img = cv2.cvtColor(cv2.imread(str(jpg)), cv2.COLOR_BGR2RGB)
        mask = load_mask(pal)
        if mask.shape != img.shape[:2]:
            mask = cv2.resize(mask.astype(np.uint8), (img.shape[1], img.shape[0]), interpolation=cv2.INTER_NEAREST) > 0
        y0, y1, x0, x1 = simulate_user_box(mask)
        yield img[y0:y1, x0:x1]


CROPS = CACHE / "anemia_crops"


def save_crops(data_dir: Path) -> None:
    from PIL import Image

    df = pd.read_csv(DATA)
    CROPS.mkdir(parents=True, exist_ok=True)
    for i, c in enumerate(_crops(df, data_dir)):
        im = Image.fromarray(c)
        im.thumbnail((512, 512))  # the CNNs see 224 px; 512 keeps detail and keeps the cache small
        im.save(CROPS / f"{i:03d}.png")
    print(f"{len(df)} crops -> {CROPS}")


def embed() -> None:
    import torch
    import torchvision.models as tvm
    from PIL import Image

    df = pd.read_csv(DATA)
    device = "mps" if torch.backends.mps.is_available() else ("cuda" if torch.cuda.is_available() else "cpu")
    crops = [Image.open(CROPS / f"{i:03d}.png").convert("RGB") for i in range(len(df))]
    for name in BACKBONES:
        weights = {"resnet50": tvm.ResNet50_Weights.IMAGENET1K_V2,
                   "efficientnet_b0": tvm.EfficientNet_B0_Weights.IMAGENET1K_V1}[name]
        model = getattr(tvm, name)(weights=weights)
        if name == "resnet50":
            model.fc = torch.nn.Identity()
        else:
            model.classifier = torch.nn.Identity()
        model.eval().to(device)
        tf = weights.transforms()
        feats = []
        with torch.no_grad():
            for c in crops:
                x = tf(c).unsqueeze(0).to(device)
                feats.append(model(x).float().cpu().numpy()[0])
        arr = np.stack(feats)
        np.save(CACHE / f"anemia_cnn_{name}.npy", arr)
        print(f"{name}: {arr.shape} on {device} -> {CACHE / f'anemia_cnn_{name}.npy'}")


def cnn_lr(n_components: int = 20):
    return lambda: make_pipeline(StandardScaler(), PCA(n_components=n_components, random_state=SEED),
                                 LogisticRegression(C=0.1, max_iter=3000))


def evaluate() -> int:
    df = pd.read_csv(DATA)
    y = df["anemic"].to_numpy()
    strata = (df["cohort"] + "_" + df["anemic"].astype(str)).to_numpy()
    india = (df["cohort"] == "India").to_numpy()
    italy = ~india
    rng = np.random.default_rng(SEED)
    colour = design(df, "auto", FEATURE_NAMES, True)

    configs = [("Colour features + sex, LR (deployed)", colour, lr)]
    for name in BACKBONES:
        path = CACHE / f"anemia_cnn_{name}.npy"
        if not path.exists():
            print(f"missing {path}; run the embed step first")
            return 1
        emb = np.load(path)
        configs.append((f"{name} features, PCA 20 + LR", emb, cnn_lr(20)))
        configs.append((f"{name} features + colour + sex, PCA 20 + LR", np.column_stack([emb, colour]), cnn_lr(20)))

    rows = []
    for name, x, make in configs:
        probs, _ = cv_classify(make, x, y, strata, with_thresholds=False)
        p = probs.mean(axis=0)
        row = {"name": name, "all": auc_ci(y, p, rng), "india": auc_ci(y[india], p[india], rng),
               "italy": auc_ci(y[italy], p[italy], rng)}
        rows.append(row)
        print(f"{name:48s} all {fmt_auc(row['all'])}  India {fmt_auc(row['india'])}  Italy {fmt_auc(row['italy'])}")

    base = rows[0]["india"]
    best = max(rows[1:], key=lambda r: r["india"][0])
    passes = best["india"][0] - base[0] >= MIN_GAIN and best["india"][1] >= MIN_LOWER
    verdict = (f"**{best['name']} passes the rule** (India AUC {best['india'][0]:.2f} vs {base[0]:.2f})." if passes else
               f"**No CNN model passes the rule.** Best India AUC {best['india'][0]:.2f} ({best['name']}) vs "
               f"{base[0]:.2f} for the colour model; a gain of {MIN_GAIN:.2f} with a CI lower end of at least "
               f"{MIN_LOWER:.2f} was required. The colour model stays.")
    lines = [
        "# Eyelid-photo anaemia: pretrained CNN features vs colour features",
        "",
        f"Generated by `python -m evaluation.anemia_cnn_eval evaluate` on {date.today().isoformat()}. Same 214 subjects, "
        "same auto-ROI crop and the same 20 x 5-fold CV as [anemia-results.md](anemia-results.md). Frozen ImageNet "
        "backbones; PCA (20 components) and logistic regression are fitted inside each training fold.",
        "",
        f"Decision rule, fixed before the first run: replace the colour model only if India AUC rises by at least "
        f"{MIN_GAIN:.2f} and its 95% CI lower end is at least {MIN_LOWER:.2f}.",
        "",
        "| Model | All | India | Italy |",
        "|---|---|---|---|",
        *[f"| {r['name']} | {fmt_auc(r['all'])} | {fmt_auc(r['india'])} | {fmt_auc(r['italy'])} |" for r in rows],
        "",
        verdict,
        "",
        "India has 93 subjects, 27 of them not anaemic, so India AUC intervals are about +/-0.12 wide; differences "
        "smaller than that are not evidence either way.",
    ]
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(verdict, "->", REPORT)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("crops")
    c.add_argument("--data-dir", type=Path, required=True)
    sub.add_parser("embed")
    sub.add_parser("evaluate")
    a = ap.parse_args()
    if a.cmd == "crops":
        save_crops(a.data_dir.expanduser())
        return 0
    if a.cmd == "embed":
        embed()
        return 0
    return evaluate()


if __name__ == "__main__":
    raise SystemExit(main())
