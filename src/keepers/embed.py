"""CLIP image and text embeddings on the CPU (optional: pip install keepers[search])."""

from functools import lru_cache
from pathlib import Path

import numpy as np

from keepers.library import Library

IMAGE_MODEL = "Qdrant/clip-ViT-B-32-vision"
TEXT_MODEL = "Qdrant/clip-ViT-B-32-text"
# A photo matches when the query fits it better than a neutral caption does. Raw CLIP scores alone
# don't work: on real photos true matches score 0.23-0.29 and misses up to 0.22 (see ADR 0004).
NEUTRAL = "a photo"
MIN_MARGIN = 0.01
MAX_GAP = 0.04  # and stay close to the best match, so a weak query doesn't return everything


def available() -> bool:
    try:
        import fastembed  # noqa: F401
    except ImportError:
        return False
    return True


@lru_cache
def _image_model():
    from fastembed import ImageEmbedding

    return ImageEmbedding(IMAGE_MODEL)


@lru_cache
def _text_model():
    from fastembed import TextEmbedding

    return TextEmbedding(TEXT_MODEL)


def normalise(v: np.ndarray) -> np.ndarray:
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def images(paths: list[Path]) -> np.ndarray:
    return normalise(np.array(list(_image_model().embed([str(p) for p in paths])), dtype=np.float32))


@lru_cache(maxsize=256)
def text(query: str) -> np.ndarray:
    return normalise(np.array(next(iter(_text_model().embed([query]))), dtype=np.float32))


def vectors(lib: Library, ids: list[int]) -> dict[int, np.ndarray]:
    marks = ",".join("?" * len(ids))
    with lib.connect() as c:
        found = c.execute(
            f"SELECT id, embedding FROM photos WHERE id IN ({marks}) AND embedding IS NOT NULL", ids
        ).fetchall()
    return {i: np.frombuffer(b, dtype=np.float32) for i, b in found}


def rank(lib: Library, ids: list[int], query: str) -> list[tuple[int, float]]:
    if not query or not ids or not available():
        return []
    vecs = vectors(lib, ids)
    if not vecs:
        return []
    keys = list(vecs)
    images = np.stack([vecs[k] for k in keys])
    sims, margins = images @ text(query), images @ text(query) - images @ text(NEUTRAL)
    order = np.argsort(-sims)
    best = float(sims[order[0]])
    return [
        (keys[i], float(sims[i])) for i in order if margins[i] >= MIN_MARGIN and sims[i] >= best - MAX_GAP
    ]


def missing(lib: Library, folder: str) -> list[dict]:
    return lib.rows(
        "SELECT id FROM photos WHERE folder = ? AND embedding IS NULL AND phash IS NOT NULL", folder
    )
