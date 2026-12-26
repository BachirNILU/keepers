"""Import a folder: metadata, previews, quality, bursts and duplicates. Originals are only read."""

import io
import os
import struct
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from contextlib import suppress
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from PIL import ExifTags, Image, ImageOps

from keepers import embed, quality
from keepers.config import Settings
from keepers.library import Library

IMAGES = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp"}
UNSUPPORTED = {".heic", ".heif", ".avif"}  # not readable yet; counted so the import dialog can say so
RAWS = {".cr2", ".cr3", ".nef", ".arw", ".raf", ".dng", ".orf", ".rw2", ".pef", ".srw"}
THUMB, PREVIEW = 480, 2048
Progress = Callable[[str, int, int], None]


def find(folder: Path) -> list[Path]:
    return sorted(
        p for p in folder.rglob("*")
        if p.suffix.lower() in IMAGES | RAWS and not any(s.startswith(".") for s in p.parts)
    )  # fmt: skip


def open_image(path: Path) -> Image.Image:
    if path.suffix.lower() in RAWS:
        import rawpy  # optional: pip install keepers[raw]

        with rawpy.imread(str(path)) as raw:
            try:
                thumb = raw.extract_thumb()
                if thumb.format == rawpy.ThumbFormat.JPEG:
                    return ImageOps.exif_transpose(Image.open(io.BytesIO(thumb.data)))
            except rawpy.LibRawNoThumbnailError:
                pass
            return Image.fromarray(raw.postprocess(half_size=True, use_camera_wb=True))
    return ImageOps.exif_transpose(Image.open(path))


CANON_UUID = bytes.fromhex("85c0b687820f11e08111f4ce462b6a48")


def cr3_tags(path: Path) -> dict[bytes, Image.Exif]:
    """Canon CR3 keeps its EXIF as small TIFF blocks (CMT1 camera, CMT2 exposure, CMT4 GPS) in the header."""
    with open(path, "rb") as f:
        data = f.read(1 << 20)  # the metadata sits at the start of the file
    found: dict[bytes, Image.Exif] = {}

    def walk(i: int, end: int) -> None:
        while i + 8 <= end:
            size, kind = struct.unpack(">I4s", data[i : i + 8])
            head = 8
            if size == 1:
                size, head = struct.unpack(">Q", data[i + 8 : i + 16])[0], 16
            if size < head:
                return
            body, stop = i + head, min(i + size, end)
            if kind == b"moov":
                walk(body, stop)
            elif kind == b"uuid" and data[body : body + 16] == CANON_UUID:
                walk(body + 16, stop)
            elif kind in (b"CMT1", b"CMT2", b"CMT4"):
                found[kind] = Image.Exif()
                found[kind].load(data[body:stop])
            i += size

    walk(0, len(data))
    return found


def exif_of(path: Path) -> tuple[dict, dict, bool]:
    """Camera tags, exposure tags and whether there is a GPS position."""
    if path.suffix.lower() == ".cr3":
        t = cr3_tags(path)
        gps = t.get(b"CMT4")
        base, sub = t.get(b"CMT1", {}), t.get(b"CMT2", {})
        return dict(base), dict(sub), bool(gps and gps.get(2))  # 2 = GPSLatitude
    exif = Image.open(path).getexif()
    return dict(exif), dict(exif.get_ifd(ExifTags.IFD.Exif)), bool(exif.get_ifd(ExifTags.IFD.GPSInfo))


def metadata(path: Path) -> dict:
    out: dict = {}
    try:
        base_ids, sub_ids, has_gps = exif_of(path)
    except Exception:
        return out
    base = {ExifTags.TAGS.get(k, k): v for k, v in base_ids.items()}
    sub = {ExifTags.TAGS.get(k, k): v for k, v in sub_ids.items()}
    taken = sub.get("DateTimeOriginal") or base.get("DateTime")
    if isinstance(taken, str):
        with suppress(ValueError):
            out["taken_at"] = datetime.strptime(taken.strip(), "%Y:%m:%d %H:%M:%S").isoformat()
    make, model = str(base.get("Make", "")).strip(), str(base.get("Model", "")).strip()
    out["camera"] = (model if model.startswith(make) else f"{make} {model}").strip() or None
    out["lens"] = str(sub.get("LensModel", "")).strip() or None
    if (f := sub.get("FocalLength")) is not None:
        out["focal_length"] = round(float(f), 1)
    if (a := sub.get("FNumber")) is not None:
        out["aperture"] = round(float(a), 1)
    if (t := sub.get("ExposureTime")) is not None:
        t = float(t)
        out["shutter"] = f"1/{round(1 / t)}" if 0 < t < 1 else f"{t:g}s"
    if (iso := sub.get("ISOSpeedRatings") or sub.get("PhotographicSensitivity")) is not None:
        out["iso"] = int(iso[0] if isinstance(iso, tuple) else iso)
    out["has_gps"] = int(has_gps)
    return out


def cache_paths(cache: Path, photo_id: int) -> tuple[Path, Path]:
    return cache / f"{photo_id}_t.jpg", cache / f"{photo_id}_p.jpg"


def analyse(path: Path, photo_id: int, cache: Path) -> dict:
    img = open_image(path).convert("RGB")
    width, height = img.size
    thumb, preview = cache_paths(cache, photo_id)
    big = img.copy()
    big.thumbnail((PREVIEW, PREVIEW))
    big.save(preview, quality=88)
    small = big.copy()
    small.thumbnail((THUMB, THUMB))
    small.save(thumb, quality=82)
    q = quality.measure(big)
    return {"width": width, "height": height, **asdict(q)}


class Cancelled(Exception):
    """Raised by a progress callback when the person stops the job."""


def scan(folder: Path, lib: Library, s: Settings, progress: Progress | None = None) -> dict:
    """Add new or changed files, then regroup bursts for the whole folder."""
    folder = folder.expanduser().resolve()
    report = progress or (lambda stage, done, total: None)
    timings: dict[str, float] = {}
    files = find(folder)
    known = {
        r["path"]: r
        for r in lib.rows(
            "SELECT id, path, mtime, suggestion, camera FROM photos WHERE folder = ?", str(folder)
        )
    }
    todo, new = [], set()
    for f in files:
        mtime = os.stat(f).st_mtime
        row = known.get(str(f))
        read_ok = row and row["suggestion"] != "error" and cache_paths(s.cache, row["id"])[1].exists()
        if row and read_ok and row["mtime"] == mtime:
            if row["camera"] is None and f.suffix.lower() in RAWS:  # older versions missed CR3 details
                lib.update(row["id"], **metadata(f))
            continue  # already read; files that failed before are tried again
        meta = metadata(f)
        if row:
            pid = row["id"]
        else:
            new.add(f)
            pid = lib.execute(
                "INSERT INTO photos (path, folder, name) VALUES (?, ?, ?)",
                str(f),
                str(folder),
                f.name,
            )
        lib.update(pid, mtime=mtime, **meta)
        todo.append((f, pid))

    start = time.perf_counter()
    done = 0
    pool = ThreadPoolExecutor(max_workers=min(8, os.cpu_count() or 2))
    futures = {pool.submit(analyse, f, pid, s.cache): (f, pid) for f, pid in todo}
    try:
        for fut in futures:
            f, pid = futures[fut]
            try:
                lib.update(pid, **fut.result())
            except Exception as err:
                lib.update(pid, suggestion="error", reasons=[f"could not read: {err}"])
            new.discard(f)
            done += 1
            report("previews and quality", done, len(todo))
    except Cancelled:  # keep what was read, forget new photos that weren't
        pool.shutdown(cancel_futures=True)
        for f, pid in todo:
            if f in new:
                forget(lib, s.cache, pid)
        regroup(folder, lib, s)
        raise
    finally:
        pool.shutdown()
    timings["previews_and_quality"] = round(time.perf_counter() - start, 2)

    if s.visual_search and embed.available():
        start = time.perf_counter()
        todo_vec = embed.missing(lib, str(folder))
        for i in range(0, len(todo_vec), 32):
            batch = todo_vec[i : i + 32]
            vecs = embed.images([cache_paths(s.cache, p["id"])[0] for p in batch])
            for p, v in zip(batch, vecs, strict=True):
                lib.update(p["id"], embedding=v.tobytes())
            report("visual search index", min(i + 32, len(todo_vec)), len(todo_vec))
        timings["visual_index"] = round(time.perf_counter() - start, 2)

    start = time.perf_counter()
    regroup(folder, lib, s)
    timings["bursts_and_suggestions"] = round(time.perf_counter() - start, 2)
    removed = set(known) - {str(f) for f in files}
    for path in removed:
        forget(lib, s.cache, known[path]["id"])
    result = {"folder": str(folder), "found": len(files), "analysed": len(todo),
              "removed": len(removed), "seconds": timings}  # fmt: skip
    lib.log("owner", "scan", **result)
    return result


def survey(folder: Path, budget: float = 1.0, samples: int = 6) -> dict:
    """Count photos below a folder (stopping after `budget` seconds) and pick a few, spread out, to show."""
    start, found, unsupported, more = time.perf_counter(), [], 0, False
    for root, dirs, names in os.walk(folder):
        dirs[:] = sorted(d for d in dirs if not d.startswith("."))
        for n in sorted(names):
            ext = Path(n).suffix.lower()
            if ext in IMAGES | RAWS and not n.startswith("."):
                found.append(str(Path(root) / n))
            unsupported += ext in UNSUPPORTED
        if time.perf_counter() - start > budget:
            more = True
            break
    spread = found[:: max(1, len(found) // samples)][:samples]
    return {"photos": len(found), "more": more, "unsupported": unsupported, "samples": spread}


def small_preview(path: Path, edge: int = 240) -> bytes:
    img = open_image(path) if path.suffix.lower() in RAWS else Image.open(path)
    img.draft("RGB", (edge * 2, edge * 2))  # JPEGs decode at reduced size: fast even for big files
    img = ImageOps.exif_transpose(img).convert("RGB")
    img.thumbnail((edge, edge))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=80)
    return buf.getvalue()


def forget(lib: Library, cache: Path, photo_id: int) -> None:
    """Remove a photo from the library and its previews. The original file is never touched."""
    lib.execute("DELETE FROM photos WHERE id = ?", photo_id)
    for p in cache_paths(cache, photo_id):
        p.unlink(missing_ok=True)


def remove_folder(lib: Library, cache: Path, folder: str) -> int:
    ids = [r["id"] for r in lib.rows("SELECT id FROM photos WHERE folder = ?", folder)]
    for pid in ids:
        forget(lib, cache, pid)
    return len(ids)


def regroup(folder: Path, lib: Library, s: Settings) -> None:
    photos = lib.rows(
        "SELECT id, name, taken_at, sharpness, highlights, shadows, phash FROM photos "
        "WHERE folder = ? AND phash IS NOT NULL",
        str(folder),
    )
    for p in photos:
        p["ts"] = timestamp(p["taken_at"])
        p["verdict"] = quality.judge(
            quality.Quality(p["sharpness"], p["highlights"], p["shadows"], 0, p["phash"]),
            s.blur_threshold, s.highlight_clip, s.shadow_clip,
        )  # fmt: skip
    seen: list[dict] = []
    for burst in quality.group_bursts(photos, s.burst_seconds, s.burst_distance):
        best, why = quality.pick_keeper(burst)
        for p in burst:
            reasons = list(p["verdict"].reasons)
            suggestion = p["verdict"].suggestion
            if p is best and suggestion == "keep":
                reasons.insert(0, why or "sharp, well exposed")
            elif p is not best and suggestion == "keep":
                suggestion = "maybe"
                reasons.append(f"another frame in this burst of {len(burst)} is sharper")
            dup = next((o["id"] for o in seen if quality.distance(o["phash"], p["phash"])
                        <= s.duplicate_distance), None)  # fmt: skip
            if dup and len(burst) == 1:
                suggestion = "maybe" if suggestion == "keep" else suggestion
                reasons.append("near-duplicate of an earlier photo")
            lib.update(p["id"], burst=burst[0]["id"], burst_size=len(burst), duplicate_of=dup,
                       suggestion=suggestion, reasons=reasons)  # fmt: skip
        seen.extend(burst)


def timestamp(taken_at: str | None) -> float | None:
    if not taken_at:
        return None
    return datetime.fromisoformat(taken_at).timestamp()


def exposure_text(shutter: str | None, aperture: float | None, iso: int | None) -> str:
    parts = [shutter, f"f/{aperture:g}" if aperture else None, f"ISO {iso}" if iso else None]
    return " · ".join(p for p in parts if p)
