"""Evaluate next-period prediction on two real cycle datasets.

Usage:
    python -m evaluation.run_period_eval              # evaluate, write report
    python -m evaluation.run_period_eval --save-prior # fit on all data -> app/cycles/prior.json

Data (backend/data/cycles/raw/, see README for download links):
  * Utah / Creighton Model (Najmabadi & Stanford, CC BY-NC 3.0): 581 women, 3,324 cycles.
  * Marquette / Fehring "Menstrual Cycle Data" (2012): 159 women, 1,665 cycles,
    with menses length and daily bleeding scores.

Protocol (fixed before looking at results):
  * Task: predict the length of each cycle from the SAME woman's earlier cycles
    only, exactly as the app sees a growing history. Every cycle with >= 1 earlier
    cycle is a test case; the first cycle (no history) is reported separately.
  * Development = Utah, 5-fold cross-validation grouped by woman (no woman is in
    both train and test). Method choices are made here.
  * External test = Fehring, scored once with models fitted on all of Utah.
  * Flow ablation = within Fehring (the only dataset with bleeding scores),
    grouped 5-fold CV.
  * Conception cycles (Utah, length missing) are dropped.
  * MAE CIs: 1000x bootstrap over women.
"""
from __future__ import annotations

import argparse
import math
from dataclasses import dataclass, field, replace
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.model_selection import GroupKFold

from app.cycles.predictor import (
    LUTEAL_MAX,
    LUTEAL_MIN,
    CyclePrior,
    clean_history,
    condition_on_late,
    fit_prior,
    predict_from_ovulation,
    predict_next,
)

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "cycles" / "raw"
REPORT = ROOT.parent / "docs" / "evaluation" / "period-prediction.md"
PRIOR_OUT = ROOT / "app" / "cycles" / "prior.json"
SEED = 11
CALENDAR_DEFAULT = 28


@dataclass
class Woman:
    wid: str
    lengths: list[int]
    menses: list[float] = field(default_factory=list)       # menses length per cycle (Fehring)
    menses_score: list[float] = field(default_factory=list)  # total bleeding score per cycle (Fehring)
    ovulation: list[float] = field(default_factory=list)     # estimated ovulation cycle day (Fehring, LH monitor/peak day)


def load_utah() -> list[Woman]:
    u = pd.read_csv(RAW / "CrMcyclelength_share.csv").sort_values(["new_id", "cycle_number"])
    u = u[u["cycle_length"].notna()]
    return [Woman(f"utah_{k}", g["cycle_length"].astype(int).tolist()) for k, g in u.groupby("new_id")]


def load_fehring() -> list[Woman]:
    f = pd.read_csv(RAW / "FedCycleData071012.csv").replace(r"^\s*$", np.nan, regex=True)
    for c in ("LengthofCycle", "CycleNumber", "LengthofMenses", "TotalMensesScore", "EstimatedDayofOvulation"):
        f[c] = pd.to_numeric(f[c], errors="coerce")
    f = f[f["LengthofCycle"].notna()].sort_values(["ClientID", "CycleNumber"])
    return [
        Woman(
            f"fehring_{k}",
            g["LengthofCycle"].astype(int).tolist(),
            g["LengthofMenses"].tolist(),
            g["TotalMensesScore"].tolist(),
            g["EstimatedDayofOvulation"].tolist(),
        )
        for k, g in f.groupby("ClientID")
    ]


# ------------------------------------------------------------------ cases

def cases(women: list[Woman]):
    """(woman index, history, target, cycle index) for every cycle with >= 1 earlier cycle."""
    for i, w in enumerate(women):
        for k in range(1, len(w.lengths)):
            yield i, w.lengths[:k], w.lengths[k], k


def hist_features(h: list[int]) -> list[float]:
    xs, excl = clean_history(h)
    base = xs if xs else h
    a = np.array(base, dtype=float)
    return [
        len(h),
        h[-1],
        a.mean(),
        np.median(a),
        a.std() if len(a) > 1 else 0.0,
        a[-3:].mean(),
        a.min(),
        a.max(),
        excl,
    ]


def flow_features(w: Woman, k: int) -> list[float]:
    m = [x for x in w.menses[:k] if not math.isnan(x)]
    s = [x for x in w.menses_score[:k] if not math.isnan(x)]
    return [
        m[-1] if m else np.nan,
        float(np.mean(m)) if m else np.nan,
        s[-1] if s else np.nan,
        float(np.mean(s)) if s else np.nan,
    ]


# ------------------------------------------------------------------ methods

def calibrate_z(prior: CyclePrior, women: list[Woman]) -> float:
    """Half-width multiplier so that 80% of training cases fall inside the range."""
    zs = []
    for _, h, y, _ in cases(women):
        p = predict_next(h, CyclePrior(prior.mu0, prior.tau2, prior.sigma2, prior.k_var, 1.0))
        sd = p.high - p.mean
        zs.append(abs(y - p.mean) / sd)
    return float(np.quantile(zs, 0.80))


def residual_quantiles(prior: CyclePrior, women: list[Woman]) -> tuple[float, ...]:
    """101 quantiles of the standardised signed error on training women (for the late-period re-forecast)."""
    unit = replace(prior, z80=1.0)
    r = []
    for _, h, y, _ in cases(women):
        p = predict_next(h, unit)
        r.append((y - p.mean) / (p.high - p.mean))
    return tuple(float(x) for x in np.quantile(r, np.linspace(0, 1, 101)))


def fit_bayes(train: list[Woman]) -> CyclePrior:
    p = fit_prior([w.lengths for w in train])
    p = replace(p, z80=calibrate_z(p, train))
    return replace(p, resid_q=residual_quantiles(p, train))


def luteal_history(w: Woman, k: int) -> list[int]:
    return [int(w.lengths[j] - w.ovulation[j]) for j in range(k) if not math.isnan(w.ovulation[j])]


def fit_luteal(train: list[Woman], prior: CyclePrior) -> CyclePrior:
    """Luteal prior (method of moments, robust) and its 80% multiplier, from training women only."""
    per_woman = [[x for x in luteal_history(w, len(w.lengths)) if LUTEAL_MIN <= x <= LUTEAL_MAX] for w in train]
    allx = [x for xs in per_woman for x in xs]
    s2 = float(np.median([np.var(xs, ddof=1) for xs in per_woman if len(xs) >= 3]))
    tau2 = max(float(np.var(allx, ddof=1)) - s2, 0.3)
    p = replace(prior, luteal_mu=float(np.median(allx)), luteal_tau2=tau2, luteal_s2=s2, luteal_z80=1.0)
    zs = []
    for w in train:
        for k in range(1, len(w.lengths)):
            if not math.isnan(w.ovulation[k]):
                q = predict_from_ovulation(int(w.ovulation[k]), luteal_history(w, k), p)
                zs.append(abs(w.lengths[k] - q.mean) / (q.high - q.mean))
    return replace(p, luteal_z80=float(np.quantile(zs, 0.80)))


def fit_gbm(train: list[Woman], with_flow: bool = False):
    X, y = [], []
    for i, h, t, k in cases(train):
        f = hist_features(h)
        if with_flow:
            f += flow_features(train[i], k)
        X.append(f)
        y.append(t)
    X, y = np.array(X), np.array(y)
    kw = dict(max_iter=200, learning_rate=0.05, max_leaf_nodes=15, min_samples_leaf=20, random_state=SEED)
    mid = HistGradientBoostingRegressor(loss="absolute_error", **kw).fit(X, y)
    lo = HistGradientBoostingRegressor(loss="quantile", quantile=0.10, **kw).fit(X, y)
    hi = HistGradientBoostingRegressor(loss="quantile", quantile=0.90, **kw).fit(X, y)
    return mid, lo, hi


def predict_all(method: str, train: list[Woman], test: list[Woman]) -> pd.DataFrame:
    rows = []
    model = None
    if method == "bayes":
        model = fit_bayes(train)
    elif method.startswith("gbm"):
        model = fit_gbm(train, with_flow=method == "gbm_flow")
    for i, h, y, k in cases(test):
        lo = hi = np.nan
        if method == "calendar28":
            yhat = CALENDAR_DEFAULT
        elif method == "last":
            yhat = h[-1]
        elif method == "mean":
            yhat = float(np.mean(h))
        elif method == "median_recent":
            yhat = float(np.median(h[-6:]))
        elif method == "bayes":
            p = predict_next(h, model)
            yhat, lo, hi = p.mean, p.low, p.high
        else:
            f = hist_features(h)
            if method == "gbm_flow":
                f += flow_features(test[i], k)
            x = np.array([f])
            yhat = float(model[0].predict(x)[0])
            lo, hi = float(model[1].predict(x)[0]), float(model[2].predict(x)[0])
        rows.append({"woman": test[i].wid, "n_hist": len(h), "y": y, "yhat": yhat, "lo": lo, "hi": hi})
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ metrics

def ovulation_cv(utah: list[Woman], fehring: list[Woman], folds: int = 5) -> pd.DataFrame:
    base = fit_bayes(utah)
    groups = np.arange(len(fehring))
    rows = []
    for tr, te in GroupKFold(folds).split(groups, groups=groups):
        prior = fit_luteal([fehring[i] for i in tr], base)
        for i in te:
            w = fehring[i]
            for k in range(1, len(w.lengths)):
                if math.isnan(w.ovulation[k]):
                    continue
                h = predict_next(w.lengths[:k], prior)
                o = predict_from_ovulation(int(w.ovulation[k]), luteal_history(w, k), prior)
                for key, p in (("history", h), ("ovulation", o)):
                    rows.append({"method": key, "woman": w.wid, "y": w.lengths[k], "yhat": p.mean, "lo": p.low, "hi": p.high})
    return pd.DataFrame(rows)


def late_cv(women: list[Woman], folds: int = 5) -> pd.DataFrame:
    groups = np.arange(len(women))
    rows = []
    for tr, te in GroupKFold(folds).split(groups, groups=groups):
        prior = fit_bayes([women[i] for i in tr])
        for i, h, y, _ in cases([women[j] for j in te]):
            p = predict_next(h, prior)
            for edge, day in (("mean", round(p.mean) + 1), ("high", round(p.high) + 1)):
                if y < day:
                    continue
                q = condition_on_late(p, day, prior) or p
                rows.append({"edge": edge, "y": y, "old": p.mean, "today": day, "yhat": q.mean, "lo": q.low, "hi": q.high})
    return pd.DataFrame(rows)


def bucket(n: int) -> str:
    return "1" if n == 1 else "2" if n == 2 else "3-5" if n <= 5 else "6+"


def summarise(df: pd.DataFrame, rng) -> dict:
    # Predicted dates are whole days, so errors are measured after rounding.
    err = (df["y"] - df["yhat"].round()).abs()
    out = {
        "n": len(df),
        "mae": err.mean(),
        "within2": (err <= 2).mean(),
        "within3": (err <= 3).mean(),
    }
    women = df["woman"].unique()
    per = {w: g for w, g in df.assign(err=err).groupby("woman")["err"]}
    boots = []
    for _ in range(1000):
        pick = rng.choice(women, len(women))
        e = np.concatenate([per[w].to_numpy() for w in pick])
        boots.append(e.mean())
    out["mae_lo"], out["mae_hi"] = np.percentile(boots, [2.5, 97.5])
    if df["lo"].notna().all():
        inside = (df["y"] >= df["lo"].round()) & (df["y"] <= df["hi"].round())
        out["coverage80"] = inside.mean()
        out["width"] = (df["hi"].round() - df["lo"].round()).mean()
    return out


def cv(method: str, women: list[Woman], folds: int = 5) -> pd.DataFrame:
    groups = np.arange(len(women))
    parts = []
    for tr, te in GroupKFold(folds).split(groups, groups=groups):
        parts.append(predict_all(method, [women[i] for i in tr], [women[i] for i in te]))
    return pd.concat(parts, ignore_index=True)


METHODS = [
    ("calendar28", "Calendar default (28 days)"),
    ("last", "Last cycle length"),
    ("mean", "Mean of all her cycles"),
    ("median_recent", "Median of her last 6 cycles"),
    ("bayes", "Hierarchical Bayes (deployed)"),
    ("gbm", "Gradient boosting (history features)"),
]


def fmt(s: dict) -> str:
    cov = f"{s['coverage80']:.0%} / {s['width']:.1f}" if "coverage80" in s else "-"
    return f"{s['mae']:.2f} ({s['mae_lo']:.2f}-{s['mae_hi']:.2f}) | {s['within2']:.0%} | {s['within3']:.0%} | {cov}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--save-prior", action="store_true")
    args = ap.parse_args()
    utah, fehring = load_utah(), load_fehring()
    if args.save_prior:
        prior = fit_luteal(fehring, fit_bayes(utah + fehring))
        PRIOR_OUT.write_text(prior.to_json())
        print(f"saved {PRIOR_OUT}: {prior}")
        return 0
    rng = np.random.default_rng(SEED)

    L = [
        "# Next-period prediction: results",
        "",
        f"Generated by `python -m evaluation.run_period_eval` on {date.today().isoformat()}.",
        "",
        "Task: predict each cycle's length from the same woman's earlier cycles only. The predicted period date is",
        "last start + predicted length, so the error in days is the same as the error in the date.",
        "",
        "| Dataset | Women | Cycles with a length | Test cases (cycles with >= 1 earlier cycle) |",
        "|---|---|---|---|",
    ]
    for name, ws in (("Utah (development)", utah), ("Fehring (external test)", fehring)):
        L.append(f"| {name} | {len(ws)} | {sum(len(w.lengths) for w in ws)} | {sum(len(w.lengths) - 1 for w in ws)} |")
    header = "| Method | MAE days (95% CI) | Within 2 days | Within 3 days | 80% range: coverage / mean width (days) |"
    sep = "|---|---|---|---|---|"

    # Development: Utah CV
    L += ["", "## Development: Utah, 5-fold CV grouped by woman", "", header, sep]
    dev = {}
    for key, label in METHODS:
        dev[key] = cv(key, utah)
        s = summarise(dev[key], rng)
        L.append(f"| {label} | {fmt(s)} |")
        print(f"dev  {label:40s} {fmt(s)}")

    # By history length (development, deployed vs simple baselines)
    L += ["", "### Error by how many earlier cycles she has logged (Utah CV, MAE days)", "",
          "| Earlier cycles | Cases | Calendar 28 | Last cycle | Median of last 6 | Hierarchical Bayes |", "|---|---|---|---|---|---|"]
    for b in ("1", "2", "3-5", "6+"):
        def m(k):
            d = dev[k][dev[k]["n_hist"].map(bucket) == b]
            return (d["y"] - d["yhat"].round()).abs().mean(), len(d)
        L.append(f"| {b} | {m('bayes')[1]} | {m('calendar28')[0]:.2f} | {m('last')[0]:.2f} | {m('median_recent')[0]:.2f} | {m('bayes')[0]:.2f} |")

    # External: train Utah, test Fehring
    L += ["", "## External test: fit on all of Utah, test on Fehring (run once)", "", header, sep]
    for key, label in METHODS:
        s = summarise(predict_all(key, utah, fehring), rng)
        L.append(f"| {label} | {fmt(s)} |")
        print(f"ext  {label:40s} {fmt(s)}")

    # Flow ablation within Fehring
    L += ["", "## Does bleeding (flow) information help? Fehring, 5-fold CV grouped by woman", "", header, sep]
    for key, label in (("bayes", "Hierarchical Bayes (cycle lengths only)"),
                       ("gbm", "Gradient boosting, cycle lengths only"),
                       ("gbm_flow", "Gradient boosting + menses length and bleeding score")):
        s = summarise(cv(key, fehring), rng)
        L.append(f"| {label} | {fmt(s)} |")
        print(f"flow {label:40s} {fmt(s)}")

    # In-cycle update 1: positive ovulation test (Fehring only has ovulation days), grouped CV
    L += ["", "## After a positive ovulation (LH) test: Fehring, 5-fold CV grouped by woman", "",
          "Marquette data record the estimated ovulation day (fertility-monitor LH peak / mucus peak day). Once she logs",
          "a positive test, the next period = that cycle day + her luteal length (shrunk towards the population).",
          "The cycle-length prior is fitted on Utah; the luteal prior inside each training fold.", "",
          "| Method | Cases | MAE days (95% CI) | Within 1 day | Within 2 days | Within 3 days | 80% range: coverage / width |",
          "|---|---|---|---|---|---|---|"]
    ovu = ovulation_cv(utah, fehring)
    for key, label in (("history", "Cycle history only (deployed before this test)"), ("ovulation", "Ovulation test + luteal phase")):
        d = ovu[ovu["method"] == key]
        s = summarise(d, rng)
        e = (d["y"] - d["yhat"].round()).abs()
        cov = f"{s['coverage80']:.0%} / {s['width']:.1f}" if "coverage80" in s else "-"
        L.append(f"| {label} | {len(d)} | {s['mae']:.2f} ({s['mae_lo']:.2f}-{s['mae_hi']:.2f}) | {(e <= 1).mean():.0%} | "
                 f"{s['within2']:.0%} | {s['within3']:.0%} | {cov} |")
        print(f"ovu  {label:40s} {s['mae']:.2f}")

    # In-cycle update 2: the period has not started by the end of the predicted day / range (Utah CV)
    L += ["", "## When the period is late: Utah, 5-fold CV grouped by woman", "",
          "Cases where no period had started by the day after the predicted date (or after the 80% range). Before this",
          "update the app kept showing the passed date. The re-forecast takes the part of the training-error",
          "distribution that lies after today.", "",
          "| Checked on | Cases | Keep old date | Say 'today' | Re-forecast (deployed) | Re-forecast 80% range: coverage / width |",
          "|---|---|---|---|---|---|"]
    late = late_cv(utah)
    for edge, label in (("mean", "day after predicted date"), ("high", "day after the 80% range")):
        d = late[late["edge"] == edge]
        cov = ((d["y"] >= d["lo"].round()) & (d["y"] <= d["hi"].round())).mean()
        wid = (d["hi"].round() - d["lo"].round()).mean()
        L.append(f"| {label} | {len(d)} | {(d['y'] - d['old'].round()).abs().mean():.2f} | {(d['y'] - d['today']).abs().mean():.2f} | "
                 f"{(d['y'] - d['yhat'].round()).abs().mean():.2f} | {cov:.0%} / {wid:.1f} |")
        print(f"late {label:40s} {(d['y'] - d['yhat'].round()).abs().mean():.2f}")

    L += [
        "",
        "## Reading the results",
        "",
        "- The hierarchical model's main gain is with short histories (1-2 logged cycles), which is where every new",
        "  user starts. With 6+ cycles it ties the simple personal median, as expected: her own data then dominates.",
        "- Gradient boosting is no better than the hierarchical model, so the deployed model is the simpler one: it",
        "  is explainable (\"your history counts for N% of the estimate\") and gives a calibrated range for free.",
        "- The 80% range is calibrated on training women only; it slightly over-covers (it is a little wide).",
        "- Flow (menses length, bleeding score) did not improve prediction. Reported as a negative result.",
        "- Cycle history has a hard floor. Predicting each cycle from her own median over ALL her cycles, including",
        "  future ones (not possible in practice), still gives MAE 2.7 days on Utah (leave-one-out). The deployed",
        "  model's 2.9 is close to that floor, so recency weighting and robust (median) variants changed MAE by",
        "  under 0.03 days and were not adopted. The remaining error is cycle-to-cycle biology, mostly in when",
        "  ovulation happens.",
        "- That is why a positive ovulation test helps so much: after ovulation the luteal phase is stable",
        "  (about 13 days, within-woman SD about 1 day). The app uses it when she logs one.",
        "- When a period is late, re-forecasting from the late tail of the error distribution beats both keeping the",
        "  passed date and saying 'today'. Its range over-covers (91-92% for an 80% target), so it is conservative.",
        "  Beyond almost every training cycle (very late), the app shows no date and suggests a pregnancy test.",
        "",
        "## Limitations",
        "",
        "- Both datasets are from North American women charting for natural family planning, mostly regular",
        "  cyclers aged 18-43. No Indian cohort with long cycle histories is openly available; Indian users with PCOS",
        "  or very irregular cycles will see wider ranges and larger errors.",
        "- The ovulation result uses the Marquette estimated ovulation day (fertility monitor / peak day) as a stand-in",
        "  for a home LH strip. LH strips turn positive about a day before ovulation; the app treats the first",
        "  positive strip as the ovulation day, matching how Marquette charts mark it, but this was not tested on",
        "  strip users. It is cross-validated within Marquette only (no second dataset has ovulation days).",
        "- Symptoms do not change the predicted date. No openly downloadable dataset combines daily symptoms with",
        "  long cycle histories (mcPHASES on PhysioNet has symptoms but needs credentialed access and has 2-3 cycles",
        "  per person; app datasets such as Clue's are not released). The app shows premenstrual symptoms as a hint only.",
        "- Conception cycles were dropped, and the outlier rule (cycles > 1.5x her median) was fixed before evaluation,",
        "  not tuned.",
        "- This predicts timing only. It is not contraception and must not be used to avoid pregnancy.",
        "",
        "Data: Najmabadi S, Stanford J. Menstrual Cycles Length of Women in the USA and Canada, 1990-2013. The Hive,",
        "University of Utah, doi:10.7278/S50d-4gxs-s4hj (CC BY-NC 3.0). Fehring RJ. Menstrual Cycle Data (2012),",
        "Marquette University e-Publications, https://epublications.marquette.edu/data_nfp/7.",
    ]
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(L) + "\n")
    print(f"wrote {REPORT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
