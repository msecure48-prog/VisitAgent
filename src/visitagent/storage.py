"""Local, offline-first storage for VisitAgent."""

from __future__ import annotations

import sqlite3
from pathlib import Path


SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS programs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    program_code TEXT NOT NULL,
    visitor_unit TEXT NOT NULL DEFAULT '',
    visited_unit TEXT NOT NULL DEFAULT '',
    start_date TEXT NOT NULL DEFAULT '',
    end_date TEXT NOT NULL DEFAULT '',
    program_type TEXT NOT NULL DEFAULT '',
    inspection_type TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'پیش‌نویس',
    current_step TEXT NOT NULL DEFAULT 'details',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_programs_code ON programs(program_code);
CREATE INDEX IF NOT EXISTS idx_programs_dates ON programs(start_date, end_date);
CREATE TABLE IF NOT EXISTS personnel (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    program_id INTEGER NOT NULL REFERENCES programs(id) ON DELETE CASCADE,
    personnel_code TEXT NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('group', 'commendation', 'discipline'))
);
CREATE TABLE IF NOT EXISTS source_files (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    program_id INTEGER NOT NULL REFERENCES programs(id) ON DELETE CASCADE,
    original_name TEXT NOT NULL,
    stored_path TEXT NOT NULL,
    category TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    added_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS step_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    program_id INTEGER NOT NULL REFERENCES programs(id) ON DELETE CASCADE,
    step_key TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    details TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(program_id, step_key)
);
"""


class LocalStore:
    """Owns the local SQLite database and creates its schema safely."""

    def __init__(self, database_path: str | Path) -> None:
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    def connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def initialize(self) -> None:
        with self.connect() as connection:
            connection.executescript(SCHEMA)

    def create_program(self, program_code: str, **fields: str) -> int:
        """Create a local program record and return its database ID."""
        code = program_code.strip()
        if not code:
            raise ValueError("program_code cannot be empty")
        allowed = {
            "visitor_unit", "visited_unit", "start_date", "end_date",
            "program_type", "inspection_type",
        }
        values = {key: value.strip() for key, value in fields.items() if key in allowed}
        columns = ["program_code", *values]
        placeholders = ", ".join("?" for _ in columns)
        sql = f"INSERT INTO programs ({', '.join(columns)}) VALUES ({placeholders})"
        with self.connect() as connection:
            cursor = connection.execute(sql, [code, *values.values()])
            return int(cursor.lastrowid)

    def list_programs(self) -> list[sqlite3.Row]:
        """Return saved programs, newest first."""
        with self.connect() as connection:
            return connection.execute(
                """SELECT id, program_code, visitor_unit, visited_unit, start_date,
                          end_date, program_type, inspection_type, status, current_step
                   FROM programs ORDER BY id DESC"""
            ).fetchall()
