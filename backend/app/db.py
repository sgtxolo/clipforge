"""SQLite muy simple: proyectos, clips y descartes."""
import json
import sqlite3
import threading
import time
import uuid

from .config import DB_PATH

_lock = threading.Lock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS projects (
  id TEXT PRIMARY KEY,
  name TEXT,
  source TEXT,
  video_path TEXT,
  status TEXT,
  progress REAL DEFAULT 0,
  message TEXT,
  settings TEXT,
  duration REAL,
  width INTEGER,
  height INTEGER,
  transcript TEXT,
  error TEXT,
  created REAL
);
CREATE TABLE IF NOT EXISTS clips (
  id TEXT PRIMARY KEY,
  project_id TEXT,
  start REAL,
  end REAL,
  hook_start REAL,
  hook_end REAL,
  score INTEGER,
  scores TEXT,
  explanations TEXT,
  context_note TEXT,
  title TEXT,
  description TEXT,
  hashtags TEXT,
  text TEXT,
  words TEXT,
  keywords TEXT,
  layout TEXT,
  exports TEXT,
  status TEXT DEFAULT 'nuevo',
  discard_reason TEXT,
  views TEXT,
  created REAL
);
CREATE INDEX IF NOT EXISTS ix_clips_project ON clips(project_id);
CREATE TABLE IF NOT EXISTS schedule (
  id TEXT PRIMARY KEY,
  clip_id TEXT,
  export_key TEXT,
  platform TEXT,
  when_ts REAL,
  title TEXT,
  description TEXT,
  hashtags TEXT,
  privacy TEXT,
  status TEXT,
  error TEXT,
  url TEXT,
  attempts INTEGER DEFAULT 0,
  created REAL
);
CREATE INDEX IF NOT EXISTS ix_schedule_when ON schedule(when_ts);
"""

JSON_FIELDS = {"settings", "transcript", "scores", "explanations", "hashtags", "words",
               "keywords", "exports", "views", "edit"}


def conn() -> sqlite3.Connection:
    c = sqlite3.connect(DB_PATH, check_same_thread=False, timeout=30)
    c.row_factory = sqlite3.Row
    return c


def init() -> None:
    with conn() as c:
        c.executescript(SCHEMA)
        cols = {r[1] for r in c.execute("PRAGMA table_info(clips)")}
        if "edit" not in cols:  # migración: bases de datos creadas antes del editor
            c.execute("ALTER TABLE clips ADD COLUMN edit TEXT")


def _row(r: sqlite3.Row | None) -> dict | None:
    if r is None:
        return None
    d = dict(r)
    for k in JSON_FIELDS & d.keys():
        if d[k]:
            d[k] = json.loads(d[k])
    return d


def _enc(v):
    return json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v


def new_id() -> str:
    return uuid.uuid4().hex[:12]


def insert(table: str, data: dict) -> dict:
    data = {"created": time.time(), **data}
    cols = ",".join(data)
    q = ",".join("?" for _ in data)
    with _lock, conn() as c:
        c.execute(f"INSERT INTO {table} ({cols}) VALUES ({q})", [_enc(v) for v in data.values()])
    return data


def update(table: str, id_: str, **fields) -> None:
    if not fields:
        return
    sets = ",".join(f"{k}=?" for k in fields)
    with _lock, conn() as c:
        c.execute(f"UPDATE {table} SET {sets} WHERE id=?", [_enc(v) for v in fields.values()] + [id_])


def get(table: str, id_: str) -> dict | None:
    with conn() as c:
        return _row(c.execute(f"SELECT * FROM {table} WHERE id=?", (id_,)).fetchone())


def query(sql: str, params=()) -> list[dict]:
    with conn() as c:
        return [_row(r) for r in c.execute(sql, params).fetchall()]


def delete(table: str, id_: str) -> None:
    with _lock, conn() as c:
        c.execute(f"DELETE FROM {table} WHERE id=?", (id_,))
