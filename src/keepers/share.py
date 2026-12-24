"""Stories, client galleries and exports. The client chooses (a second person approves) before
anything is exported, and exports never carry the GPS position."""

import secrets
from pathlib import Path

import numpy as np
from PIL import ExifTags, Image

from keepers import embed, ingest, quality
from keepers.library import Library, now

STATUSES = ("draft", "sent", "chosen", "exported")


def story(lib: Library, folder: str | None, count: int = 12) -> list[dict]:
    """Best photos that don't repeat each other: greedy, quality first, then the most different
    from what is already chosen (maximal marginal relevance), finally in time order."""
    where, args = ["COALESCE(decision, '') != 'reject'", "suggestion IN ('keep', 'maybe')"], []
    if folder:
        where.append("folder = ?")
        args.append(folder)
    pool = lib.rows(f"SELECT * FROM photos WHERE {' AND '.join(where)}", *args)
    pool.sort(key=lambda p: (p["decision"] == "pick", p["suggestion"] == "keep", p["sharpness"]),
              reverse=True)  # fmt: skip
    vecs = embed.vectors(lib, [p["id"] for p in pool]) if pool else {}
    chosen: list[dict] = []
    while pool and len(chosen) < count:

        def gain(p: dict) -> float:
            if not chosen:
                return 1.0
            if p["id"] in vecs and all(c["id"] in vecs for c in chosen):
                return 1 - max(float(np.dot(vecs[p["id"]], vecs[c["id"]])) for c in chosen)
            return min(quality.distance(p["phash"], c["phash"]) for c in chosen) / 64

        best = max(pool[:200], key=lambda p: 0.35 * (p["decision"] == "pick") + gain(p))
        if chosen and gain(best) < 0.02:
            break
        best["story_reason"] = "your pick" if best["decision"] == "pick" else "suggested keeper"
        if chosen:
            best["story_reason"] += ", different from the others"
        chosen.append(best)
        pool.remove(best)
    return sorted(chosen, key=lambda p: p["taken_at"] or "")


def create_gallery(lib: Library, name: str, client: str, photo_ids: list[int], message: str = "") -> dict:
    token = secrets.token_urlsafe(16)
    gid = lib.execute(
        "INSERT INTO galleries (token, name, client, status, created_at, message) "
        "VALUES (?, ?, ?, 'sent', ?, ?)",
        token, name, client, now(), message,
    )  # fmt: skip
    for pos, pid in enumerate(photo_ids):
        lib.execute("INSERT INTO gallery_photos (gallery_id, photo_id, position) VALUES (?, ?, ?)",
                    gid, pid, pos)  # fmt: skip
    lib.log("owner", "gallery.create", gallery=gid, client=client, photos=len(photo_ids))
    return gallery(lib, gid) or {}


def gallery(lib: Library, gid: int) -> dict | None:
    g = lib.row("SELECT * FROM galleries WHERE id = ?", gid)
    if g:
        g["photos"] = lib.rows(
            "SELECT p.id, p.name, p.caption, p.alt_text, p.width, p.height, gp.position, gp.client_pick "
            "FROM gallery_photos gp JOIN photos p ON p.id = gp.photo_id WHERE gp.gallery_id = ? "
            "ORDER BY gp.position",
            gid,
        )
    return g


def by_token(lib: Library, token: str) -> dict | None:
    g = lib.row("SELECT id FROM galleries WHERE token = ?", token)
    return gallery(lib, g["id"]) if g else None


def client_choose(lib: Library, token: str, picks: list[int]) -> dict:
    g = by_token(lib, token)
    if not g or g["status"] not in ("sent", "chosen"):
        raise PermissionError("this gallery is not open for choices")
    allowed = {p["id"] for p in g["photos"]}
    if not set(picks) <= allowed:
        raise PermissionError("those photos are not in this gallery")
    lib.execute("UPDATE gallery_photos SET client_pick = 0 WHERE gallery_id = ?", g["id"])
    for pid in picks:
        lib.execute("UPDATE gallery_photos SET client_pick = 1 WHERE gallery_id = ? AND photo_id = ?",
                    g["id"], pid)  # fmt: skip
    lib.execute("UPDATE galleries SET status = 'chosen' WHERE id = ?", g["id"])
    lib.log(f"client:{g['client']}", "gallery.choose", gallery=g["id"], picks=picks)
    return by_token(lib, token) or {}


def export(lib: Library, gid: int, target: Path, max_edge: int | None = None) -> dict:
    g = gallery(lib, gid)
    if not g or g["status"] not in ("chosen", "exported"):
        raise PermissionError("the client hasn't chosen yet: nothing is exported before they do")
    target.mkdir(parents=True, exist_ok=True)
    written = []
    for p in (p for p in g["photos"] if p["client_pick"]):
        src = Path(lib.photo(p["id"])["path"])  # type: ignore[index]
        out = target / f"{Path(p['name']).stem}.jpg"
        save_without_gps(src, out, max_edge)
        written.append(out.name)
    lib.execute("UPDATE galleries SET status = 'exported' WHERE id = ?", gid)
    lib.log("owner", "gallery.export", gallery=gid, folder=str(target), files=written)
    return {"folder": str(target), "files": written}


def save_without_gps(src: Path, out: Path, max_edge: int | None = None) -> None:
    img = ingest.open_image(src)
    exif = Image.open(src).getexif() if src.suffix.lower() not in ingest.RAWS else Image.Exif()
    exif.pop(ExifTags.Base.GPSInfo, None)
    exif.pop(ExifTags.Base.Orientation, None)  # pixels are already upright
    img = img.convert("RGB")
    if max_edge:
        img.thumbnail((max_edge, max_edge))
    img.save(out, "JPEG", quality=94, exif=exif.tobytes())
