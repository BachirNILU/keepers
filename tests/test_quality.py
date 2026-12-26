import hashlib
import json
import os
import struct

from PIL import Image, ImageEnhance, ImageFilter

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


def test_unreadable_files_are_retried_and_a_shoot_can_be_removed(tmp_path, env):

    from keepers import ingest

    s, lib = env
    folder = tmp_path / "shoot"
    folder.mkdir()
    (folder / "broken.jpg").write_bytes(b"not a photo")
    ingest.scan(folder, lib, s)
    row = lib.row("SELECT id, suggestion FROM photos WHERE name = 'broken.jpg'")
    assert row["suggestion"] == "error"

    Image.new("RGB", (64, 48), (90, 120, 160)).save(folder / "broken.jpg")
    os.utime(folder / "broken.jpg", (0, lib.row("SELECT mtime FROM photos WHERE id = ?", row["id"])["mtime"]))
    assert ingest.scan(folder, lib, s)["analysed"] == 1  # same date as before, but it failed: read again
    assert lib.row("SELECT suggestion FROM photos WHERE id = ?", row["id"])["suggestion"] != "error"
    assert ingest.scan(folder, lib, s)["analysed"] == 0  # read fine now: skipped

    previews = ingest.cache_paths(s.cache, row["id"])
    assert all(p.exists() for p in previews)
    assert ingest.remove_folder(lib, s.cache, str(folder.resolve())) == 1
    assert not lib.rows("SELECT id FROM photos") and not any(p.exists() for p in previews)
    assert (folder / "broken.jpg").exists()  # the original is never touched


def _box(kind: bytes, body: bytes) -> bytes:
    return struct.pack(">I4s", 8 + len(body), kind) + body


def _tiff(tags: dict) -> bytes:
    exif = Image.Exif()
    for k, v in tags.items():
        exif[k] = v
    return exif.tobytes()[6:]  # drop the "Exif\0\0" prefix: CR3 stores bare TIFF


def test_reads_camera_and_exposure_from_canon_cr3(tmp_path):
    """A CR3 laid out like Canon's: moov > Canon uuid > CMT1 (camera) and CMT2 (exposure)."""
    from PIL.TiffImagePlugin import IFDRational as Fraction

    from keepers import ingest

    cmt1 = _tiff({0x010F: "Canon", 0x0110: "Canon EOS R6"})
    cmt2 = _tiff({0x9003: "2024:07:14 16:02:11", 0x829A: Fraction(1, 2000), 0x829D: Fraction(28, 10),
                  0x8827: 400, 0x920A: Fraction(200, 1), 0xA434: "RF70-200mm F2.8 L IS USM"})  # fmt: skip
    canon = ingest.CANON_UUID + _box(b"CNCV", b"CanonCR3_001/00.10.00/00.00.00") + _box(b"CMT1", cmt1)
    data = _box(b"ftyp", b"crx \x00\x00\x00\x01crx isom") + _box(
        b"moov", _box(b"uuid", canon + _box(b"CMT2", cmt2))
    )
    (tmp_path / "IMG_0001.CR3").write_bytes(data + b"\x00" * 64)
    meta = ingest.metadata(tmp_path / "IMG_0001.CR3")
    assert meta["camera"] == "Canon EOS R6" and meta["lens"] == "RF70-200mm F2.8 L IS USM"
    assert (meta["taken_at"], meta["shutter"], meta["aperture"], meta["iso"], meta["focal_length"]) == (
        "2024-07-14T16:02:11", "1/2000", 2.8, 400, 200.0)  # fmt: skip
    assert meta["has_gps"] == 0
