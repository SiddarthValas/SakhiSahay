"""Colour features of the palpebral conjunctiva.

Pure numpy so the API needs no OpenCV at runtime. Conjunctival pallor is the
clinical sign: less haemoglobin -> less red, so the features below all measure
redness in different colour spaces (CIE L*a*b*, erythema index, normalised RGB,
HSV hue), in the spirit of Dimauro et al. 2023 (a*, erythema index, high-hue
ratio, entropy).
"""
from __future__ import annotations

import numpy as np

FEATURE_NAMES: list[str] = [
    "a_mean",
    "a_median",
    "a_p25",
    "a_p75",
    "L_mean",
    "b_mean",
    "ei_mean",
    "r_norm_mean",
    "g_norm_mean",
    "red_hue_frac",
    "sat_mean",
    "a_entropy",
]

# Pixels excluded before measuring colour.
SPECULAR_V = 0.90   # bright and unsaturated -> flash glare, not tissue
SPECULAR_S = 0.25
DARK_V = 0.12       # shadow / eyelashes
MIN_PIXELS = 300    # fewer usable pixels than this -> photo rejected


def _srgb_to_linear(c: np.ndarray) -> np.ndarray:
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def rgb_to_lab(rgb: np.ndarray) -> np.ndarray:
    """sRGB in [0,1], shape (N,3) -> CIE L*a*b* (D65), shape (N,3)."""
    lin = _srgb_to_linear(rgb)
    m = np.array(
        [[0.4124564, 0.3575761, 0.1804375],
         [0.2126729, 0.7151522, 0.0721750],
         [0.0193339, 0.1191920, 0.9503041]]
    )
    xyz = lin @ m.T
    xyz = xyz / np.array([0.95047, 1.0, 1.08883])
    eps = 216 / 24389
    kappa = 24389 / 27
    f = np.where(xyz > eps, np.cbrt(xyz), (kappa * xyz + 16) / 116)
    L = 116 * f[:, 1] - 16
    a = 500 * (f[:, 0] - f[:, 1])
    b = 200 * (f[:, 1] - f[:, 2])
    return np.stack([L, a, b], axis=1)


def rgb_to_hsv(rgb: np.ndarray) -> np.ndarray:
    """sRGB in [0,1], shape (N,3) -> H in degrees [0,360), S and V in [0,1]."""
    r, g, b = rgb[:, 0], rgb[:, 1], rgb[:, 2]
    mx = rgb.max(axis=1)
    mn = rgb.min(axis=1)
    d = mx - mn
    safe = np.where(d == 0, 1, d)
    h = np.where(
        mx == r, ((g - b) / safe) % 6, np.where(mx == g, (b - r) / safe + 2, (r - g) / safe + 4)
    ) * 60.0
    h = np.where(d == 0, 0.0, h)
    s = np.where(mx == 0, 0.0, d / np.where(mx == 0, 1, mx))
    return np.stack([h % 360, s, mx], axis=1)


def usable_pixels(rgb_u8: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """Masked pixels as float RGB (N,3), with glare and shadow removed."""
    px = rgb_u8[mask].astype(np.float64) / 255.0
    if px.size == 0:
        return px.reshape(0, 3)
    hsv = rgb_to_hsv(px)
    keep = ~((hsv[:, 2] > SPECULAR_V) & (hsv[:, 1] < SPECULAR_S)) & (hsv[:, 2] > DARK_V)
    return px[keep]


def _entropy(values: np.ndarray, lo: float, hi: float, bins: int = 32) -> float:
    hist, _ = np.histogram(np.clip(values, lo, hi), bins=bins, range=(lo, hi))
    p = hist / max(hist.sum(), 1)
    p = p[p > 0]
    return float(-(p * np.log2(p)).sum())


class TooFewPixels(ValueError):
    pass


def extract_features(rgb_u8: np.ndarray, mask: np.ndarray) -> dict[str, float]:
    """rgb_u8: (H,W,3) uint8 RGB image; mask: (H,W) bool conjunctiva region."""
    px = usable_pixels(rgb_u8, mask)
    if len(px) < MIN_PIXELS:
        raise TooFewPixels(f"only {len(px)} usable conjunctiva pixels")
    lab = rgb_to_lab(px)
    hsv = rgb_to_hsv(px)
    a = lab[:, 1]
    eps = 1.0 / 255.0
    total = px.sum(axis=1) + 1e-9
    hue = hsv[:, 0]
    return {
        "a_mean": float(a.mean()),
        "a_median": float(np.median(a)),
        "a_p25": float(np.percentile(a, 25)),
        "a_p75": float(np.percentile(a, 75)),
        "L_mean": float(lab[:, 0].mean()),
        "b_mean": float(lab[:, 2].mean()),
        "ei_mean": float(np.mean(np.log10(px[:, 0] + eps) - np.log10(px[:, 1] + eps))),
        "r_norm_mean": float(np.mean(px[:, 0] / total)),
        "g_norm_mean": float(np.mean(px[:, 1] / total)),
        "red_hue_frac": float(np.mean((hue <= 15) | (hue >= 345))),
        "sat_mean": float(hsv[:, 1].mean()),
        "a_entropy": _entropy(a, -10.0, 60.0),
        "n_pixels": float(len(px)),
    }


def otsu_threshold(values: np.ndarray, bins: int = 128) -> float:
    hist, edges = np.histogram(values, bins=bins)
    centers = (edges[:-1] + edges[1:]) / 2
    w0 = np.cumsum(hist)
    w1 = w0[-1] - w0
    m0 = np.cumsum(hist * centers) / np.maximum(w0, 1)
    mt = (hist * centers).sum()
    m1 = (mt - np.cumsum(hist * centers)) / np.maximum(w1, 1)
    between = w0 * w1 * (m0 - m1) ** 2
    return float(centers[int(np.argmax(between))])


def auto_mask(rgb_u8: np.ndarray) -> np.ndarray:
    """Segment the conjunctiva inside a user-drawn box.

    The box contains conjunctiva plus some sclera, skin and lashes. Conjunctiva
    is the reddest tissue, so pixels above the Otsu threshold of a* are kept.
    This works even for pale (anaemic) conjunctiva because sclera and lashes are
    still less red than it.
    """
    h, w, _ = rgb_u8.shape
    px = rgb_u8.reshape(-1, 3).astype(np.float64) / 255.0
    lab = rgb_to_lab(px)
    hsv = rgb_to_hsv(px)
    valid = ~((hsv[:, 2] > SPECULAR_V) & (hsv[:, 1] < SPECULAR_S)) & (hsv[:, 2] > DARK_V)
    if valid.sum() < MIN_PIXELS:
        return np.zeros((h, w), dtype=bool)
    t = otsu_threshold(lab[valid, 1])
    return (valid & (lab[:, 1] > t)).reshape(h, w)
