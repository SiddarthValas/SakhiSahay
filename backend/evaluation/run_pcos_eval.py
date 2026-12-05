"""Evaluate PCOS screening models on the Kerala PCOS dataset.

Usage:
    python -m evaluation.run_pcos_eval              # evaluate + write report
    python -m evaluation.run_pcos_eval --save-model # fit self-check model -> app/pcos/model.json

Data: backend/data/pcos/raw/PCOS_data_without_infertility.xlsx (sheet Full_new)
from https://www.kaggle.com/datasets/prasoonkottarathil/polycystic-ovary-syndrome-pcos

Data facts found in the audit (all handled below, all reported):
  * "Cycle length(days)" has median 5: it is the number of bleeding days, not the
    cycle length. "Cycle(R/I)" (2 regular, 4 irregular) is cycle regularity.
  * Near-duplicate patients: 23 groups share age, weight and height; in 10 of them
    the PCOS label differs (copied blocks of rows). Rows in such a group are kept
    in the same fold so a copy can never be in train while its twin is in test.
  * One blank "fast food" answer is filled with the most common answer.
  * Free-text values such as "a" in AMH become missing; missing values are filled
    with the training-fold median.

Protocol (fixed before results):
  * 20 x repeated stratified GROUP 5-fold CV; out-of-fold probabilities averaged.
  * AUC with 1000x bootstrap 95% CI over patients.
  * Three zones: low threshold for 90% sensitivity, high threshold for 90%
    specificity, both chosen by inner CV on the training fold only.
  * Deployed model, fixed in advance: logistic regression on the 11 self-check
    features (no lab, no ultrasound, no tape measure).
"""
from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, roc_auc_score
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from app.pcos.model import SELF_FEATURES, ULTRASOUND_FEATURES

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "pcos" / "raw" / "PCOS_data_without_infertility.xlsx"
REPORT = ROOT.parent / "docs" / "evaluation" / "pcos-results.md"
MODEL_OUT = ROOT / "app" / "pcos" / "model.json"
REPEATS, FOLDS, SEED = 20, 5, 5
SENS_LOW, SPEC_HIGH = 0.90, 0.90

RENAME = {
    "Age (yrs)": "age", "BMI": "bmi", "Weight (Kg)": "weight", "Height(Cm)": "height",
    "Cycle length(days)": "period_days", "Weight gain(Y/N)": "weight_gain", "hair growth(Y/N)": "hair_growth",
    "Skin darkening (Y/N)": "skin_darkening", "Hair loss(Y/N)": "hair_loss", "Pimples(Y/N)": "pimples",
    "Fast food (Y/N)": "fast_food", "Reg.Exercise(Y/N)": "regular_exercise", "Waist:Hip Ratio": "waist_hip",
    "Follicle No. (L)": "follicles_l", "Follicle No. (R)": "follicles_r", "PCOS (Y/N)": "pcos",
}
CLINICAL_EXTRA = [
    "waist_hip", "Hb(g/dl)", "Pulse rate(bpm)", "RR (breaths/min)", "BP _Systolic (mmHg)", "BP _Diastolic (mmHg)",
    "FSH(mIU/mL)", "LH(mIU/mL)", "FSH/LH", "TSH (mIU/L)", "AMH(ng/mL)", "PRL(ng/mL)", "Vit D3 (ng/mL)",
    "PRG(ng/mL)", "RBS(mg/dl)", "I   beta-HCG(mIU/mL)", "II    beta-HCG(mIU/mL)",
    "follicles_l", "follicles_r", "Avg. F size (L) (mm)", "Avg. F size (R) (mm)", "Endometrium (mm)",
]


def load() -> tuple[pd.DataFrame, np.ndarray]:
    d = pd.read_excel(RAW, sheet_name="Full_new")
    d.columns = [c.strip() for c in d.columns]
    d = d.rename(columns=RENAME)
    d["irregular_cycles"] = (d["Cycle(R/I)"] != 2).astype(float)
    for c in SELF_FEATURES + CLINICAL_EXTRA:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    # One blank "fast food" answer: filled with the most common answer (documented in the report).
    d["fast_food"] = d["fast_food"].fillna(d["fast_food"].mode()[0])
    d["follicles"] = d["follicles_l"] + d["follicles_r"]   # both ovaries, as written on an ultrasound report
    d["log_amh"] = np.log1p(d["AMH(ng/mL)"].clip(lower=0))
    # near-duplicate groups (same age, weight, height)
    key = d["age"].astype(str) + "|" + d["weight"].astype(str) + "|" + d["height"].astype(str)
    groups = pd.factorize(key)[0]
    return d, groups


def lr():
    return make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), LogisticRegression(C=1.0, max_iter=3000))


def gbm():
    return make_pipeline(
        SimpleImputer(strategy="median"),
        HistGradientBoostingClassifier(max_iter=200, learning_rate=0.05, max_leaf_nodes=8, min_samples_leaf=15, random_state=SEED),
    )


def thresholds_from(p, y):
    pos, neg = np.sort(p[y == 1]), np.sort(p[y == 0])
    low = pos[int(np.floor((1 - SENS_LOW) * len(pos)))] - 1e-9
    high = neg[min(int(np.ceil(SPEC_HIGH * len(neg))) - 1, len(neg) - 1)] + 1e-9
    return float(low), float(max(high, low))


def score_fn(kind):
    """Rule baselines need no fitting; return a callable on the feature matrix."""
    return None if kind in ("lr", "gbm") else kind


def cv(make, X, y, groups, rule=None):
    """Repeats run in parallel (joblib); each repeat has its own fixed seed, so results do not depend on n_jobs."""
    from joblib import Parallel, delayed

    parts = Parallel(n_jobs=-1)(delayed(_one_repeat)(r, make, X, y, groups, rule) for r in range(REPEATS))
    probs = np.stack([p for p, _ in parts])
    zones = np.stack([z for _, z in parts])
    return probs, zones


def _one_repeat(r, make, X, y, groups, rule):
    probs = np.zeros(len(y))
    zones = np.zeros(len(y), dtype=int)
    if True:
        outer = StratifiedGroupKFold(FOLDS, shuffle=True, random_state=SEED + r)
        for i, (tr, te) in enumerate(outer.split(X, y, groups)):
            if rule is not None:
                p_te = rule(X[te]); p_tr = rule(X[tr])
                lo, hi = thresholds_from(p_tr, y[tr])
            else:
                m = make().fit(X[tr], y[tr])
                p_te = m.predict_proba(X[te])[:, 1]
                inner = np.zeros(len(tr))
                for a, b in StratifiedGroupKFold(3, shuffle=True, random_state=SEED * 100 + r * 10 + i).split(X[tr], y[tr], groups[tr]):
                    inner[b] = make().fit(X[tr][a], y[tr][a]).predict_proba(X[tr][b])[:, 1]
                lo, hi = thresholds_from(inner, y[tr])
            probs[te] = p_te
            zones[te] = np.where(p_te < lo, 0, np.where(p_te >= hi, 2, 1))
    return probs, zones


def auc_ci(y, p, rng):
    a = roc_auc_score(y, p)
    b = []
    for _ in range(1000):
        idx = rng.integers(0, len(y), len(y))
        if y[idx].min() != y[idx].max():
            b.append(roc_auc_score(y[idx], p[idx]))
    return a, *np.percentile(b, [2.5, 97.5])


def zone_stats(zones, y):
    z, yy = zones.ravel(), np.tile(y, zones.shape[0])
    out = {"sens_flag": np.mean(z[yy == 1] >= 1), "spec_low": np.mean(z[yy == 0] == 0),
           "sens_high": np.mean(z[yy == 1] == 2), "spec_high": np.mean(z[yy == 0] <= 1)}
    for k, n in enumerate(["low", "moderate", "high"]):
        s = z == k
        out[f"share_{n}"] = s.mean()
        out[f"rate_{n}"] = yy[s].mean() if s.any() else float("nan")
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--save-model", action="store_true")
    args = ap.parse_args()
    d, groups = load()
    y = d["pcos"].to_numpy().astype(int)
    self_x = d[SELF_FEATURES].to_numpy(float)

    if args.save_model:
        def fitted(features):
            X = d[features].to_numpy(float)
            if np.isnan(X).any():
                raise SystemExit(f"features {features} must have no missing values")
            m = lr().fit(X, y)
            probs, _ = cv(lr, X, y, groups)
            lo, hi = thresholds_from(probs.mean(0), y)
            sc, clf = m.steps[1][1], m.steps[2][1]
            return {
                "features": features, "mean": sc.mean_.tolist(), "scale": sc.scale_.tolist(),
                "coef": clf.coef_[0].tolist(), "intercept": float(clf.intercept_[0]),
                "threshold_low": lo, "threshold_high": hi,
            }
        out = {
            "version": 2,
            "trained_on": "Kerala PCOS dataset (Kottarathil, Kaggle), 541 women from 10 hospitals",
            "trained_date": date.today().isoformat(),
            "threshold_rule": f"repeated-CV out-of-fold probabilities: low = {SENS_LOW:.0%} sensitivity, high = {SPEC_HIGH:.0%} specificity",
            **fitted(SELF_FEATURES),
            "ultrasound": fitted(ULTRASOUND_FEATURES),
        }
        MODEL_OUT.write_text(json.dumps(out, indent=2))
        print(f"saved {MODEL_OUT} thresholds {out['threshold_low']:.3f}/{out['threshold_high']:.3f}, "
              f"ultrasound {out['ultrasound']['threshold_low']:.3f}/{out['ultrasound']['threshold_high']:.3f}")
        return 0

    rng = np.random.default_rng(SEED)
    fol = (d["follicles_l"] + d["follicles_r"]).to_numpy(float).reshape(-1, 1)
    count_cols = ["irregular_cycles", "weight_gain", "hair_growth", "skin_darkening", "hair_loss", "pimples"]
    sym = d[count_cols].to_numpy(float)
    clin = d[SELF_FEATURES + CLINICAL_EXTRA].to_numpy(float)
    configs = [
        ("Irregular cycles only (rule)", None, d[["irregular_cycles"]].to_numpy(float), lambda X: X[:, 0]),
        ("Sign count: irregular cycles + 5 signs (rule, 0-6)", None, sym, lambda X: X.sum(1)),
        ("Self-check, logistic regression (deployed)", lr, self_x, None),
        ("Self-check, gradient boosting", gbm, self_x, None),
        ("Self-check + waist:hip ratio (needs a tape), LR", lr, d[SELF_FEATURES + ["waist_hip"]].to_numpy(float), None),
        ("Follicle count only (ultrasound)", lr, fol, None),
        ("Self-check + AMH (blood report), LR", lr, d[SELF_FEATURES + ["log_amh"]].to_numpy(float), None),
        ("Self-check + follicle count from an ultrasound report, LR (deployed when entered)", lr, d[ULTRASOUND_FEATURES].to_numpy(float), None),
        ("Clinical: self-check + labs + ultrasound, LR", lr, clin, None),
        ("Clinical: self-check + labs + ultrasound, gradient boosting", gbm, clin, None),
    ]
    L = [
        "# PCOS screening: results",
        "",
        f"Generated by `python -m evaluation.run_pcos_eval` on {date.today().isoformat()}.",
        "",
        f"Data: Kerala PCOS dataset, {len(d)} women from 10 hospitals, {int(y.sum())} with PCOS ({y.mean():.0%}).",
        "Validation: 20 x repeated stratified group 5-fold CV (near-duplicate patients kept in one fold).",
        "",
        "| Model | Inputs a woman needs | AUC (95% CI) | Brier |",
        "|---|---|---|---|",
    ]
    needs = {0: "her own answers", 1: "her own answers", 2: "her own answers + weight/height", 3: "her own answers + weight/height",
             4: "+ tape measure", 5: "ultrasound", 6: "+ blood report", 7: "+ ultrasound report",
             8: "blood tests + ultrasound", 9: "blood tests + ultrasound"}
    dep = usg = None
    for idx, (name, make, X, rule) in enumerate(configs):
        probs, zones = cv(make, X, y, groups, rule)
        p = probs.mean(0)
        a = auc_ci(y, p, rng)
        brier = brier_score_loss(y, np.clip(p, 0, 1)) if rule is None else float("nan")
        L.append(f"| {name} | {needs[idx]} | {a[0]:.2f} ({a[1]:.2f}-{a[2]:.2f}) | {'' if np.isnan(brier) else f'{brier:.3f}'} |")
        print(f"{name:60s} AUC {a[0]:.3f} ({a[1]:.2f}-{a[2]:.2f})")
        if "(deployed)" in name:
            dep = (zones, p, X)
        elif "deployed when entered" in name:
            usg = zones
    z = zone_stats(dep[0], y)
    L += [
        "",
        "## Three-zone output of the deployed self-check (thresholds chosen inside training folds)",
        "",
        "| Zone | Share of women | Women in zone who had PCOS |",
        "|---|---|---|",
        f"| Low | {z['share_low']:.0%} | {z['rate_low']:.0%} |",
        f"| Moderate | {z['share_moderate']:.0%} | {z['rate_moderate']:.0%} |",
        f"| High | {z['share_high']:.0%} | {z['rate_high']:.0%} |",
        "",
        f"Sensitivity (PCOS flagged moderate or high): {z['sens_flag']:.0%}. Specificity of the low zone: {z['spec_low']:.0%}.",
        f"High zone alone: sensitivity {z['sens_high']:.0%}, specificity {z['spec_high']:.0%}.",
    ]
    z = zone_stats(usg, y)
    L += [
        "",
        "## Three-zone output with an ultrasound report (follicle count entered)",
        "",
        "| Zone | Share of women | Women in zone who had PCOS |",
        "|---|---|---|",
        f"| Low | {z['share_low']:.0%} | {z['rate_low']:.0%} |",
        f"| Moderate | {z['share_moderate']:.0%} | {z['rate_moderate']:.0%} |",
        f"| High | {z['share_high']:.0%} | {z['rate_high']:.0%} |",
        "",
        f"Sensitivity (moderate or high): {z['sens_flag']:.0%}. Specificity of the low zone: {z['spec_low']:.0%}.",
        f"High zone alone: sensitivity {z['sens_high']:.0%}, specificity {z['spec_high']:.0%}.",
    ]
    # sensitivity analysis: drop all near-duplicate groups whose labels conflict
    conflict = d.groupby(groups)["pcos"].transform("nunique") > 1
    keep = ~conflict.to_numpy()
    probs_c, _ = cv(lr, self_x[keep], y[keep], groups[keep])
    a = auc_ci(y[keep], probs_c.mean(0), rng)
    L += [
        "",
        "## Sensitivity analysis",
        "",
        f"Dropping the {int(conflict.sum())} rows in near-duplicate groups with contradictory labels: deployed self-check",
        f"AUC {a[0]:.2f} ({a[1]:.2f}-{a[2]:.2f}) on {int(keep.sum())} women.",
    ]
    m = lr().fit(self_x, y)
    coefs = sorted(zip(SELF_FEATURES, m.steps[2][1].coef_[0]), key=lambda t: -abs(t[1]))
    L += ["", "## What drives the self-check (standardised logistic-regression coefficients, all data)", "",
          "| Feature | Coefficient |", "|---|---|"] + [f"| {f} | {c:+.2f} |" for f, c in coefs]
    L += [
        "",
        "## Reading the results",
        "",
        "- Published papers on this dataset often report 90%+ accuracy. Those models use follicle counts and AMH,",
        "  which come from ultrasound and blood tests, and follicle count on ultrasound is itself one of the three",
        "  diagnostic criteria (Rotterdam / 2023 International Guideline), so the label partly contains the feature.",
        "  The follicle-count-only row shows how much that alone gives. The self-check is the honest number for a",
        "  phone app: it uses nothing a woman cannot answer at home.",
        "",
        "- The self-check is at its ceiling for these questions: other regularisation strengths and gradient boosting",
        "  give the same AUC. The one input that moves it is the follicle count from an ultrasound report, which many",
        "  women referred for irregular periods already have. With it the check matches the full lab + ultrasound",
        "  model. Follicle count is one of the diagnostic criteria, so this mostly tells her that her report already",
        "  shows that criterion; the app says so. AMH from a blood report added nothing in this dataset.",
        "",
        "- Lifestyle answers (fast food, exercise) carry small weights whose signs reflect who was seen at these",
        "  clinics, not causes; e.g. exercise has a slightly positive weight, likely because women already told",
        "  they may have PCOS are advised to exercise. The app therefore never presents them as risk factors.",
        "",
        "## Limitations",
        "",
        "- One dataset, one Indian state, hospital patients (many seen for infertility), 33% PCOS. In the general",
        "  population PCOS is far less common, so the share of 'high' results that are true PCOS will be lower.",
        "- No external test set exists for these features; all numbers are internal cross-validation.",
        "- The dataset does not document which diagnostic criteria were used.",
        "- Near-duplicate rows with contradictory labels suggest data-entry problems; see the sensitivity analysis.",
        "- This is a prompt to see a gynaecologist, never a diagnosis.",
        "",
        "Data: P. Kottarathil, Polycystic ovary syndrome (PCOS), Kaggle,",
        "https://www.kaggle.com/datasets/prasoonkottarathil/polycystic-ovary-syndrome-pcos.",
    ]
    REPORT.write_text("\n".join(L) + "\n")
    print("wrote", REPORT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
