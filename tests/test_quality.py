import hashlib
import json

from PIL import ImageEnhance, ImageFilter

from keepers import quality
from keepers.demo import scene
from keepers.ingest import scan


def test_focus_exposure_and_similarity_are_measured():
    sharp = scene("red cabin", 1)
    blurred = quality.measure(sharp.filter(ImageFilter.GaussianBlur(4)))
    bright = quality.measure(ImageEnhance.Brightness(sharp).enhance(2.6))
    q = quality.measure(sharp)
    assert q.sharpness > 20 * blurred.sharpness
    assert q.highlights < 0.01 < bright.highlights
    assert quality.distance(q.phash, quality.measure(sharp.copy()).phash) == 0
    assert quality.distance(q.phash, quality.measure(scene("night sky", 2)).phash) > 20


def test_judge_explains_every_rejection():
    q = quality.Quality(sharpness=10, highlights=0.2, shadows=0, brightness=200, phash="0" * 16)
    v = quality.judge(q, blur=60, highlight_clip=0.04, shadow_clip=0.45)
    assert v.suggestion == "reject" and len(v.reasons) == 2 and "out of focus" in v.reasons[0]


def test_a_shoot_is_culled_like_its_labels_and_originals_are_untouched(shoot, env):
    s, lib = env
    before = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in shoot.glob("*.jpg")}
    result = scan(shoot, lib, s)
    labels = json.loads((shoot / "labels.json").read_text())
    rows = {r["name"]: r for r in lib.rows("SELECT * FROM photos")}
    wrong = [x["name"] for x in labels if (rows[x["name"]]["suggestion"] == "keep") != (x["label"] == "keep")]
    assert result["analysed"] == len(labels) and not wrong
    assert all(rows[x["name"]]["reasons"] for x in labels)  # every suggestion has a reason
    bursts = {r["burst"] for r in rows.values() if r["burst_size"] > 1}
    assert len(bursts) == len({x["burst"] for x in labels if x["burst"] >= 0})
    assert before == {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in shoot.glob("*.jpg")}
    assert scan(shoot, lib, s)["analysed"] == 0  # unchanged files are not read again


def test_metadata_is_read(shoot, env):
    s, lib = env
    scan(shoot, lib, s)
    p = lib.row("SELECT * FROM photos WHERE name = 'KPR_0003.jpg'")
    assert p["camera"] == "Keepers Demo X1" and p["lens"].startswith("Demo")
    assert p["taken_at"].startswith("2026-09-14") and p["iso"] and p["shutter"].startswith("1/")
    assert p["has_gps"] == 1
