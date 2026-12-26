import types
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import ExifTags, Image

from keepers import api


def test_everything_but_health_and_login_needs_the_owner(owner):
    stranger = TestClient(api.app)
    assert stranger.get("/api/health").status_code == 200
    for path in ("/api/status", "/api/folders", "/api/photos?folder=x", "/api/photos/1/preview",
                 "/api/search?q=x", "/api/galleries", "/api/events"):  # fmt: skip
        assert stranger.get(path).status_code == 401, path
    assert stranger.get("/api/login?token=wrong").status_code == 401


def test_cull_then_apply_writes_sidecars_only(owner, shoot):
    folder = owner.get("/api/folders").json()[0]["folder"]
    photos = owner.get("/api/photos", params={"folder": folder}).json()
    keep, drop = photos[0]["id"], photos[1]["id"]
    owner.patch(f"/api/photos/{keep}", json={"decision": "pick", "rating": 4})
    owner.patch(f"/api/photos/{drop}", json={"decision": "reject"})
    assert not list(shoot.glob("*.xmp"))  # nothing written before Apply
    assert owner.post("/api/xmp", json={"folder": folder}).json()["written"] == 2
    assert len(list(shoot.glob("*.xmp"))) == 2
    events = [e["action"] for e in owner.get("/api/events").json()]
    assert {"scan", "photo.update", "xmp.write"} <= set(events)


def test_a_client_sees_one_gallery_and_chooses_before_any_export(owner, tmp_path):
    folder = owner.get("/api/folders").json()[0]["folder"]
    ids = [p["id"] for p in owner.get("/api/photos", params={"folder": folder}).json()]
    with_gps = [p["id"] for p in owner.get("/api/photos", params={"folder": folder}).json() if p["has_gps"]]
    chosen = with_gps[:2]
    g = owner.post(
        "/api/galleries", json={"name": "Lofoten", "client": "Ada", "photo_ids": chosen + ids[:1]}
    ).json()
    client = TestClient(api.app)  # no owner cookie
    view = client.get(f"/api/client/{g['token']}").json()
    assert view["status"] == "sent" and len(view["photos"]) == 3
    assert client.get(f"/api/client/{g['token']}/photos/{chosen[0]}").status_code == 200
    outsider = next(i for i in ids if i not in chosen + ids[:1])
    assert client.get(f"/api/client/{g['token']}/photos/{outsider}").status_code == 404
    assert client.post(f"/api/client/{g['token']}/picks", json={"photo_ids": [outsider]}).status_code == 403
    assert client.get("/api/status").status_code == 401

    out = tmp_path / "export"
    assert owner.post(f"/api/galleries/{g['id']}/export", json={"folder": str(out)}).status_code == 409
    client.post(f"/api/client/{g['token']}/picks", json={"photo_ids": chosen})
    files = owner.post(f"/api/galleries/{g['id']}/export", json={"folder": str(out)}).json()["files"]
    assert len(files) == 2
    for f in files:
        exif = Image.open(out / f).getexif()
        assert not exif.get_ifd(ExifTags.IFD.GPSInfo)  # the position never leaves
        assert exif.get(ExifTags.Base.Model) == "Keepers Demo X1"  # the rest of EXIF does


def test_story_has_no_near_duplicates(owner):
    from keepers import quality

    story = owner.get("/api/story", params={"count": 8}).json()
    assert 3 <= len(story) <= 8 and all(p["story_reason"] for p in story)
    photos = {
        p["id"]: p
        for p in owner.get(
            "/api/photos", params={"folder": owner.get("/api/folders").json()[0]["folder"]}
        ).json()
    }
    hashes = [api.lib().photo(p["id"])["phash"] for p in story]
    assert all(quality.distance(a, b) > 6 for i, a in enumerate(hashes) for b in hashes[i + 1 :])
    assert all(photos[p["id"]]["suggestion"] != "reject" for p in story)


def test_search_understands_settings(owner):
    out = owner.get("/api/search", params={"q": "85mm photos from september 2026"}).json()
    assert out["understood"] == ["85 mm", "2026", "September"] and out["text"] == ""
    assert out["results"] and all(abs(r["focal_length"] - 85) <= 2 for r in out["results"])
    words = owner.get("/api/search", params={"q": "cabin"}).json()  # no captions yet, no visual index
    assert words["results"] == [] and words["text"] == "cabin"


def test_models_are_optional(owner):
    assert owner.post("/api/ask", json={"question": "which lens?"}).status_code == 409
    assert owner.post("/api/describe", json={"ids": [1]}).status_code == 409


def test_web_app_or_a_helpful_page(owner):
    r = owner.get("/g/some-token")
    assert r.status_code in (200, 503) and "Keepers" in r.text
    assert Path(api.STATIC).name == "static"


def test_agreement_counts_only_your_own_decisions(owner):
    folder = owner.get("/api/folders").json()[0]["folder"]
    photos = owner.get("/api/photos", params={"folder": folder}).json()
    before = owner.get("/api/quality").json()["agreement"]["decisions"]
    undecided = [p["id"] for p in photos if not p["decision"]]
    owner.post("/api/photos/bulk", json={"ids": undecided, "decision": "pick"})
    assert (
        owner.get("/api/quality").json()["agreement"]["decisions"] == before
    )  # accepted in bulk: not counted
    owner.patch(f"/api/photos/{undecided[0]}", json={"decision": "reject"})
    assert owner.get("/api/quality").json()["agreement"]["decisions"] == before + 1


def test_open_is_the_default_command(monkeypatch):
    from keepers import cli

    seen = []
    monkeypatch.setattr(cli, "serve", lambda *a: seen.append(a))
    for argv in ([], ["~/shoot"], ["--no-browser", "--port", "8790"]):
        cli.main(argv)
    assert seen == [(None, None, None, False), ("~/shoot", None, None, False), (None, None, 8790, True)]


def test_works_under_a_proxy_path(owner):
    resp = TestClient(api.app).get(f"/api/login?token={api.state.token}", follow_redirects=False)
    assert resp.headers["location"] == "../"  # back to wherever the app is mounted
    assert "path=/;" not in resp.headers["set-cookie"].lower()  # not sent to other apps on the host
    index = api.STATIC / "index.html"
    if index.exists():
        html = index.read_text()
        assert 'src="/' not in html and 'href="/' not in html


def test_settings_file_in_the_library_and_launcher_commands(tmp_path, monkeypatch, capsys):
    import importlib

    from keepers import cli, config

    monkeypatch.setenv("KEEPERS_HOME", str(tmp_path))
    (tmp_path / ".env").write_text("KEEPERS_PORT=8123\nKEEPERS_VISUAL_SEARCH=false\n")
    importlib.reload(config)
    try:
        s = config.Settings()
        assert (s.home, s.port, s.visual_search) == (tmp_path, 8123, False)
    finally:
        monkeypatch.delenv("KEEPERS_HOME")
        importlib.reload(config)
    cli.main(["jupyter"])
    snippet = capsys.readouterr().out
    c = types.SimpleNamespace(ServerProxy=types.SimpleNamespace(servers={}))
    exec(snippet, {"c": c})
    assert c.ServerProxy.servers["keepers"]["command"][-1] == "{port}"


def test_a_busy_port_gets_a_clear_message():
    import socket

    import pytest

    from keepers import cli

    with socket.socket() as busy:
        busy.bind(("127.0.0.1", 0))
        busy.listen()
        with pytest.raises(SystemExit, match="already in use"):
            cli.main(["--no-browser", "--port", str(busy.getsockname()[1])])


def test_import_dialog_counts_subfolders_and_shows_samples(owner, tmp_path):
    (tmp_path / "day1" / "raw").mkdir(parents=True)
    for i, folder in enumerate(["day1", "day1/raw", "day1/raw"]):
        Image.new("RGB", (800, 600), (40 * i, 90, 120)).save(tmp_path / folder / f"p{i}.jpg")
    (tmp_path / "day1" / "IMG_1.HEIC").write_bytes(b"x")
    listing = owner.get("/api/browse", params={"path": str(tmp_path)}).json()
    assert (listing["photos"], listing["unsupported"], listing["more"]) == (3, 1, False)
    assert len(listing["samples"]) == 3
    small = owner.get("/api/browse/preview", params={"path": listing["samples"][0]})
    assert small.status_code == 200 and small.headers["content-type"] == "image/jpeg"
    assert (
        owner.get("/api/browse/preview", params={"path": str(tmp_path / "day1" / "IMG_1.HEIC")}).status_code
        == 404
    )


def test_photoshop_only_opens_on_this_computer(owner, monkeypatch):
    from keepers import apps

    photos = owner.get("/api/photos", params={"folder": owner.get("/api/folders").json()[0]["folder"]}).json()
    ids = {"ids": [p["id"] for p in photos[:3]]}
    assert owner.get("/api/status").json()["photoshop"] is False  # the test client isn't a local browser
    assert owner.post("/api/photoshop", json=ids).status_code == 409
    monkeypatch.setattr(apps, "usable", lambda request: True)
    monkeypatch.setattr(apps, "open_in_photoshop", lambda paths: False)
    assert "not installed" in owner.post("/api/photoshop", json=ids).json()["detail"]
    opened: list = []
    monkeypatch.setattr(apps, "open_in_photoshop", lambda paths: opened.extend(paths) or True)
    assert owner.post("/api/photoshop", json=ids).json() == {"opened": 3} and len(opened) == 3


def test_a_running_import_can_be_cancelled(tmp_path, monkeypatch):
    import pytest

    from keepers import ingest
    from keepers.config import Settings
    from keepers.library import Library

    s = Settings(home=tmp_path / "home", visual_search=False)
    s.cache.mkdir(parents=True)
    lib = Library(s.db)
    shoot = tmp_path / "shoot"
    shoot.mkdir()
    for i in range(12):
        Image.new("RGB", (64, 48), (i * 20, 80, 90)).save(shoot / f"{i}.jpg")

    def stop_after_three(stage, done, total):
        if done >= 3:
            raise ingest.Cancelled

    with pytest.raises(ingest.Cancelled):
        ingest.scan(shoot, lib, s, stop_after_three)
    kept = lib.rows("SELECT id FROM photos")
    assert len(kept) == 3  # photos read before stopping stay; the rest are forgotten
    assert all(ingest.cache_paths(s.cache, r["id"])[1].exists() for r in kept)
    assert ingest.scan(shoot, lib, s)["analysed"] == 9  # importing again continues


def test_previews_are_rechecked_so_a_reused_photo_number_shows_the_new_photo(owner):
    folder = owner.get("/api/folders").json()[0]["folder"]
    pid = owner.get("/api/photos", params={"folder": folder}).json()[0]["id"]
    first = owner.get(f"/api/photos/{pid}/thumb")
    assert first.headers["cache-control"] == "private, no-cache"
    again = owner.get(f"/api/photos/{pid}/thumb", headers={"If-None-Match": first.headers["etag"]})
    assert again.status_code == 304 and not again.content  # unchanged: nothing re-sent
    stale = owner.get(f"/api/photos/{pid}/thumb", headers={"If-None-Match": '"old-photo"'})
    assert stale.status_code == 200 and stale.content == first.content
