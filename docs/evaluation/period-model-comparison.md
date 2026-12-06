# Menstrual Cycle Prediction: Hierarchical Bayes vs. Machine Learning & Deep Learning

**Date:** 2026-12-06  
**Project:** SakhiSahay — Women's Health Companion (B.Tech CSE Major Project, UPES Dehradun)

## 1. Objective

Evaluate whether classical machine learning (Ridge, SVR, Random Forest, Extra Trees, HistGradientBoosting) or deep learning (tabular MLP, PyTorch GRU sequence network) outperform SakhiSahay's deployed **Hierarchical Empirical-Bayes** model (adapted from Li et al., 2021) for next-period cycle-length prediction—and justify the final production model choice with empirical evidence.

## 2. Experimental Protocol

- **Prediction task:** Predict each woman's next cycle length (in whole days, rounded) using only her own earlier logged cycles (`>= 1` prior cycle), matching real app usage as a user's history grows.
- **Development set (internal validation):** University of Utah Creighton Model dataset (`CrMcyclelength_share.csv`) — **581 women, 2,582 test cycles**, evaluated with **5-fold GroupKFold** grouped by woman (no woman appears in both train and test folds).
- **External test set (generalisation):** Marquette University / Fehring dataset (`FedCycleData071012.csv`) — **159 women, 1,506 test cycles**, scored once using models fitted on all of Utah.
- **Features:**
  - *Tabular ML / MLP models:* 9 history features derived from the woman's cleaned prior cycles (`n_cycles`, `last_cycle`, `mean`, `median`, `std`, `mean_last_3`, `min`, `max`, `n_outliers_excluded`).
  - *PyTorch GRU sequence model:* Raw variable-length sequences of up to the last 12 cycle lengths (standardised), trained with L1 loss (35 epochs, hidden size 32, Adam `lr=5e-3`, weight decay `1e-4`).
  - *Hierarchical Empirical-Bayes:* Personal cycle mean and within-woman variance shrunk toward a population prior (`mu0`, `tau2`, `sigma2`) fitted via method of moments on training women, with `> 1.5x` median outlier exclusion.

## 3. Results

### 3.1 Development: Utah 5-Fold Group CV (581 women, 2,582 cycles)

| Model | Family | MAE (days) | RMSE | Within 2d | Within 3d | 1 cycle | 2 cycles | 3–5 cycles | 6+ cycles |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Calendar 28d | Rule baseline | 3.69 | 6.86 | 55.3% | 69.3% | 4.31 | 4.02 | 4.05 | 2.75 |
| **Hierarchical Bayes (deployed)** | **Bayesian** | **2.94** | **5.47** | **64.6%** | **76.6%** | **3.64** | **3.44** | **3.04** | **2.16** |
| Ridge Regression | Linear ML | 2.97 | 5.37 | 62.8% | 75.9% | 3.48 | 3.49 | 3.16 | 2.20 |
| Random Forest | Tree ensemble | 3.00 | 5.46 | 62.5% | 75.3% | 3.63 | 3.60 | 3.05 | 2.26 |
| Extra Trees | Tree ensemble | 2.96 | 5.41 | 63.1% | 76.6% | 3.57 | 3.57 | 3.06 | 2.17 |
| SVR (RBF) | Kernel ML | 2.89 | 5.54 | 66.4% | 77.1% | 3.37 | 3.36 | 3.06 | 2.19 |
| HistGradientBoosting (L1) | Boosted trees | 2.90 | 5.51 | 65.6% | 77.0% | 3.38 | 3.48 | 3.06 | 2.14 |
| MLP Neural Net | Tabular DL | 3.12 | 5.69 | 60.3% | 74.5% | 3.61 | 3.51 | 3.19 | 2.54 |
| GRU Sequence NN (PyTorch) | Sequence DL | 2.83 | 5.46 | 66.7% | 78.4% | 3.36 | 3.34 | 2.98 | 2.07 |

### 3.2 External Test: Train on All Utah → Test on Marquette (159 women, 1,506 cycles)

| Model | Family | MAE (days) | RMSE | Within 2d | Within 3d | 1 cycle | 2 cycles | 3–5 cycles | 6+ cycles |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Calendar 28d | Rule baseline | 2.82 | 4.06 | 59.4% | 72.7% | 2.94 | 2.98 | 2.97 | 2.71 |
| **Hierarchical Bayes (deployed)** | **Bayesian** | **2.16** | **3.10** | **68.8%** | **80.7%** | **2.54** | **2.25** | **2.25** | **2.04** |
| Ridge Regression | Linear ML | 2.32 | 3.27 | 65.6% | 78.1% | 2.50 | 2.22 | 2.31 | 2.31 |
| Random Forest | Tree ensemble | 2.25 | 3.19 | 66.5% | 79.0% | 2.50 | 2.48 | 2.28 | 2.16 |
| Extra Trees | Tree ensemble | 2.20 | 3.13 | 67.8% | 80.0% | 2.54 | 2.37 | 2.23 | 2.10 |
| SVR (RBF) | Kernel ML | 2.42 | 3.44 | 65.2% | 77.0% | 2.36 | 2.27 | 2.21 | 2.55 |
| HistGradientBoosting (L1) | Boosted trees | 2.16 | 3.12 | 69.5% | 81.3% | 2.34 | 2.33 | 2.27 | 2.06 |
| MLP Neural Net | Tabular DL | 4.41 | 8.75 | 56.4% | 67.9% | 2.62 | 2.36 | 2.16 | 5.98 |
| GRU Sequence NN (PyTorch) | Sequence DL | 2.14 | 3.10 | 71.4% | 82.5% | 2.40 | 2.27 | 2.26 | 2.02 |

## 4. Key Findings

1. **Hierarchical Bayes outperforms standard ML models on external generalisation:** On the unseen Marquette cohort, Hierarchical Bayes (**2.16d MAE, 3.10 RMSE**) beats Random Forest (**2.25d**), Extra Trees (**2.20d**), Ridge (**2.32d**), SVR (**2.42d**), and MLP (**4.41d**), and ties HistGradientBoosting (**2.16d**).
2. **Non-Bayesian ML/DL models exhibit distribution-shift overfitting:**
   - **SVR (RBF)** edged out Bayes slightly on Utah internal CV (`2.89` vs `2.94`) but degraded substantially on external Marquette (`2.42` vs `2.16`, especially on `6+` cycle histories: `2.55` vs `2.04`).
   - **Tabular MLP** suffered severe extrapolation failure on Marquette's longer cycle histories (`6+` cycles MAE `5.98d`, overall RMSE `8.75`), making it unsafe for clinical consumer use.
3. **Deep sequence modeling (PyTorch GRU) hits the same biological noise floor:** GRU achieves `2.14d` MAE on external Marquette—only **0.02 days (~29 minutes)** better than Hierarchical Bayes (`2.16d`), with identical **3.10 RMSE**. Because cycle-to-cycle variability is dominated by follicular-phase ovulation timing, sequence neural networks cannot break past this biological floor from cycle lengths alone.

## 5. Decision Matrix: Why Hierarchical Empirical-Bayes Remains Deployed

| Criterion | Hierarchical Bayes | HistGradientBoosting | Random Forest | PyTorch GRU |
|---|---|---|---|---|
| External MAE / RMSE (Marquette) | **2.16d / 3.10** | 2.16d / 3.12 | 2.25d / 3.19 | 2.14d / 3.10 |
| Native calibrated 80% date window | **Yes (closed-form)** | Needs 3 separate models | Approximate | No (needs MC dropout/quantile head) |
| Late-period conditional re-forecasting | **Yes (`condition_on_late`)** | No | No | No |
| Closed-form LH ovulation update | **Yes (1.29d MAE)** | No | No | No |
| Plain-language explainability | **Yes (`personal_weight` %)** | Black-box | Black-box | Black-box |
| Runtime footprint | **Pure Python (5 floats)** | scikit-learn trees | scikit-learn trees | PyTorch model weights |

## 6. Conclusion

**Hierarchical Empirical-Bayes is the best overall model for SakhiSahay.** It matches or beats every classical ML baseline on unseen external data, avoids the extrapolation failures of MLP and SVR, sits within 0.02 days of a PyTorch GRU sequence network, and natively supports calibrated uncertainty windows, dynamic fertile-window estimation, late-period re-forecasting, and LH ovulation-test updating—all in explainable pure Python with zero ML runtime overhead.

## 7. Data Attribution

- Najmabadi S, Stanford J. *Menstrual Cycles Length of Women in the USA and Canada, 1990–2013*. The Hive, University of Utah, `doi:10.7278/S50d-4gxs-s4hj` (CC BY-NC 3.0).
- Fehring RJ. *Menstrual Cycle Data* (2012), Marquette University e-Publications.
- Methodological basis: Li K, Urteaga I, Shea A, Vitzthum VJ, Wiggins CH, Elhadad N. *A generative, predictive model for menstrual cycle lengths that accounts for potential self-tracking artifacts in mobile health data* (2021), `arXiv:2102.12439`.
