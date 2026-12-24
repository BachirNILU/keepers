"""Measurements a photographer would make by eye, done by code: focus, exposure, similarity."""

from dataclasses import dataclass, field

import cv2
import imagehash
import numpy as np
from PIL import Image

ANALYSIS_EDGE = 1024
TILES = 4


@dataclass
class Quality:
    sharpness: float
    highlights: float
    shadows: float
    brightness: float
    phash: str


@dataclass
class Verdict:
    suggestion: str
    reasons: list[str] = field(default_factory=list)


def measure(img: Image.Image) -> Quality:
    small = img.convert("RGB")
    small.thumbnail((ANALYSIS_EDGE, ANALYSIS_EDGE))
    gray = cv2.cvtColor(np.asarray(small), cv2.COLOR_RGB2GRAY)
    return Quality(
        sharpness=round(focus(gray), 1),
        highlights=round(float((gray >= 250).mean()), 4),
        shadows=round(float((gray <= 5).mean()), 4),
        brightness=round(float(gray.mean()), 1),
        phash=str(imagehash.phash(small)),
    )


def focus(gray: np.ndarray) -> float:
    """Variance of the Laplacian in the sharpest tile: the subject can be sharp on a soft
    background, so the best region speaks for the photo."""
    lap = cv2.Laplacian(gray, cv2.CV_64F)
    h, w = lap.shape
    return max(
        float(lap[i * h // TILES : (i + 1) * h // TILES, j * w // TILES : (j + 1) * w // TILES].var())
        for i in range(TILES)
        for j in range(TILES)
    )


def distance(a: str, b: str) -> int:
    return imagehash.hex_to_hash(a) - imagehash.hex_to_hash(b)


def judge(q: Quality, blur: float, highlight_clip: float, shadow_clip: float) -> Verdict:
    reasons = []
    if q.sharpness < blur:
        reasons.append(f"out of focus (sharpness {q.sharpness:.0f}, needs {blur:.0f})")
    if q.highlights > highlight_clip:
        reasons.append(f"{q.highlights:.0%} of highlights clipped")
    if q.shadows > shadow_clip:
        reasons.append(f"{q.shadows:.0%} of shadows crushed")
    return Verdict("reject" if reasons else "keep", reasons)


def group_bursts(photos: list[dict], seconds: float, max_distance: int) -> list[list[dict]]:
    """Consecutive frames taken within `seconds` of each other that still look alike."""
    bursts: list[list[dict]] = []
    for p in sorted(photos, key=lambda p: (p["taken_at"] or "", p["name"])):
        prev = bursts[-1][-1] if bursts else None
        if (
            prev
            and p["ts"] is not None
            and prev["ts"] is not None
            and p["ts"] - prev["ts"] <= seconds
            and distance(p["phash"], prev["phash"]) <= max_distance
        ):
            bursts[-1].append(p)
        else:
            bursts.append([p])
    return bursts


def pick_keeper(burst: list[dict]) -> tuple[dict, str]:
    """The best frame of a burst: sharpest among those with intact exposure."""
    clean = [p for p in burst if p["verdict"].suggestion == "keep"] or burst
    best = max(clean, key=lambda p: p["sharpness"] - 2000 * p["highlights"])
    if len(burst) == 1:
        return best, ""
    others = [p for p in burst if p is not best]
    runner = max((p["sharpness"] for p in others), default=0)
    lead = f", {best['sharpness'] / runner:.1f}x the next" if runner else ""
    intact = " with highlights intact" if best["highlights"] <= 0.01 else ""
    return best, f"sharpest of {len(burst)}{lead}{intact}"
