"""A generated shoot with known answers: for tests, the evaluation, and trying the app.
Every image is drawn by code; nothing here is a real photograph."""

import json
import random
from datetime import datetime, timedelta
from pathlib import Path

from PIL import ExifTags, Image, ImageDraw, ImageEnhance, ImageFilter

SIZE = (1600, 1067)
GEAR = [
    ("Keepers Demo X1", "Demo 24-70mm F2.8", 35.0, 8.0),
    ("Keepers Demo X1", "Demo 85mm F1.8", 85.0, 2.0),
    ("Keepers Demo X1", "Demo 16mm F4", 16.0, 11.0),
]
SCENES = ["fjord at dusk", "snowy peak", "forest lake", "red cabin", "coastal cliffs", "night sky"]
PALETTES = {
    "fjord at dusk": ((40, 50, 110), (240, 150, 120), (20, 30, 60)),
    "snowy peak": ((120, 170, 230), (230, 240, 250), (90, 100, 120)),
    "forest lake": ((150, 200, 230), (60, 110, 70), (30, 70, 90)),
    "red cabin": ((170, 200, 230), (70, 120, 60), (160, 30, 30)),
    "coastal cliffs": ((100, 160, 210), (120, 110, 100), (30, 80, 130)),
    "night sky": ((10, 15, 40), (30, 40, 70), (5, 5, 15)),
}


def scene(name: str, seed: int, shift: int = 0) -> Image.Image:
    rnd = random.Random(seed)
    sky, land, accent = PALETTES[name]
    img = Image.new("RGB", SIZE)
    d = ImageDraw.Draw(img)
    w, h = SIZE
    for y in range(h):
        t = y / h
        d.line([(0, y), (w, y)], fill=tuple(int(sky[i] * (1 - t) + land[i] * t) for i in range(3)))
    for layer in range(3):
        base = h * (0.45 + 0.12 * layer)
        pts: list[tuple[float, float]] = [(0, h)]
        for x in range(-50, w + 100, 50):
            pts.append((x + shift, base - rnd.random() * h * 0.25 / (layer + 1)))
        pts.append((w, h))
        shade = tuple(max(0, c - 25 * layer) for c in land)
        d.polygon(pts, fill=shade)
    if name == "night sky":
        for _ in range(400):
            x, y = rnd.randrange(w), rnd.randrange(int(h * 0.5))
            d.point((x + shift, y), fill=(255, 255, 230))
    else:
        cx, cy = rnd.randrange(200, w - 200) + shift, rnd.randrange(80, 300)
        d.ellipse((cx - 50, cy - 50, cx + 50, cy + 50), fill=(255, 240, 200))
    if name == "red cabin":
        x0 = 650 + shift
        d.rectangle((x0, 600, x0 + 260, 780), fill=accent)
        d.polygon([(x0 - 20, 600), (x0 + 130, 500), (x0 + 280, 600)], fill=(40, 40, 40))
        d.rectangle((x0 + 100, 680, x0 + 150, 780), fill=(250, 240, 220))
    for _ in range(60):  # texture, so focus can be measured
        x, y = rnd.randrange(w) + shift, rnd.randrange(int(h * 0.55), h)
        d.line([(x, y), (x + rnd.randrange(-6, 6), y - rnd.randrange(8, 30))], fill=accent, width=2)
    return img


def exif(taken: datetime, gear: tuple, rnd: random.Random, gps: bool) -> Image.Exif:
    camera, lens, focal, aperture = gear
    e = Image.Exif()
    e[ExifTags.Base.Make] = "Keepers"
    e[ExifTags.Base.Model] = camera
    sub = e.get_ifd(ExifTags.IFD.Exif)
    sub[ExifTags.Base.DateTimeOriginal] = taken.strftime("%Y:%m:%d %H:%M:%S")
    sub[ExifTags.Base.LensModel] = lens
    sub[ExifTags.Base.FocalLength] = focal
    sub[ExifTags.Base.FNumber] = aperture
    sub[ExifTags.Base.ExposureTime] = 1 / rnd.choice([60, 125, 250, 500, 1000])
    sub[ExifTags.Base.ISOSpeedRatings] = rnd.choice([100, 200, 400, 800, 3200])
    if gps:
        g = e.get_ifd(ExifTags.IFD.GPSInfo)
        g[1], g[2], g[3], g[4] = "N", (68.0, 13.0, 0.0), "E", (13.0, 36.0, 0.0)
    return e


def make_shoot(folder: Path, seed: int = 7, scenes: int = 12) -> list[dict]:
    """About 60 frames: single shots, bursts, blurred, overexposed, under-exposed, duplicates.
    Writes labels.json with the answer a careful photographer would give."""
    rnd = random.Random(seed)
    folder.mkdir(parents=True, exist_ok=True)
    start = datetime(2026, 9, 14, 18, 30)
    labels: list[dict] = []
    t = start
    n = 0

    def save(img: Image.Image, label: str, why: str, scene_name: str, gear: tuple, burst: int):
        nonlocal n, t
        n += 1
        name = f"KPR_{n:04d}.jpg"
        img.save(folder / name, quality=92, exif=exif(t, gear, rnd, gps=n % 3 == 0))
        labels.append({"name": name, "label": label, "why": why, "scene": scene_name,
                       "burst": burst, "lens": gear[1], "taken_at": t.isoformat()})  # fmt: skip

    for i in range(scenes):
        name = SCENES[i % len(SCENES)]
        gear = GEAR[i % len(GEAR)]
        seed_i = seed * 100 + i
        kind = i % 6
        base = scene(name, seed_i)
        if kind in (0, 3):  # a burst: one sharp, the rest soft or shaken
            size = rnd.randint(4, 7)
            best = rnd.randrange(size)
            for k in range(size):
                frame = scene(name, seed_i, shift=k * 2)
                if k != best:
                    frame = frame.filter(ImageFilter.GaussianBlur(1.6 + rnd.random() * 1.5))
                save(frame, "keep" if k == best else "reject",
                     "sharpest of burst" if k == best else "softer than the best frame", name,
                     gear, i)  # fmt: skip
                t += timedelta(seconds=0.4)
        elif kind == 1:
            save(base, "keep", "sharp, well exposed", name, gear, -1)
        elif kind == 2:
            save(base.filter(ImageFilter.GaussianBlur(4)), "reject", "out of focus", name, gear, -1)
        elif kind == 4:
            bright = ImageEnhance.Brightness(base).enhance(2.6)
            save(bright, "reject", "blown highlights", name, gear, -1)
        else:
            save(base, "keep", "sharp, well exposed", name, gear, -1)
            t += timedelta(minutes=3)
            save(base.copy(), "reject", "duplicate of the previous shot", name, gear, -1)
        t += timedelta(minutes=rnd.randint(2, 9))
    (folder / "labels.json").write_text(json.dumps(labels, indent=1))
    return labels
