"""Evaluate eyelid-photo anemia screening on Eyes-defy-anemia.

Usage (after anemia_build_features):
    python -m evaluation.run_anemia_eval            # evaluate + write report
    python -m evaluation.run_anemia_eval --save-model

Protocol
* One photo per subject, so every split is subject-wise by construction.
* Repeated stratified 5-fold CV (20 repeats), stratified on cohort x anemic.
* Out-of-fold probabilities are averaged over repeats per subject; AUCs get a
  1000x bootstrap 95% CI over subjects.
* Screening thresholds are chosen INSIDE each training fold (inner 3-fold CV),
  never on the test fold.
* Pooled AUC is confounded by cohort (India 71% anemic vs Italy 19%), so the
  headline metrics are WITHIN-cohort AUCs, and a cohort-only baseline is shown.
"""
from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import mean_absolute_error, roc_auc_score
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from app.anemia.features import FEATURE_NAMES

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "anemia" / "features.csv"
REPORT = ROOT.parent / "docs" / "evaluation" / "anemia-results.md"
MODEL_OUT = ROOT / "app" / "anemia" / "model.json"

REPEATS = 20
FOLDS = 5
SEED = 7
RULE_OUT_SENS = 0.90   # below the low threshold -> "unlikely"
RULE_IN_SPEC = 0.85    # above the high threshold -> "likely"
WHO = {"F": 12.0, "M": 13.0}


def design(df: pd.DataFrame, roi: str, cols: list[str], with_sex: bool) -> np.ndarray:
    x = df[[f"{roi}_{c}" for c in cols]].to_numpy(dtype=float)
    if with_sex:
        x = np.column_stack([x, (df["sex"] == "F").to_numpy(dtype=float)])
    return x


def lr():
    return make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=2000))


def rf():
    return RandomForestClassifier(n_estimators=200, min_samples_leaf=3, random_state=SEED, n_jobs=-1)


def thresholds_from(p: np.ndarray, y: np.ndarray) -> tuple[float, float]:
    """Low threshold reaching RULE_OUT_SENS, high threshold reaching RULE_IN_SPEC."""
    pos, neg = np.sort(p[y == 1]), np.sort(p[y == 0])
    k = int(np.floor((1 - RULE_OUT_SENS) * len(pos)))
    low = pos[k] - 1e-9 if len(pos) else 0.5
    j = int(np.ceil(RULE_IN_SPEC * len(neg))) - 1
    high = neg[min(max(j, 0), len(neg) - 1)] + 1e-9 if len(neg) else 0.5
    return float(low), float(max(high, low))


def inner_thresholds(make, x, y, strata, seed, subset=None) -> tuple[float, float]:
    """Thresholds from inner-CV probabilities; `subset` restricts which training
    subjects the thresholds are fitted to (the model still trains on all)."""
    oof = np.zeros(len(y))
    for tr, te in StratifiedKFold(3, shuffle=True, random_state=seed).split(x, strata):
        oof[te] = make().fit(x[tr], y[tr]).predict_proba(x[te])[:, 1]
    if subset is not None:
        return thresholds_from(oof[subset], y[subset])
    return thresholds_from(oof, y)


def cv_classify(make, x, y, strata, with_thresholds=True, threshold_subset=None):
    probs = np.zeros((REPEATS, len(y)))
    zone = np.zeros((REPEATS, len(y)), dtype=int)  # 0 unlikely, 1 borderline, 2 likely
    for r in range(REPEATS):
        skf = StratifiedKFold(FOLDS, shuffle=True, random_state=SEED + r)
        for i, (tr, te) in enumerate(skf.split(x, strata)):
            m = make().fit(x[tr], y[tr])
            p = m.predict_proba(x[te])[:, 1]
            probs[r, te] = p
            if with_thresholds:
                sub = None if threshold_subset is None else threshold_subset[tr]
                lo, hi = inner_thresholds(make, x[tr], y[tr], strata[tr], SEED * 100 + r * 10 + i, sub)
                zone[r, te] = np.where(p < lo, 0, np.where(p >= hi, 2, 1))
    return probs, zone


def auc_ci(y, p, rng) -> tuple[float, float, float]:
    a = roc_auc_score(y, p)
    boots = []
    for _ in range(1000):
        idx = rng.integers(0, len(y), len(y))
        if y[idx].min() == y[idx].max():
            continue
        boots.append(roc_auc_score(y[idx], p[idx]))
    return a, float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))


def fmt_auc(t):
    if t is None:
        return "n/a (0.50 by construction)"
    return f"{t[0]:.2f} ({t[1]:.2f}-{t[2]:.2f})"


def zone_stats(zone: np.ndarray, y: np.ndarray, mask: np.ndarray) -> dict:
    z, yy = zone[:, mask].ravel(), np.tile(y[mask], zone.shape[0])
    sens_rule_out = float(np.mean(z[yy == 1] >= 1))      # anemic not called "unlikely"
    spec_rule_out = float(np.mean(z[yy == 0] == 0))
    sens_rule_in = float(np.mean(z[yy == 1] == 2))
    spec_rule_in = float(np.mean(z[yy == 0] <= 1))
    out = {"sens_flag": sens_rule_out, "spec_flag": spec_rule_out, "sens_likely": sens_rule_in, "spec_likely": spec_rule_in}
    for k, name in enumerate(["unlikely", "borderline", "likely"]):
        sel = z == k
        out[f"share_{name}"] = float(sel.mean())
        out[f"anemic_rate_{name}"] = float(yy[sel].mean()) if sel.any() else float("nan")
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--save-model", action="store_true")
    args = ap.parse_args()

    df = pd.read_csv(DATA)
    y = df["anemic"].to_numpy()
    strata = (df["cohort"] + "_" + df["anemic"].astype(str)).to_numpy()
    india = (df["cohort"] == "India").to_numpy()
    italy = ~india
    rng = np.random.default_rng(SEED)
    if args.save_model:
        save_model(df, y, strata, india)
        return 0

    configs = [
        ("Cohort only (confound baseline)", None, None, False, "cohort"),
        ("Sex + age only", None, None, False, "meta"),
        ("a* mean only, expert mask", "exp", ["a_mean"], False, "lr"),
        ("LR, 12 colour features + sex, expert mask", "exp", FEATURE_NAMES, True, "lr"),
        ("RF, 12 colour features + sex, expert mask", "exp", FEATURE_NAMES, True, "rf"),
        ("a* mean only, auto ROI", "auto", ["a_mean"], False, "lr"),
        ("LR, 12 colour features + sex, auto ROI (deployed)", "auto", FEATURE_NAMES, True, "lr"),
        ("RF, 12 colour features + sex, auto ROI", "auto", FEATURE_NAMES, True, "rf"),
    ]
    results, deployed = [], None
    for name, roi, cols, sex, kind in configs:
        if kind == "cohort":
            x = india.astype(float).reshape(-1, 1)
        elif kind == "meta":
            x = np.column_stack([(df["sex"] == "F").astype(float), df["age"].astype(float)])
        else:
            x = design(df, roi, cols, sex)
        make = rf if kind == "rf" else lr
        probs, zone = cv_classify(make, x, y, strata, with_thresholds=(kind in ("lr", "rf")))
        p = probs.mean(axis=0)
        row = {
            "name": name,
            "all": auc_ci(y, p, rng),
            # A cohort-only model is constant within a cohort: within-cohort AUC is 0.5 by construction.
            "india": None if kind == "cohort" else auc_ci(y[india], p[india], rng),
            "italy": None if kind == "cohort" else auc_ci(y[italy], p[italy], rng),
        }
        if kind in ("lr", "rf"):
            row["zones_india"] = zone_stats(zone, y, india)
            row["zones_all"] = zone_stats(zone, y, np.ones(len(y), bool))
        results.append(row)
        if "deployed" in name:
            _, zone_in = cv_classify(make, x, y, strata, threshold_subset=india)
            row["zones_india_cal"] = zone_stats(zone_in, y, india)
            deployed = (x, row)
        print(f"{name:52s} all {fmt_auc(row['all'])}  India {fmt_auc(row['india'])}  Italy {fmt_auc(row['italy'])}")

    # Cross-cohort transfer with the deployed configuration.
    x_dep = deployed[0]
    transfer = {}
    for src, dst, sm, dm in [("Italy", "India", italy, india), ("India", "Italy", india, italy)]:
        m = lr().fit(x_dep[sm], y[sm])
        transfer[f"{src} -> {dst}"] = auc_ci(y[dm], m.predict_proba(x_dep[dm])[:, 1], rng)
        print(f"transfer {src}->{dst}: {fmt_auc(transfer[f'{src} -> {dst}'])}")

    # Hb regression (auto ROI) -- reported, not shown to users.
    xr = design(df, "auto", FEATURE_NAMES, True)
    hb = df["hb"].to_numpy()
    pred = np.zeros((REPEATS, len(y)))
    for r in range(REPEATS):
        for tr, te in StratifiedKFold(FOLDS, shuffle=True, random_state=SEED + r).split(xr, strata):
            pred[r, te] = make_pipeline(StandardScaler(), Ridge(alpha=1.0)).fit(xr[tr], hb[tr]).predict(xr[te])
    ph = pred.mean(axis=0)
    reg = {}
    for nm, msk in [("All", np.ones(len(y), bool)), ("India", india), ("Italy", italy)]:
        reg[nm] = (
            mean_absolute_error(hb[msk], ph[msk]),
            float(np.corrcoef(hb[msk], ph[msk])[0, 1]),
            mean_absolute_error(hb[msk], np.full(msk.sum(), hb[msk].mean())),
        )
        print(f"Hb regression {nm}: MAE {reg[nm][0]:.2f}  r {reg[nm][1]:.2f}  (predict-mean MAE {reg[nm][2]:.2f})")

    write_report(df, results, transfer, reg)

    return 0


def save_model(df, y, strata, india) -> None:
    """Fit the deployed model on all subjects and store it as plain JSON."""
    x = design(df, "auto", FEATURE_NAMES, True)
    m = lr().fit(x, y)
    oof_p, _ = cv_classify(lr, x, y, strata, with_thresholds=False)
    p = oof_p.mean(axis=0)
    lo, hi = thresholds_from(p[india], y[india])
    sc, clf = m.named_steps["standardscaler"], m.named_steps["logisticregression"]
    model = {
        "version": 1,
        "trained_on": "Eyes-defy-anemia (Dimauro et al., doi:10.21227/t5s2-4j73, CC BY 4.0), 214 subjects",
        "trained_date": date.today().isoformat(),
        "roi": "auto",
        "features": FEATURE_NAMES + ["sex_female"],
        "mean": sc.mean_.tolist(),
        "scale": sc.scale_.tolist(),
        "coef": clf.coef_[0].tolist(),
        "intercept": float(clf.intercept_[0]),
        "threshold_low": lo,
        "threshold_high": hi,
        "threshold_rule": (
            f"Fitted to Indian subjects' repeated-CV out-of-fold probabilities: low = {RULE_OUT_SENS:.0%} "
            f"sensitivity, high = {RULE_IN_SPEC:.0%} specificity"
        ),
        "label": "WHO non-pregnant adults: Hb < 12.0 g/dL women, < 13.0 g/dL men",
    }
    MODEL_OUT.write_text(json.dumps(model, indent=2))
    print(f"saved {MODEL_OUT} (thresholds {lo:.3f} / {hi:.3f})")


def write_report(df, results, transfer, reg) -> None:
    n_i, n_t = int((df.cohort == "India").sum()), int((df.cohort == "Italy").sum())
    a_i = int(df[df.cohort == "India"].anemic.sum())
    a_t = int(df[df.cohort == "Italy"].anemic.sum())
    L = [
        "# Eyelid-photo anemia screening: results",
        "",
        f"Generated by `python -m evaluation.run_anemia_eval` on {date.today().isoformat()}.",
        "",
        "## Data",
        "",
        "Eyes-defy-anemia (Dimauro et al., IEEE DataPort, doi:10.21227/t5s2-4j73, CC BY 4.0): smartphone photos of the",
        "everted lower eyelid with hand-segmented conjunctiva and laboratory haemoglobin.",
        "",
        "| Cohort | Subjects used | Anemic (WHO) | Prevalence |",
        "|---|---|---|---|",
        f"| India (Chennai) | {n_i} | {a_i} | {a_i / n_i:.0%} |",
        f"| Italy (Bari) | {n_t} | {a_t} | {a_t / n_t:.0%} |",
        "",
        "Excluded (4 of 218): India 2 (mask is a rectangular crop that does not line up with its photo), India 7 and",
        "Italy 95 (no palpebral mask), Italy 93 (no Hb). Italian Hb values with comma decimals were parsed. Label:",
        "WHO thresholds for non-pregnant adults (Hb < 12.0 g/dL women, < 13.0 g/dL men).",
        "",
        "**ROI settings.** *Expert*: the dataset's hand-drawn palpebral mask. *Auto*: what the app does. A box around the",
        "inner eyelid (simulated as the mask's bounding box + 15% margin) is segmented automatically by Otsu",
        "thresholding of CIE a*. Colour is always read from the original JPG, not the PNG.",
        "",
        "## Classification (repeated stratified 5-fold CV x 20, AUC with 95% bootstrap CI)",
        "",
        "Pooled AUC is inflated by the cohort difference: a model that only knows the country already scores high.",
        "**The within-cohort columns are the honest numbers.**",
        "",
        "| Model | All | India only | Italy only |",
        "|---|---|---|---|",
    ]
    for r in results:
        L.append(f"| {r['name']} | {fmt_auc(r['all'])} | {fmt_auc(r['india'])} | {fmt_auc(r['italy'])} |")
    dep = next(r for r in results if "deployed" in r["name"])
    L += [
        "",
        "## Three-zone screening output (deployed model, thresholds chosen inside training folds)",
        "",
        f"Low threshold targets {RULE_OUT_SENS:.0%} sensitivity, high threshold {RULE_IN_SPEC:.0%} specificity, both picked",
        "by inner CV on the training fold only.",
        "",
        "India-calibrated thresholds are fitted only to the Indian subjects of each training fold (the model itself",
        "still trains on both cohorts), because the app's users are Indian and pooled thresholds flag almost everyone.",
        "",
        "| Subset | Share unlikely / borderline / likely | Anemic rate in each zone | Sensitivity (flagged = borderline or likely) | Specificity (unlikely) |",
        "|---|---|---|---|---|",
    ]
    for nm, z in [
        ("All (pooled thresholds)", dep["zones_all"]),
        ("India (pooled thresholds)", dep["zones_india"]),
        ("India (India-calibrated thresholds, deployed)", dep["zones_india_cal"]),
    ]:
        L.append(
            f"| {nm} | {z['share_unlikely']:.0%} / {z['share_borderline']:.0%} / {z['share_likely']:.0%} | "
            f"{z['anemic_rate_unlikely']:.0%} / {z['anemic_rate_borderline']:.0%} / {z['anemic_rate_likely']:.0%} | "
            f"{z['sens_flag']:.0%} | {z['spec_flag']:.0%} |"
        )
    L += [
        "",
        "## Cross-cohort transfer (deployed configuration, train on one country, test on the other)",
        "",
        "| Train -> Test | AUC |",
        "|---|---|",
    ]
    for k, v in transfer.items():
        L.append(f"| {k} | {fmt_auc(v)} |")
    L += [
        "",
        "## Haemoglobin regression (Ridge, auto ROI; for the report only, not shown to users)",
        "",
        "| Subset | MAE (g/dL) | Pearson r | MAE of predicting the mean |",
        "|---|---|---|---|",
    ]
    for k, (mae, r, base) in reg.items():
        L.append(f"| {k} | {mae:.2f} | {r:.2f} | {base:.2f} |")
    L += [
        "",
        "## Limitations",
        "",
        "- 214 subjects, one photo each. The CIs above are wide; treat differences under about 0.05 AUC as noise.",
        "- Photos were taken with a macro lens and a 3D-printed holder under controlled light. Phone photos in daylight",
        "  or room light will shift colour; the app asks for good light and no flash, but this is untested on real",
        "  user photos.",
        "- The India cohort is small (93) and mostly anemic, so its specificity estimate rests on few non-anemic subjects.",
        "- No pregnant-specific threshold (WHO uses Hb < 11.0 in pregnancy); the dataset has no pregnancy field.",
        "- Tracker fusion (heavy periods, fatigue) is a transparent decision rule, not a learned model: no public dataset",
        "  has both eyelid photos and menstrual history.",
        "- Lighting correction was tried and rejected (exploratory, a*-only, auto ROI): sclera-referenced white",
    "  balance dropped India AUC from 0.71 to 0.60 and gray-world to 0.64, so colour is used as captured.",
    "- The deployed configuration was fixed before results were seen; a* alone performs about as well, which",
    "  supports that the model is reading redness rather than artefacts.",
    "- This is a screening prompt to get a blood test, never a diagnosis.",
        "",
    ]
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(L))
    print(f"wrote {REPORT}")


if __name__ == "__main__":
    raise SystemExit(main())
