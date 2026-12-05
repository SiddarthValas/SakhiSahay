"""Predict the next cycle length with a hierarchical (empirical-Bayes) model.

Idea (in the spirit of Li et al. 2021, "A generative, predictive model for
menstrual cycle lengths that accounts for potential self-tracking artifacts"):
each woman has her own typical cycle length and her own variability. With
little history we lean on the population; as she logs more cycles, her own
data takes over. The same model gives an honest range, not just a date.

    personal mean   ~ Normal(mu0, tau2)                (between-woman spread)
    cycle length    ~ Normal(personal mean, s2)        (within-woman spread)
    s2 is her sample variance shrunk towards the population's typical sigma2.

Tracking artefacts: a "cycle" far longer than her usual (a missed log, or an
anovulatory cycle) would drag a plain average. Lengths more than
OUTLIER_FACTOR x her median are kept for irregularity checks but left out of
the estimate, once there are at least 3 cycles to define "usual".

Pure Python so the API needs no ML libraries.
"""
from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass
from functools import lru_cache
from pathlib import Path
from statistics import mean, median, variance

PRIOR_PATH = Path(__file__).with_name("prior.json")
MIN_LEN, MAX_LEN = 15, 90      # outside this a logged "cycle" is treated as an error
OUTLIER_FACTOR = 1.5           # vs her median, once she has >= 3 cycles
RECENT = 12                    # only the most recent cycles count (cycles drift with age)


@dataclass(frozen=True)
class CyclePrior:
    mu0: float          # population mean of personal mean cycle lengths
    tau2: float         # between-woman variance of personal means
    sigma2: float       # typical within-woman variance
    k_var: float        # strength (in cycles) of the variance prior
    z80: float          # half-width multiplier giving 80% coverage (calibrated)
    # Standardised prediction errors (101 quantiles, 0%..100%) from training women: used to re-forecast
    # when a period is later than predicted (the distribution is right-skewed, so not a Normal).
    resid_q: tuple[float, ...] = ()
    # Luteal phase (positive ovulation test -> next period), fitted on the Marquette data.
    luteal_mu: float = 13.0
    luteal_tau2: float = 3.1    # between-woman variance of personal luteal means
    luteal_s2: float = 1.34     # typical within-woman variance
    luteal_z80: float = 1.45

    def to_json(self) -> str:
        d = asdict(self)
        d["resid_q"] = [round(x, 4) for x in self.resid_q]
        return json.dumps(d, indent=2)


@dataclass(frozen=True)
class Prediction:
    mean: float         # expected cycle length (days)
    low: float          # 80% range, lower end (days)
    high: float         # 80% range, upper end (days)
    n_used: int         # cycles that informed the estimate
    n_excluded: int     # unusually long or impossible cycles left out
    personal_weight: float  # 0 = all population, 1 = all her own data


def clean_history(lengths: list[int]) -> tuple[list[int], int]:
    recent = [x for x in lengths if MIN_LEN <= x <= MAX_LEN][-RECENT:]
    excluded = len(lengths[-RECENT:]) - len(recent)
    if len(recent) >= 3:
        m = median(recent)
        kept = [x for x in recent if x <= OUTLIER_FACTOR * m]
        excluded += len(recent) - len(kept)
        recent = kept
    return recent, excluded


def predict_next(lengths: list[int], prior: CyclePrior) -> Prediction:
    """lengths: her completed cycle lengths, oldest first."""
    xs, excluded = clean_history(lengths)
    n = len(xs)
    if n == 0:
        var = prior.tau2 + prior.sigma2
        half = prior.z80 * math.sqrt(var)
        return Prediction(prior.mu0, prior.mu0 - half, prior.mu0 + half, 0, excluded, 0.0)
    sample_var = variance(xs) if n >= 2 else 0.0
    s2 = (prior.k_var * prior.sigma2 + (n - 1) * sample_var) / (prior.k_var + n - 1)
    precision = 1 / prior.tau2 + n / s2
    post_mean = (prior.mu0 / prior.tau2 + n * mean(xs) / s2) / precision
    pred_var = s2 + 1 / precision
    half = prior.z80 * math.sqrt(pred_var)
    w = (n / s2) / precision
    return Prediction(post_mean, post_mean - half, post_mean + half, n, excluded, w)


LUTEAL_MIN, LUTEAL_MAX = 5, 20  # days from a positive ovulation test to the next period; outside = a logging error
OVULATION_MIN_DAY = 6           # a positive test before cycle day 6 is not used


def predict_from_ovulation(ovulation_day: int, past_luteal: list[int], prior: CyclePrior) -> Prediction:
    """Cycle length once ovulation is known: ovulation day + her luteal length (shrunk towards the population).

    ovulation_day: cycle day of her first positive ovulation (LH) test this cycle, counted as in the
        Marquette data (day 1 = first day of the period).
    past_luteal: luteal length in earlier cycles = cycle length - ovulation cycle day (Marquette definition),
        i.e. days from the positive test to the next period minus one.
    """
    xs = [x for x in past_luteal if LUTEAL_MIN <= x <= LUTEAL_MAX][-RECENT:]
    n = len(xs)
    precision = 1 / prior.luteal_tau2 + n / prior.luteal_s2
    est = (prior.luteal_mu / prior.luteal_tau2 + (sum(xs) / prior.luteal_s2 if n else 0.0)) / precision
    half = prior.luteal_z80 * math.sqrt(prior.luteal_s2 + 1 / precision)
    mean_len = ovulation_day + est
    w = (n / prior.luteal_s2) / precision
    return Prediction(mean_len, mean_len - half, mean_len + half, n, len(past_luteal) - n, w)


def truncate_after(pred: Prediction, cycle_day: int, z80: float) -> Prediction:
    """Normal predictive range, conditioned on no period by cycle_day (median and 10-90% of what is left)."""
    from statistics import NormalDist

    sd = max((pred.high - pred.mean) / z80, 0.5)
    dist = NormalDist(pred.mean, sd)
    lo_p = dist.cdf(cycle_day)
    if lo_p > 0.999:
        lo_p = 0.999

    def at(p: float) -> float:
        return dist.inv_cdf(lo_p + (1 - lo_p) * p)

    return Prediction(max(at(0.5), cycle_day), max(at(0.1), cycle_day), max(at(0.9), cycle_day), pred.n_used, pred.n_excluded, pred.personal_weight)


def _quantile(qs: tuple[float, ...], p: float) -> float:
    pos = p * (len(qs) - 1)
    i = min(int(pos), len(qs) - 2)
    return qs[i] + (qs[i + 1] - qs[i]) * (pos - i)


def condition_on_late(pred: Prediction, cycle_day: int, prior: CyclePrior) -> Prediction | None:
    """Re-forecast when no period has started by cycle_day: the part of the error distribution past today.

    Returns None when there is no stored error distribution or today is beyond almost all training cycles.
    """
    qs = prior.resid_q
    if len(qs) < 3:
        return None
    sd = (pred.high - pred.mean) / prior.z80
    cut = (cycle_day - pred.mean) / sd
    # share of training errors below today's position; condition on the rest
    below = sum(1 for q in qs if q < cut) / len(qs)
    if below >= 0.99:
        return None

    def at(p: float) -> float:
        return pred.mean + sd * _quantile(qs, below + (1 - below) * p)

    return Prediction(max(at(0.5), cycle_day), max(at(0.1), cycle_day), max(at(0.9), cycle_day), pred.n_used, pred.n_excluded, pred.personal_weight)


def fit_prior(histories: list[list[int]], z80: float = 1.2816, k_var: float = 3.0) -> CyclePrior:
    """Method-of-moments fit on many women's histories (each oldest first)."""
    means, within, noise = [], [], []
    for h in histories:
        xs, _ = clean_history(h)
        if len(xs) >= 2:
            means.append(mean(xs))
            v = variance(xs)
            within.append(v)
            noise.append(v / len(xs))
    mu0 = mean(means)
    tau2 = max(variance(means) - mean(noise), 1.0)
    sigma2 = median(within)  # robust: a few very irregular women should not set everyone's range
    return CyclePrior(mu0=mu0, tau2=tau2, sigma2=max(sigma2, 1.0), k_var=k_var, z80=z80)


@lru_cache(maxsize=1)
def load_prior(path: str | None = None) -> CyclePrior:
    data = json.loads(Path(path or PRIOR_PATH).read_text())
    data["resid_q"] = tuple(data.get("resid_q", ()))
    return CyclePrior(**data)
