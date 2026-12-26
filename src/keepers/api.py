"""The HTTP API and the web app. The owner signs in with a one-time link printed by `keepers`;
clients see one gallery through its secret link and nothing else."""

import json
import secrets
import threading
import time
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from openai import OpenAI
from pydantic import BaseModel, Field

from keepers import __version__, apps, ask, embed, ingest, search, share, vision, xmp
from keepers.config import Settings, settings
from keepers.library import Library, now

STATIC = Path(__file__).parent / "static"
COOKIE = "keepers_owner"
app = FastAPI(title="Keepers", version=__version__, docs_url="/api/docs", openapi_url="/api/openapi.json")


class State:
    def __init__(self) -> None:
        self.lib: Library | None = None
        self.token = ""
        self.job: dict = {"running": False}
        self.overrides: dict = {}


state = State()


def config() -> Settings:
    return settings().model_copy(update=state.overrides)


def lib() -> Library:
    if state.lib is None:
        s = config()
        state.lib = Library(s.db)
        path = s.home / "config.json"
        state.overrides = json.loads(path.read_text()) if path.exists() else {}
        state.token = owner_token(s.home)
    return state.lib  # type: ignore[return-value]


def owner_token(home: Path) -> str:
    path = home / "owner_token"
    if not path.exists():
        path.write_text(secrets.token_urlsafe(24))
        path.chmod(0o600)
    return path.read_text().strip()


def owner(request: Request) -> Library:
    library = lib()
    if not secrets.compare_digest(request.cookies.get(COOKIE, ""), state.token):
        raise HTTPException(401, "Open Keepers with the link printed in the terminal.")
    return library


Owner = Annotated[Library, Depends(owner)]


def llm(s: Settings) -> OpenAI:
    if s.vision == "off":
        raise HTTPException(409, "No model is connected. Choose one in Settings.")
    return OpenAI(base_url=s.llm_url, api_key=s.openai_api_key or "ollama", timeout=300)


# --- session -----------------------------------------------------------------------------------


@app.get("/api/login")
def login(token: str) -> RedirectResponse:
    lib()
    if not secrets.compare_digest(token, state.token):
        raise HTTPException(401, "This link is not valid. Use the one printed by `keepers`.")
    resp = RedirectResponse("../", status_code=303)  # relative: works under a proxy path too
    # No Path: the browser scopes the cookie to this app's api/ folder, not the whole host
    resp.set_cookie(COOKIE, state.token, path=None, httponly=True, samesite="strict", max_age=30 * 86400)
    return resp


@app.get("/api/health")
def health() -> dict:
    return {"ok": True, "version": __version__}


@app.get("/api/status")
def status(library: Owner, request: Request) -> dict:
    s = config()
    counts = library.row(
        "SELECT COUNT(*) AS photos, SUM(decision = 'pick') AS picks, SUM(decision = 'reject') AS rejects, "
        "SUM(caption IS NOT NULL) AS described FROM photos"
    )
    model = {"provider": s.vision, "vision_model": s.vision_model, "chat_model": s.chat_model,
             "url": s.llm_url, "openai_url": s.openai_url, "has_key": bool(s.openai_api_key)}  # fmt: skip
    visual = s.visual_search and embed.available()
    return {"version": __version__, "counts": counts, "job": state.job, "visual_search": visual,
            "model": model, "home": str(s.home), "photoshop": apps.usable(request)}  # fmt: skip


class ModelSettings(BaseModel):
    vision: Literal["off", "ollama", "openai"]
    vision_model: str = Field(min_length=1, max_length=100)
    chat_model: str = Field(min_length=1, max_length=100)
    ollama_url: str = Field(max_length=200)


@app.put("/api/settings")
def save_settings(body: ModelSettings, request: Request, library: Owner) -> dict:
    state.overrides.update(body.model_dump())
    (config().home / "config.json").write_text(json.dumps(state.overrides, indent=1))
    library.log("owner", "settings", **body.model_dump())
    return status(library, request)


@app.post("/api/settings/test")
def test_model(library: Owner) -> dict:
    s = config()
    client = llm(s)
    try:
        models = [m.id for m in client.models.list().data]
    except HTTPException:
        raise
    except Exception:
        models = []  # some servers (GitHub Models) don't list models: ask the chat model for one word instead
    try:
        if not models:
            say_ok = [{"role": "user", "content": "Say ok"}]
            client.chat.completions.create(model=s.chat_model, messages=say_ok, max_tokens=5)  # type: ignore[arg-type]
            models = [s.chat_model]
    except Exception as err:
        raise HTTPException(502, f"Can't reach the model server at {s.llm_url}: {err}") from err
    sees_images = None
    if s.vision_model in models or s.vision == "openai":
        sees_images = vision.sees_images(client, s.vision_model)
    return {"ok": True, "models": models, "has_vision_model": s.vision_model in models,
            "has_chat_model": s.chat_model in models, "sees_images": sees_images}  # fmt: skip


# --- import ------------------------------------------------------------------------------------


class ScanRequest(BaseModel):
    folder: str


def start_job(kind: str, work) -> dict:
    if state.job.get("running"):
        raise HTTPException(409, "Keepers is already working on something. Try again in a moment.")
    state.job = {"running": True, "kind": kind, "stage": "starting", "done": 0, "total": 0,
                 "started": time.time()}  # fmt: skip

    def progress(stage: str, done: int, total: int) -> None:
        if state.job.get("cancel"):
            raise ingest.Cancelled
        state.job.update(stage=stage, done=done, total=total)

    def run() -> None:
        try:
            state.job["result"] = work(progress)
        except ingest.Cancelled:
            state.job["cancelled"] = True
        except Exception as err:
            state.job["error"] = str(err)
        finally:
            state.job["running"] = False
            state.job["seconds"] = round(time.time() - state.job["started"], 1)

    threading.Thread(target=run, daemon=True).start()
    return state.job


@app.post("/api/scan")
def scan(body: ScanRequest, library: Owner) -> dict:
    folder = Path(body.folder).expanduser()
    if not folder.is_dir():
        raise HTTPException(404, f"No folder at {folder}")
    return start_job("import", lambda p: ingest.scan(folder, library, config(), p))


@app.post("/api/demo")
def demo(library: Owner) -> dict:
    from keepers.demo import make_shoot

    folder = config().home / "demo-shoot"

    def work(p):
        p("drawing a demo shoot", 0, 1)
        make_shoot(folder)
        return ingest.scan(folder, library, config(), p)

    return start_job("import", work)


@app.get("/api/job")
def job(_: Owner) -> dict:
    return state.job


@app.post("/api/job/cancel")
def cancel_job(_: Owner) -> dict:
    """Stop at the next photo. Photos already read are kept."""
    if state.job.get("running"):
        state.job["cancel"] = True
    return state.job


@app.get("/api/folders")
def folders(library: Owner) -> list[dict]:
    return library.folders()


@app.delete("/api/folders")
def remove_folder(folder: str, library: Owner) -> dict:
    """Forget a shoot: its decisions, captions and previews. The photos on disk are not touched."""
    if state.job.get("running"):
        raise HTTPException(409, "Wait until the current job has finished.")
    removed = ingest.remove_folder(library, config().cache, folder)
    if not removed:
        raise HTTPException(404, "No such shoot")
    library.log("owner", "remove_folder", folder=folder, photos=removed)
    return {"removed": removed}


@app.get("/api/browse")
def browse(_: Owner, path: str = "~") -> dict:
    p = Path(path).expanduser().resolve()
    if not p.is_dir():
        raise HTTPException(404, "Not a folder")
    dirs = sorted(d.name for d in p.iterdir() if d.is_dir() and not d.name.startswith("."))[:300]
    return {"path": str(p), "parent": str(p.parent), "folders": dirs, **ingest.survey(p)}


@app.get("/api/browse/preview")
def browse_preview(_: Owner, path: str) -> Response:
    """A small preview of a photo in a folder you are about to import."""
    p = Path(path).expanduser().resolve()
    if not p.is_file() or p.suffix.lower() not in ingest.IMAGES | ingest.RAWS:
        raise HTTPException(404, "Not a photo")
    try:
        data = ingest.small_preview(p)
    except Exception as err:
        raise HTTPException(422, f"Can't read this photo: {err}") from err
    return Response(data, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=3600"})


# --- photos ------------------------------------------------------------------------------------

LIST_FIELDS = ("id, name, folder, taken_at, width, height, camera, lens, focal_length, aperture, shutter, "
               "iso, has_gps, sharpness, highlights, shadows, brightness, burst, burst_size, duplicate_of, "
               "suggestion, reasons, decision, rating, caption, alt_text, keywords, description_status, "
               "flagged, described_by, xmp_written_at")  # fmt: skip


@app.get("/api/photos")
def photos(folder: str, library: Owner) -> list[dict]:
    return library.rows(f"SELECT {LIST_FIELDS} FROM photos WHERE folder = ? ORDER BY taken_at, name", folder)


class PhotoUpdate(BaseModel):
    decision: Literal["pick", "reject"] | None = None
    clear_decision: bool = False
    rating: int | None = Field(None, ge=0, le=5)
    caption: str | None = Field(None, max_length=300)
    alt_text: str | None = Field(None, max_length=400)
    keywords: list[str] | None = Field(None, max_length=30)
    approve_description: bool = False


@app.patch("/api/photos/{photo_id}")
def update_photo(photo_id: int, body: PhotoUpdate, library: Owner) -> dict:
    if not library.photo(photo_id):
        raise HTTPException(404, "No such photo")
    fields = body.model_dump(exclude_unset=True, exclude={"clear_decision", "approve_description"})
    if body.clear_decision:
        fields["decision"] = None
    if "decision" in fields:
        fields["decided_at"] = now()
        fields["decision_source"] = "you" if fields["decision"] else None
    if body.approve_description:
        fields["description_status"] = "approved"
        fields["flagged"] = None
    elif {"caption", "alt_text", "keywords"} & fields.keys():
        fields["description_status"] = "edited"
    library.update(photo_id, **fields)
    library.log(
        "owner",
        "photo.update",
        photo=photo_id,
        **{k: v for k, v in fields.items() if k != "decided_at"},
    )
    return library.photo(photo_id) or {}


class Bulk(BaseModel):
    ids: list[int] = Field(max_length=5000)
    decision: Literal["pick", "reject"] | None


@app.post("/api/photos/bulk")
def bulk(body: Bulk, library: Owner) -> dict:
    for pid in body.ids:
        library.update(pid, decision=body.decision, decided_at=now(), decision_source="accepted")
    library.log("owner", "photo.bulk", ids=len(body.ids), decision=body.decision)
    return {"updated": len(body.ids)}


def cached(photo_id: int, which: int, request: Request) -> Response:
    """The browser keeps previews but checks they are current: a photo number can be reused after
    a shoot is removed, and a re-read photo gets a new preview."""
    path = ingest.cache_paths(config().cache, photo_id)[which]
    if not path.exists():
        raise HTTPException(404, "Preview not ready")
    st = path.stat()
    etag = f'"{st.st_mtime_ns:x}-{st.st_size:x}"'
    headers = {"Cache-Control": "private, no-cache", "ETag": etag}
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers=headers)
    return FileResponse(path, media_type="image/jpeg", headers=headers)


class Photoshop(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=50)


@app.post("/api/photoshop")
def open_in_photoshop(body: Photoshop, request: Request, library: Owner) -> dict:
    """Open the original files in Photoshop. RAW files open together in Camera Raw."""
    if not apps.usable(request):
        raise HTTPException(409, "Photoshop can only be opened when Keepers runs on this computer.")
    paths = [Path(p["path"]) for i in body.ids if (p := library.photo(i))]
    paths = [p for p in paths if p.exists()]
    if not paths:
        raise HTTPException(404, "The original files have moved or were deleted.")
    if not apps.open_in_photoshop(paths):
        raise HTTPException(404, "Photoshop is not installed on this computer.")
    library.log("owner", "photoshop", photos=body.ids)
    return {"opened": len(paths)}


@app.get("/api/photos/{photo_id}/thumb")
def thumb(photo_id: int, request: Request, _: Owner) -> Response:
    return cached(photo_id, 0, request)


@app.get("/api/photos/{photo_id}/preview")
def preview(photo_id: int, request: Request, _: Owner) -> Response:
    return cached(photo_id, 1, request)


class Apply(BaseModel):
    folder: str


@app.post("/api/xmp")
def apply_xmp(body: Apply, library: Owner) -> dict:
    """The approval step: only now is anything written, and only to sidecars."""
    written = 0
    for p in library.rows("SELECT * FROM photos WHERE folder = ? AND (decision IS NOT NULL OR "
                          "description_status = 'approved')", body.folder):  # fmt: skip
        approved = p["description_status"] == "approved"
        rating = -1 if p["decision"] == "reject" else (p["rating"] or 1) if p["decision"] == "pick" else None
        xmp.write(Path(p["path"]), rating=rating,
                  keywords=p["keywords"] if approved else None,
                  caption=p["caption"] if approved else None,
                  alt_text=p["alt_text"] if approved else None)  # fmt: skip
        library.update(p["id"], xmp_written_at=now())
        written += 1
    library.log("owner", "xmp.write", folder=body.folder, files=written)
    return {"written": written}


# --- describe, find, ask -----------------------------------------------------------------------


class Describe(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=500)


@app.post("/api/describe")
def describe(body: Describe, library: Owner) -> dict:
    s = config()
    client = llm(s)

    def work(progress):
        done, flagged = 0, 0
        for i, pid in enumerate(body.ids):
            progress("describing", i, len(body.ids))
            preview = ingest.cache_paths(s.cache, pid)[1]
            if not preview.exists():
                unreadable = "Keepers couldn't read this file. Open its folder again to retry."
                library.update(pid, description_status="failed", flagged=unreadable)
                continue
            try:
                out = vision.describe(preview, client, s.vision_model)
            except Exception as err:
                library.update(pid, description_status="failed", flagged=str(err)[:300])
                continue
            d = out.description
            library.update(pid, caption=d.caption, alt_text=d.alt_text, keywords=d.keywords,
                           described_by=f"{out.model} · {out.prompt_version}",
                           description_status="flagged" if out.flagged else "suggested",
                           flagged="; ".join(out.flagged) or None)  # fmt: skip
            library.execute("INSERT INTO usage (at, task, model, input_tokens, output_tokens, seconds) "
                            "VALUES (?, 'describe', ?, ?, ?, ?)", now(), out.model, out.input_tokens,
                            out.output_tokens, out.seconds)  # fmt: skip
            done += 1
            flagged += bool(out.flagged)
        progress("describing", len(body.ids), len(body.ids))
        return {"described": done, "held_for_review": flagged}

    return start_job("describe", work)


@app.get("/api/search")
def find(q: str, library: Owner) -> dict:
    start = time.perf_counter()
    out = search.search(library, q, visual=config().visual_search)
    out["ms"] = round((time.perf_counter() - start) * 1000)
    return out


class Exchange(BaseModel):
    question: str = Field(max_length=500)
    answer: str = Field(max_length=2000)


class Question(BaseModel):
    question: str = Field(min_length=2, max_length=500)
    history: list[Exchange] = Field(default_factory=list, max_length=6)


@app.post("/api/ask")
def ask_library(body: Question, library: Owner) -> dict:
    s = config()
    start = time.perf_counter()
    try:
        history = [(e.question, e.answer) for e in body.history]
        out = ask.ask(library, llm(s), s.chat_model, body.question, history)
    except HTTPException:
        raise
    except Exception as err:
        raise HTTPException(502, f"The model didn't answer: {err}") from err
    out["seconds"] = round(time.perf_counter() - start, 1)
    return out


@app.get("/api/insights")
def insights(library: Owner) -> dict:
    top = lambda col: library.rows(  # noqa: E731
        f"SELECT {col} AS value, COUNT(*) AS photos FROM photos WHERE {col} IS NOT NULL "
        f"AND decision = 'pick' GROUP BY {col} ORDER BY photos DESC LIMIT 5")  # fmt: skip
    return {
        "lenses": top("lens"),
        "focal_lengths": top("focal_length"),
        "apertures": top("aperture"),
    }


# --- story and sharing -------------------------------------------------------------------------


@app.get("/api/story")
def story(library: Owner, folder: str | None = None, count: int = 12) -> list[dict]:
    return [{k: p[k] for k in ("id", "name", "taken_at", "caption", "story_reason", "width", "height")}
            for p in share.story(library, folder, min(max(count, 3), 40))]  # fmt: skip


class NewGallery(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    client: str = Field(min_length=1, max_length=120)
    photo_ids: list[int] = Field(min_length=1, max_length=200)
    message: str = Field("", max_length=1000)


@app.get("/api/galleries")
def galleries(library: Owner) -> list[dict]:
    return [
        share.gallery(library, g["id"]) for g in library.rows("SELECT id FROM galleries ORDER BY id DESC")
    ]  # type: ignore[misc]


@app.post("/api/galleries")
def new_gallery(body: NewGallery, library: Owner) -> dict:
    return share.create_gallery(library, body.name, body.client, body.photo_ids, body.message)


class Export(BaseModel):
    folder: str | None = None
    max_edge: int | None = Field(None, ge=320, le=12000)


@app.post("/api/galleries/{gid}/export")
def export(gid: int, body: Export, library: Owner) -> dict:
    g = share.gallery(library, gid)
    if not g:
        raise HTTPException(404, "No such gallery")
    target = Path(body.folder).expanduser() if body.folder else config().home / "exports" / safe(g["name"])
    try:
        return share.export(library, gid, target, body.max_edge)
    except PermissionError as err:
        raise HTTPException(409, str(err)) from err


def safe(name: str) -> str:
    return "".join(c if c.isalnum() or c in "-_ " else "_" for c in name).strip() or "gallery"


@app.get("/api/quality")
def quality(library: Owner) -> dict:
    from keepers import agreement

    return {"agreement": agreement.compare(library), "usage": library.rows(
        "SELECT task, model, COUNT(*) AS calls, SUM(input_tokens) AS input_tokens, "
        "SUM(output_tokens) AS output_tokens, ROUND(AVG(seconds), 2) AS seconds "
        "FROM usage GROUP BY task, model"),
        "imports": [json.loads(e["detail"]) for e in library.rows(
            "SELECT detail FROM events WHERE action = 'scan' ORDER BY id DESC LIMIT 10")]}  # fmt: skip


@app.get("/api/events")
def events(library: Owner) -> list[dict]:
    return library.rows("SELECT * FROM events ORDER BY id DESC LIMIT 200")


# --- the client's side: one gallery, nothing else ----------------------------------------------


def client_gallery(token: str) -> dict:
    g = share.by_token(lib(), token)
    if not g:
        raise HTTPException(404, "This gallery doesn't exist or was removed.")
    return g


@app.get("/api/client/{token}")
def client_view(token: str) -> dict:
    g = client_gallery(token)
    return {k: g[k] for k in ("name", "client", "status", "message", "photos", "created_at")}


@app.get("/api/client/{token}/photos/{photo_id}")
def client_photo(token: str, photo_id: int, request: Request) -> Response:
    if photo_id not in {p["id"] for p in client_gallery(token)["photos"]}:
        raise HTTPException(404, "Not in this gallery")
    return cached(photo_id, 1, request)


class Picks(BaseModel):
    photo_ids: list[int] = Field(max_length=200)


@app.post("/api/client/{token}/picks")
def client_picks(token: str, body: Picks) -> dict:
    try:
        g = share.client_choose(lib(), token, body.photo_ids)
    except PermissionError as err:
        raise HTTPException(403, str(err)) from err
    return {k: g[k] for k in ("name", "client", "status", "message", "photos", "created_at")}


# --- the web app -------------------------------------------------------------------------------

if (STATIC / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=STATIC / "assets"), name="assets")


@app.get("/{path:path}", include_in_schema=False, response_model=None)
def spa(path: str) -> HTMLResponse | FileResponse:
    index = STATIC / "index.html"
    if path.startswith("api/"):
        raise HTTPException(404)
    file = (STATIC / path).resolve()
    if path and file.is_file() and file.is_relative_to(STATIC.resolve()):
        return FileResponse(file)  # type: ignore[return-value]
    if not index.exists():
        return HTMLResponse("<h1>Keepers</h1><p>The web interface isn't built. Run "
                            "<code>make web</code> or install a release.</p>", status_code=503)  # fmt: skip
    return HTMLResponse(index.read_text())
