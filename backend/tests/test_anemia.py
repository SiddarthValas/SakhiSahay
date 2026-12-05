"""Eyelid-photo anemia screening: colour maths, segmentation, fusion rule, API."""
from __future__ import annotations

import base64
import io
from datetime import date, timedelta
from types import SimpleNamespace

import numpy as np
import pytest
from PIL import Image

from app.anemia.features import FEATURE_NAMES, auto_mask, extract_features, rgb_to_lab
from app.anemia.fusion import advice_lines, fuse, tracker_risk_factors
from app.anemia.model import load_model
from app.anemia.screen import PhotoProblem, screen_photo

TODAY = date(2026, 12, 4)


# ------------------------------------------------------------------ helpers

def eyelid_image(conj_rgb, size=(400, 300), bg=(235, 225, 220)) -> np.ndarray:
    """Synthetic photo: pale sclera/skin background with a conjunctiva band."""
    w, h = size
    img = np.zeros((h, w, 3), dtype=np.uint8)
    img[:] = bg
    yy, xx = np.mgrid[0:h, 0:w]
    band = ((xx - w / 2) / (w * 0.42)) ** 2 + ((yy - h * 0.6) / (h * 0.18)) ** 2 <= 1
    img[band] = conj_rgb
    rng = np.random.default_rng(0)
    noise = rng.integers(-6, 7, img.shape)
    return np.clip(img.astype(int) + noise, 0, 255).astype(np.uint8)


def to_b64(arr: np.ndarray) -> str:
    buf = io.BytesIO()
    Image.fromarray(arr).save(buf, format="JPEG", quality=95)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


RED = (190, 70, 80)     # well-perfused conjunctiva
PALE = (215, 170, 165)  # pale conjunctiva
FULL_BOX = (0.0, 0.0, 1.0, 1.0)


def period(start, end=None, flow=None):
    return SimpleNamespace(start_date=start, end_date=end, flow=flow)


def symptom(day, key):
    return SimpleNamespace(record_date=day, symptom=key)


# ------------------------------------------------------------------ colour maths

def test_lab_matches_reference_values():
    lab = rgb_to_lab(np.array([[1.0, 0.0, 0.0], [1.0, 1.0, 1.0], [0.0, 0.0, 0.0]]))
    assert lab[0] == pytest.approx([53.24, 80.09, 67.20], abs=0.05)   # sRGB red
    assert lab[1] == pytest.approx([100.0, 0.0, 0.0], abs=0.05)       # white
    assert lab[2] == pytest.approx([0.0, 0.0, 0.0], abs=0.05)         # black


def test_auto_mask_finds_the_red_band():
    img = eyelid_image(RED)
    truth = (np.abs(img.astype(int) - np.array(RED)).sum(-1) < 40)
    m = auto_mask(img)
    iou = (m & truth).sum() / (m | truth).sum()
    assert iou > 0.9


def test_redder_eyelid_has_higher_a_star():
    red = extract_features(eyelid_image(RED), auto_mask(eyelid_image(RED)))
    pale = extract_features(eyelid_image(PALE), auto_mask(eyelid_image(PALE)))
    assert red["a_mean"] > pale["a_mean"] + 10
    assert set(FEATURE_NAMES) <= set(red)


def test_glare_pixels_are_ignored():
    img = eyelid_image(RED)
    mask = auto_mask(img)
    glared = img.copy()
    ys, xs = np.nonzero(mask)
    glared[ys[::4], xs[::4]] = (255, 255, 255)   # specular spots inside the eyelid
    a = extract_features(img, mask)["a_mean"]
    b = extract_features(glared, mask)["a_mean"]
    assert abs(a - b) < 1.0


# ------------------------------------------------------------------ model

def test_model_file_is_consistent():
    m = load_model()
    n = len(m.features)
    assert len(m.mean) == len(m.scale) == len(m.coef) == n
    assert m.features[-1] == "sex_female"
    assert 0 < m.threshold_low <= m.threshold_high < 1


def test_pale_photo_scores_higher_than_red_photo():
    p_pale = screen_photo(to_b64(eyelid_image(PALE)), FULL_BOX).probability
    p_red = screen_photo(to_b64(eyelid_image(RED)), FULL_BOX).probability
    assert p_pale > p_red


@pytest.mark.parametrize(
    "image,box,code",
    [
        (eyelid_image(RED, bg=(20, 15, 15)) // 4, FULL_BOX, "too_dark"),
        (eyelid_image(RED), (0.0, 0.0, 0.1, 0.1), "box_too_small"),
        (np.full((300, 400, 3), 230, dtype=np.uint8), FULL_BOX, "no_eyelid"),
    ],
)
def test_bad_photos_are_rejected_with_a_fixable_reason(image, box, code):
    with pytest.raises(PhotoProblem) as e:
        screen_photo(to_b64(image), box)
    assert e.value.code == code


def test_garbage_bytes_rejected():
    with pytest.raises(PhotoProblem) as e:
        screen_photo(base64.b64encode(b"not an image" * 20).decode(), FULL_BOX)
    assert e.value.code == "bad_image"


# ------------------------------------------------------------------ tracker factors + fusion

def test_tracker_factors_detected():
    periods = [
        period(TODAY - timedelta(days=40), TODAY - timedelta(days=31), "heavy"),   # 10 days, heavy
        period(TODAY - timedelta(days=12), TODAY - timedelta(days=8), "medium"),
    ]
    symptoms = [symptom(TODAY - timedelta(days=d), "fatigue") for d in (1, 5, 9)]
    keys = {f.key for f in tracker_risk_factors(periods, symptoms, None, TODAY)}
    assert keys == {"heavy_periods", "long_periods", "frequent_fatigue"}


def test_old_and_sparse_records_are_not_factors():
    periods = [period(TODAY - timedelta(days=200), TODAY - timedelta(days=190), "heavy")]
    symptoms = [symptom(TODAY - timedelta(days=d), "fatigue") for d in (1, 40)]
    assert tracker_risk_factors(periods, symptoms, None, TODAY) == []


@pytest.mark.parametrize(
    "zone,n_factors,expected,raised",
    [
        ("unlikely", 0, "no_clear_signs", False),
        ("unlikely", 1, "consider_test", True),
        ("borderline", 0, "consider_test", False),
        ("borderline", 1, "get_tested", True),
        ("likely", 0, "get_tested", False),
        ("likely", 2, "get_tested", False),
    ],
)
def test_fusion_rule_table(zone, n_factors, expected, raised):
    factors = tracker_risk_factors(
        [period(TODAY - timedelta(days=10), TODAY - timedelta(days=6), "heavy")] if n_factors else [],
        [symptom(TODAY - timedelta(days=d), "fatigue") for d in (1, 2, 3)] if n_factors > 1 else [],
        None,
        TODAY,
    )
    assert len(factors) == n_factors
    f = fuse(zone, factors)
    assert f.outcome == expected and f.raised_by_tracker == raised


def test_pregnancy_always_recommends_testing():
    f = fuse("unlikely", tracker_risk_factors([], [], "pregnant", TODAY))
    assert f.outcome == "get_tested"
    assert any("antenatal" in line for line in advice_lines(f, "en"))


@pytest.mark.parametrize("lang", ["en", "hi", "hinglish"])
def test_every_advice_has_disclaimer_and_urgent_line(lang):
    for outcome_zone in ("unlikely", "borderline", "likely"):
        lines = advice_lines(fuse(outcome_zone, []), lang)
        assert any("108" in line for line in lines)
        assert len(lines) >= 4


# ------------------------------------------------------------------ API

def test_sample_demo_runs_without_saving(client):
    redder = client.get("/api/anemia/demo/redder")
    paler = client.get("/api/anemia/demo/paler")
    assert redder.status_code == paler.status_code == 200
    assert redder.json()["sample"] == "redder"
    assert paler.json()["probability"] > redder.json()["probability"]
    assert paler.json()["photo_factors"]
    assert client.get("/api/anemia/history").json() == []


def test_research_demo_rejects_unknown_sample(client):
    assert client.get("/api/anemia/demo/other").status_code == 422


def test_photo_uploads_are_disabled(client, monkeypatch):
    def should_not_run(*args, **kwargs):
        pytest.fail("the server must not score uploaded images")

    monkeypatch.setattr("app.api.routes_anemia.screen_photo", should_not_run)
    tile = np.full((160, 160, 3), [210, 180, 165], dtype=np.uint8)
    tile[35:125, 35:125] = [190, 90, 105]
    for image in (tile, eyelid_image(PALE)):
        r = client.post("/api/anemia/screen", json={"image": to_b64(image), "box": list(FULL_BOX), "save_result": True})
        assert r.status_code == 410
    assert client.get("/api/anemia/history").json() == []


def test_photo_is_never_stored():
    from app.db import models

    cols = set(models.AnemiaScreen.__table__.columns.keys())
    assert not cols & {"image", "photo", "image_data"}
