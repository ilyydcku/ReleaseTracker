"""SQLite schema and connections."""
import sqlite3
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS versions (
 id INTEGER PRIMARY KEY CHECK(id > 0),
 name TEXT NOT NULL UNIQUE CHECK(length(trim(name)) > 0),
 description TEXT NOT NULL DEFAULT '',
 created_at TEXT NOT NULL,
 planned_release_date TEXT
);
CREATE TABLE IF NOT EXISTS bugs (
 id INTEGER PRIMARY KEY CHECK(id > 0),
 version_id INTEGER NOT NULL REFERENCES versions(id) ON DELETE RESTRICT,
 title TEXT NOT NULL CHECK(length(trim(title)) > 0),
 description TEXT NOT NULL CHECK(length(trim(description)) > 0),
 severity TEXT NOT NULL CHECK(severity IN ('blocker','critical','major','minor')),
 status TEXT NOT NULL CHECK(status IN ('open','in_progress','fixed','closed')),
 category TEXT NOT NULL DEFAULT '' CHECK(category IN ('','ui','auth','performance','data','functional')),
 created_at TEXT NOT NULL,
 closed_at TEXT,
 CHECK((status='closed' AND closed_at IS NOT NULL) OR (status<>'closed' AND closed_at IS NULL))
);
CREATE INDEX IF NOT EXISTS bugs_version_status ON bugs(version_id,severity,status);
"""

class Database:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as conn:
            conn.executescript(SCHEMA)

    @contextmanager
    def connect(self):
        conn = sqlite3.connect(self.path, timeout=5)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            with conn:
                yield conn
        finally:
            conn.close()
