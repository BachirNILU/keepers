"""The library: one SQLite file. Originals are never touched; everything we learn lives here."""

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS photos (
    id INTEGER PRIMARY KEY,
    path TEXT UNIQUE NOT NULL,
    folder TEXT NOT NULL,
    name TEXT NOT NULL,
    mtime REAL,
    taken_at TEXT,
    camera TEXT, lens TEXT, focal_length REAL, aperture REAL, shutter TEXT, iso INTEGER,
    width INTEGER, height INTEGER, has_gps INTEGER DEFAULT 0,
    sharpness REAL, highlights REAL, shadows REAL, brightness REAL, phash TEXT,
    burst INTEGER, burst_size INTEGER DEFAULT 1, duplicate_of INTEGER,
    suggestion TEXT, reasons TEXT DEFAULT '[]',
    decision TEXT, decision_source TEXT, rating INTEGER, decided_at TEXT,
    caption TEXT, alt_text TEXT, keywords TEXT DEFAULT '[]',
    described_by TEXT, description_status TEXT,
    flagged TEXT,
    embedding BLOB,
    xmp_written_at TEXT
);
CREATE INDEX IF NOT EXISTS photos_folder ON photos(folder);
CREATE TABLE IF NOT EXISTS galleries (
    id INTEGER PRIMARY KEY,
    token TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    client TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'draft',
    created_at TEXT NOT NULL,
    message TEXT
);
CREATE TABLE IF NOT EXISTS gallery_photos (
    gallery_id INTEGER REFERENCES galleries(id) ON DELETE CASCADE,
    photo_id INTEGER REFERENCES photos(id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    client_pick INTEGER DEFAULT 0,
    PRIMARY KEY (gallery_id, photo_id)
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY,
    at TEXT NOT NULL,
    actor TEXT NOT NULL,
    action TEXT NOT NULL,
    detail TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS usage (
    id INTEGER PRIMARY KEY,
    at TEXT NOT NULL,
    task TEXT NOT NULL,
    model TEXT NOT NULL,
    input_tokens INTEGER, output_tokens INTEGER, seconds REAL
);
"""

JSON_FIELDS = ("reasons", "keywords")


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


class Library:
    def __init__(self, path: Path) -> None:
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as c:
            c.executescript(SCHEMA)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path, timeout=30)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def rows(self, sql: str, *args: Any) -> list[dict]:
        with self.connect() as c:
            return [decode(r) for r in c.execute(sql, args)]

    def row(self, sql: str, *args: Any) -> dict | None:
        found = self.rows(sql, *args)
        return found[0] if found else None

    def execute(self, sql: str, *args: Any) -> int:
        with self.connect() as c:
            return c.execute(sql, args).lastrowid or 0

    def update(self, photo_id: int, **fields: Any) -> None:
        if not fields:
            return
        cols = ", ".join(f"{k} = ?" for k in fields)
        values = [json.dumps(v) if k in JSON_FIELDS else v for k, v in fields.items()]
        self.execute(f"UPDATE photos SET {cols} WHERE id = ?", *values, photo_id)

    def log(self, actor: str, action: str, **detail: Any) -> None:
        self.execute(
            "INSERT INTO events (at, actor, action, detail) VALUES (?, ?, ?, ?)",
            now(), actor, action, json.dumps(detail, default=str),
        )  # fmt: skip

    def photo(self, photo_id: int) -> dict | None:
        return self.row("SELECT * FROM photos WHERE id = ?", photo_id)

    def folders(self) -> list[dict]:
        return self.rows(
            """SELECT folder, COUNT(*) AS photos,
                      SUM(decision = 'pick') AS picks, SUM(decision = 'reject') AS rejects,
                      SUM(decision IS NULL) AS undecided, MIN(taken_at) AS first, MAX(taken_at) AS last
               FROM photos GROUP BY folder ORDER BY last DESC"""
        )


def decode(row: sqlite3.Row) -> dict:
    d = dict(row)
    d.pop("embedding", None)
    for k in JSON_FIELDS:
        if k in d and isinstance(d[k], str):
            d[k] = json.loads(d[k])
    return d
