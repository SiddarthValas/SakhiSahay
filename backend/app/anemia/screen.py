"""Screen one eyelid photo: decode -> crop to the user's box -> segment -> score.

The photo is processed in memory and never written to disk or the database.
"""
from __future__ import annotations

import base64
import binascii
import io
from dataclasses import dataclass, field

import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

from app.anemia.features import TooFewPixels, auto_mask, extract_features, rgb_to_hsv
from app.anemia.model import load_model

MAX_BYTES = 8 * 1024 * 1024
WORK_LONG_SIDE = 1067       # training images were 1067 px on the long side
MIN_BOX_PX = 60             # smaller crops are too few pixels to judge colour
MIN_CONJ_FRACTION = 0.05    # of the box: less means the box missed the eyelid
MAX_CONJ_FRACTION = 0.90    # more means no contrast (e.g. box drawn inside skin)
DARK_MEDIAN_V = 0.25        # median brightness below this -> too dark


class PhotoProblem(ValueError):
    """A problem the user can fix by retaking or re-cropping the photo."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass
class PhotoResult:
    probability: float
    zone: str                       # unlikely | borderline | likely
    quality: dict[str, float] = field(default_factory=dict)
    top_factors: list[tuple[str, float]] = field(default_factory=list)


def decode_image(data: str) -> np.ndarray:
    """Base64 (optionally a data: URL) -> RGB uint8 array, EXIF-rotated, downscaled."""
    if "," in data and data.strip().startswith("data:"):
        data = data.split(",", 1)[1]
    try:
        raw = base64.b64decode(data, validate=False)
    except (binascii.Error, ValueError) as e:
        raise PhotoProblem("bad_image", "The photo could not be read.") from e
    if len(raw) > MAX_BYTES:
        raise PhotoProblem("too_large", "The photo is larger than 8 MB.")
    try:
        img = Image.open(io.BytesIO(raw))
        img = ImageOps.exif_transpose(img).convert("RGB")
    except (UnidentifiedImageError, OSError) as e:
        raise PhotoProblem("bad_image", "The photo could not be read.") from e
    scale = WORK_LONG_SIDE / max(img.size)
    if scale < 1:
        img = img.resize((round(img.width * scale), round(img.height * scale)), Image.Resampling.BOX)
    return np.asarray(img, dtype=np.uint8)


def crop_box(rgb: np.ndarray, box: tuple[float, float, float, float]) -> np.ndarray:
    """box = (x0, y0, x1, y1) as fractions of width and height."""
    h, w, _ = rgb.shape
    x0, y0, x1, y1 = box
    if not (0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1):
        raise PhotoProblem("bad_box", "Draw the box inside the photo.")
    c = rgb[int(y0 * h): int(np.ceil(y1 * h)), int(x0 * w): int(np.ceil(x1 * w))]
    if min(c.shape[:2]) < MIN_BOX_PX:
        raise PhotoProblem("box_too_small", "The box is too small. Take the photo closer or draw a bigger box.")
    return c


def screen_photo(image_b64: str, box: tuple[float, float, float, float], female: bool = True) -> PhotoResult:
    crop = crop_box(decode_image(image_b64), box)
    hsv = rgb_to_hsv(crop.reshape(-1, 3).astype(np.float64) / 255.0)
    median_v = float(np.median(hsv[:, 2]))
    # Glare is not a rejection reason on its own: the white of the eye looks like glare
    # (bright, unsaturated). Glare pixels are dropped inside extract_features instead.
    glare = float(np.mean((hsv[:, 2] > 0.90) & (hsv[:, 1] < 0.25)))
    if median_v < DARK_MEDIAN_V:
        raise PhotoProblem("too_dark", "The photo is too dark. Use daylight or a bright room, without flash.")
    mask = auto_mask(crop)
    frac = float(mask.mean())
    if frac < MIN_CONJ_FRACTION or frac > MAX_CONJ_FRACTION:
        raise PhotoProblem(
            "no_eyelid",
            "The inner eyelid was not found in the box. Pull the lower eyelid down and draw the box around the pink part.",
        )
    try:
        feats = extract_features(crop, mask)
    except TooFewPixels as e:
        raise PhotoProblem("no_eyelid", "Too little of the inner eyelid is visible. Retake the photo closer.") from e
    model = load_model()
    p = model.probability(feats, female)
    return PhotoResult(
        probability=p,
        zone=model.zone(p),
        quality={"median_brightness": median_v, "glare_fraction": glare, "eyelid_fraction": frac},
        top_factors=model.contributions(feats, female)[:3],
    )
