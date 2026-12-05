"""Local, offline-first storage for VisitAgent."""

from __future__ import annotations

import sqlite3
from pathlib import Path


WORKFLOW_STEPS = (
    ("organization", "سازماندهی"),
    ("group", "گروه"),
    ("review", "بازبینه"),
    ("agreements", "توافقات"),
    ("commendations", "تشویقات"),
    ("discipline", "تنبیهات"),
    ("report", "گزارش"),
)
STEP_STATUSES = {"pending", "in_progress", "completed", "failed", "skipped"}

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
    prediction_count INTEGER NOT NULL DEFAULT 1 CHECK(prediction_count >= 1),
    status TEXT NOT NULL DEFAULT 'پیش‌نویس',
    current_step TEXT NOT NULL DEFAULT 'organization',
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
CREATE UNIQUE INDEX IF NOT EXISTS idx_personnel_unique
    ON personnel(program_id, personnel_code, role);
CREATE TABLE IF NOT EXISTS source_files (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    program_id INTEGER NOT NULL REFERENCES programs(id) ON DELETE CASCADE,
    original_name TEXT NOT NULL,
    stored_path TEXT NOT NULL,
    category TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    added_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS program_step_preferences (
    program_id INTEGER NOT NULL REFERENCES programs(id) ON DELETE CASCADE,
    step_key TEXT NOT NULL,
    enabled INTEGER NOT NULL CHECK(enabled IN (0, 1)),
    PRIMARY KEY(program_id, step_key)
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
CREATE TABLE IF NOT EXISTS organization_details (
    program_id INTEGER PRIMARY KEY REFERENCES programs(id) ON DELETE CASCADE,
    travel_mode TEXT NOT NULL DEFAULT 'زمینی',
    supervision_days REAL NOT NULL DEFAULT 0,
    distance_km REAL,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS review_targets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    program_id INTEGER NOT NULL REFERENCES programs(id) ON DELETE CASCADE,
    target_code TEXT NOT NULL,
    review_date TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS review_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    target_id INTEGER NOT NULL REFERENCES review_targets(id) ON DELETE CASCADE,
    item_text TEXT NOT NULL,
    score REAL NOT NULL CHECK(score >= 0 AND score <= 100),
    execution_quality REAL NOT NULL CHECK(execution_quality >= 0 AND execution_quality <= 4),
    own_rank TEXT NOT NULL DEFAULT '',
    superior_rank TEXT NOT NULL DEFAULT '',
    notes TEXT NOT NULL DEFAULT '',
    item_order INTEGER NOT NULL DEFAULT 0,
    enabled INTEGER NOT NULL DEFAULT 1 CHECK(enabled IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_review_targets_program ON review_targets(program_id);
CREATE INDEX IF NOT EXISTS idx_review_items_target ON review_items(target_id, item_order);
CREATE TABLE IF NOT EXISTS agreements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    program_id INTEGER NOT NULL REFERENCES programs(id) ON DELETE CASCADE,
    description TEXT NOT NULL,
    follow_up INTEGER NOT NULL DEFAULT 0 CHECK(follow_up IN (0, 1)),
    item_order INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_agreements_program ON agreements(program_id, item_order);
CREATE TABLE IF NOT EXISTS personnel_actions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    program_id INTEGER NOT NULL REFERENCES programs(id) ON DELETE CASCADE,
    action_type TEXT NOT NULL CHECK(action_type IN ('commendation', 'discipline')),
    personnel_code TEXT NOT NULL,
    article_number INTEGER NOT NULL,
    issuer TEXT NOT NULL DEFAULT 'فرمانده',
    reason TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK(
        (action_type = 'commendation' AND article_number = 113)
        OR (action_type = 'discipline' AND article_number = 116)
    )
);
CREATE INDEX IF NOT EXISTS idx_personnel_actions_program
    ON personnel_actions(program_id, action_type, id);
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
            review_columns = {
                row["name"] for row in connection.execute("PRAGMA table_info(review_items)")
            }
            if "enabled" not in review_columns:
                connection.execute(
                    "ALTER TABLE review_items ADD COLUMN enabled INTEGER NOT NULL DEFAULT 1"
                )
            target_columns = {
                row["name"] for row in connection.execute("PRAGMA table_info(review_targets)")
            }
            if "source_path" not in target_columns:
                connection.execute("ALTER TABLE review_targets ADD COLUMN source_path TEXT NOT NULL DEFAULT ''")
            program_columns = {
                row["name"] for row in connection.execute("PRAGMA table_info(programs)")
            }
            if "prediction_count" not in program_columns:
                connection.execute(
                    "ALTER TABLE programs ADD COLUMN prediction_count INTEGER NOT NULL DEFAULT 1"
                )
            # Existing local program records receive the agreed default selection.
            connection.execute(
                """INSERT OR IGNORE INTO program_step_preferences
                   (program_id, step_key, enabled)
                   SELECT p.id, s.step_key,
                          CASE WHEN s.step_key IN ('commendations', 'discipline')
                               THEN 0 ELSE 1 END
                   FROM programs p CROSS JOIN step_runs s
                   WHERE s.program_id = p.id"""
            )

    def create_program(
        self, program_code: str,
        step_preferences: dict[str, bool] | None = None,
        **fields: str,
    ) -> int:
        """Create a program and its seven resumable workflow steps."""
        code = program_code.strip()
        if not code:
            raise ValueError("program_code cannot be empty")
        allowed = {
            "visitor_unit", "visited_unit", "start_date", "end_date",
            "program_type", "inspection_type", "prediction_count",
        }
        values = {
            key: (int(value) if key == "prediction_count" else str(value).strip())
            for key, value in fields.items() if key in allowed
        }
        if "prediction_count" in values and values["prediction_count"] < 1:
            raise ValueError("prediction_count must be at least 1.")
        columns = ["program_code", *values]
        placeholders = ", ".join("?" for _ in columns)
        sql = f"INSERT INTO programs ({', '.join(columns)}) VALUES ({placeholders})"
        preferences = {
            key: bool((step_preferences or {}).get(
                key, True
            ))
            for key, _ in WORKFLOW_STEPS
        }
        if step_preferences:
            unknown = set(step_preferences) - {key for key, _ in WORKFLOW_STEPS}
            if unknown:
                raise ValueError(f"Unknown workflow step preferences: {sorted(unknown)}")
            if any(not isinstance(value, bool) for value in step_preferences.values()):
                raise ValueError("Step preferences must contain boolean values.")
        with self.connect() as connection:
            cursor = connection.execute(sql, [code, *values.values()])
            program_id = int(cursor.lastrowid)
            connection.executemany(
                "INSERT INTO program_step_preferences (program_id, step_key, enabled) VALUES (?, ?, ?)",
                [(program_id, key, int(enabled)) for key, enabled in preferences.items()],
            )
            connection.executemany(
                "INSERT INTO step_runs (program_id, step_key, status, details) VALUES (?, ?, ?, ?)",
                [
                    (
                        program_id, key,
                        "skipped" if not preferences[key] else "pending",
                        "غیرفعال توسط کاربر" if not preferences[key] else "",
                    )
                    for key, _ in WORKFLOW_STEPS
                ],
            )
            return program_id

    def get_step_preferences(self, program_id: int) -> dict[str, bool]:
        """Return per-program enabled/disabled workflow sections."""
        with self.connect() as connection:
            rows = connection.execute(
                "SELECT step_key, enabled FROM program_step_preferences WHERE program_id = ?",
                (program_id,),
            ).fetchall()
        found = {row["step_key"]: bool(row["enabled"]) for row in rows}
        return {
            key: found.get(key, True)
            for key, _ in WORKFLOW_STEPS
        }

    def set_step_preferences(self, program_id: int, preferences: dict[str, bool]) -> None:
        """Persist selections and synchronize disabled steps to skipped."""
        valid_keys = {key for key, _ in WORKFLOW_STEPS}
        if set(preferences) - valid_keys:
            raise ValueError("Unknown workflow step preference.")
        if any(not isinstance(value, bool) for value in preferences.values()):
            raise ValueError("Step preferences must contain boolean values.")
        with self.connect() as connection:
            program = connection.execute(
                "SELECT program_type FROM programs WHERE id = ?", (program_id,)
            ).fetchone()
            if program is None:
                raise ValueError("Program was not found.")
            for key, _ in WORKFLOW_STEPS:
                enabled = preferences.get(
                    key, True
                )
                connection.execute(
                    """INSERT INTO program_step_preferences (program_id, step_key, enabled)
                       VALUES (?, ?, ?) ON CONFLICT(program_id, step_key)
                       DO UPDATE SET enabled = excluded.enabled""",
                    (program_id, key, int(enabled)),
                )
                current = connection.execute(
                    "SELECT status, details FROM step_runs WHERE program_id = ? AND step_key = ?",
                    (program_id, key),
                ).fetchone()
                if not enabled:
                    connection.execute(
                        """UPDATE step_runs SET status = 'skipped',
                           details = 'غیرفعال توسط کاربر', updated_at = CURRENT_TIMESTAMP
                           WHERE program_id = ? AND step_key = ?""",
                        (program_id, key),
                    )
                elif current and current["status"] == "skipped" and current["details"] in {
                    "غیرفعال توسط کاربر", "برای برنامه بازدید نیاز نیست"
                }:
                    new_status = "pending"
                    new_details = ""
                    connection.execute(
                        """UPDATE step_runs SET status = ?, details = ?, updated_at = CURRENT_TIMESTAMP
                           WHERE program_id = ? AND step_key = ?""",
                        (new_status, new_details, program_id, key),
                    )



    def search_program_reports(self, filters: dict[str, str] | None = None) -> list[sqlite3.Row]:
        """Search programs using combined filters and derived workflow completion state."""
        values = filters or {}
        date_from = values.get("date_from", "").strip()
        date_to = values.get("date_to", "").strip()
        date_pattern = __import__("re").compile(r"^\d{4}/\d{2}/\d{2}$")
        for label, date_value in (("date_from", date_from), ("date_to", date_to)):
            if date_value and not date_pattern.fullmatch(date_value):
                raise ValueError(f"{label} must use YYYY/MM/DD format.")
        if date_from and date_to and date_from > date_to:
            raise ValueError("date_from cannot be after date_to.")

        sql = """
            WITH program_report AS (
                SELECT p.id, p.program_code, p.visitor_unit, p.visited_unit,
                       p.start_date, p.end_date, p.program_type, p.inspection_type,
                       p.status AS saved_status, p.current_step,
                       CASE
                         WHEN EXISTS (
                           SELECT 1 FROM step_runs s
                           WHERE s.program_id = p.id AND s.status = 'failed'
                         ) THEN 'خطادار'
                         WHEN NOT EXISTS (
                           SELECT 1 FROM step_runs s
                           WHERE s.program_id = p.id
                             AND s.status NOT IN ('completed', 'skipped')
                         ) THEN 'تکمیل‌شده'
                         ELSE 'ناقص'
                       END AS completion_status,
                       (SELECT group_concat(personnel_code, '، ') FROM personnel pe
                        WHERE pe.program_id = p.id AND pe.role = 'group') AS group_personnel,
                       (SELECT group_concat(personnel_code, '، ') FROM personnel_actions pa
                        WHERE pa.program_id = p.id AND pa.action_type = 'commendation') AS commendation_personnel,
                       (SELECT group_concat(personnel_code, '، ') FROM personnel_actions pa
                        WHERE pa.program_id = p.id AND pa.action_type = 'discipline') AS discipline_personnel
                FROM programs p
            )
            SELECT * FROM program_report WHERE 1 = 1
        """
        clauses: list[str] = []
        params: list[str] = []
        text_filters = {
            "program_code": "program_code",
            "visitor_unit": "visitor_unit",
            "visited_unit": "visited_unit",
            "inspection_type": "inspection_type",
        }
        for key, column in text_filters.items():
            value = values.get(key, "").strip()
            if value:
                clauses.append(f"{column} LIKE ?")
                params.append(f"%{value}%")
        program_type = values.get("program_type", "").strip()
        if program_type:
            clauses.append("program_type = ?")
            params.append(program_type)
        completion_status = values.get("completion_status", "").strip()
        if completion_status:
            if completion_status not in {"تکمیل‌شده", "ناقص", "خطادار"}:
                raise ValueError("Invalid completion status filter.")
            clauses.append("completion_status = ?")
            params.append(completion_status)
        if date_from:
            clauses.append("end_date >= ?")
            params.append(date_from)
        if date_to:
            clauses.append("start_date <= ?")
            params.append(date_to)
        for key, role, table in (
            ("group_personnel", "group", "personnel"),
            ("commendation_personnel", "commendation", "personnel_actions"),
            ("discipline_personnel", "discipline", "personnel_actions"),
        ):
            value = values.get(key, "").strip()
            if value:
                if table == "personnel":
                    clauses.append(
                        "EXISTS (SELECT 1 FROM personnel f WHERE f.program_id = program_report.id "
                        "AND f.role = ? AND f.personnel_code LIKE ?)"
                    )
                else:
                    clauses.append(
                        "EXISTS (SELECT 1 FROM personnel_actions f WHERE f.program_id = program_report.id "
                        "AND f.action_type = ? AND f.personnel_code LIKE ?)"
                    )
                params.extend((role, f"%{value}%"))
        if clauses:
            sql += " AND " + " AND ".join(clauses)
        sql += " ORDER BY start_date DESC, id DESC"
        with self.connect() as connection:
            return connection.execute(sql, params).fetchall()

    def list_programs(self) -> list[sqlite3.Row]:
        """Return saved programs, newest first."""
        with self.connect() as connection:
            return connection.execute(
                """SELECT id, program_code, visitor_unit, visited_unit, start_date,
                          end_date, program_type, inspection_type, prediction_count,
                          status, current_step
                   FROM programs ORDER BY id DESC"""
            ).fetchall()

    def delete_program(self, program_id: int) -> bool:
        """Delete one program; SQLite cascades its workflow data and related rows."""
        with self.connect() as connection:
            cursor = connection.execute(
                "DELETE FROM programs WHERE id = ?", (program_id,)
            )
            return cursor.rowcount > 0

    def get_program(self, program_id: int) -> sqlite3.Row | None:
        with self.connect() as connection:
            return connection.execute(
                "SELECT * FROM programs WHERE id = ?", (program_id,)
            ).fetchone()

    def list_steps(self, program_id: int) -> list[sqlite3.Row]:
        """Return workflow steps in their defined order."""
        with self.connect() as connection:
            return connection.execute(
                """SELECT step_key, status, details, updated_at FROM step_runs
                   WHERE program_id = ? ORDER BY id""",
                (program_id,),
            ).fetchall()

    def update_step(
        self, program_id: int, step_key: str, status: str, details: str = ""
    ) -> None:
        """Persist a step result; completed steps are not rerun implicitly."""
        valid_keys = {key for key, _ in WORKFLOW_STEPS}
        if step_key not in valid_keys:
            raise ValueError(f"Unknown workflow step: {step_key}")
        if status not in STEP_STATUSES:
            raise ValueError(f"Invalid step status: {status}")
        if step_key == "report" and status == "completed":
            raise ValueError(
                "The report step cannot be marked completed until the original file "
                "is uploaded to the intranet portal and successful registration is verified."
            )
        if not self.get_step_preferences(program_id).get(step_key, True):
            raise ValueError("This workflow section is disabled for this program.")
        if status == "completed" and step_key == "organization":
            with self.connect() as connection:
                saved = connection.execute(
                    "SELECT 1 FROM organization_details WHERE program_id = ?",
                    (program_id,),
                ).fetchone()
            if saved is None:
                raise ValueError(
                    "The organization step requires saved organization details."
                )
        if status == "completed" and step_key == "group":
            with self.connect() as connection:
                count = connection.execute(
                    "SELECT COUNT(*) FROM personnel WHERE program_id = ? AND role = 'group'",
                    (program_id,),
                ).fetchone()[0]
            if count == 0:
                raise ValueError(
                    "The group step requires at least one saved group member."
                )
        if status == "completed" and step_key == "review":
            with self.connect() as connection:
                program_exists = connection.execute(
                    "SELECT 1 FROM programs WHERE id = ?", (program_id,)
                ).fetchone()
                if program_exists is None:
                    raise ValueError("Program was not found.")
                review_targets = connection.execute(
                    """SELECT target.id, COUNT(item.id) AS item_count
                       FROM review_targets AS target
                       LEFT JOIN review_items AS item ON item.target_id = target.id
                       WHERE target.program_id = ?
                       GROUP BY target.id""",
                    (program_id,),
                ).fetchall()
                if not review_targets or any(int(row["item_count"]) < 5 for row in review_targets):
                    raise ValueError(
                        "The review step requires every saved review target to contain at least five checklist items."
                    )
        with self.connect() as connection:
            cursor = connection.execute(
                """UPDATE step_runs
                   SET status = ?, details = ?, updated_at = CURRENT_TIMESTAMP
                   WHERE program_id = ? AND step_key = ?""",
                (status, details, program_id, step_key),
            )
            if cursor.rowcount == 0:
                raise ValueError("Program or workflow step was not found.")
            connection.execute(
                """UPDATE programs SET current_step = ?, updated_at = CURRENT_TIMESTAMP
                   WHERE id = ?""",
                (step_key, program_id),
            )

    def save_organization(
        self, program_id: int, travel_mode: str = "زمینی",
        supervision_days: float = 0, distance_km: float | None = None,
    ) -> None:
        """Save the organization section without contacting the office portal."""
        if travel_mode not in {"زمینی", "هوایی"}:
            raise ValueError("travel_mode must be زمینی or هوایی")
        if supervision_days < 0:
            raise ValueError("supervision_days cannot be negative")
        if distance_km is not None and distance_km < 0:
            raise ValueError("distance_km cannot be negative")
        with self.connect() as connection:
            exists = connection.execute(
                "SELECT 1 FROM programs WHERE id = ?", (program_id,)
            ).fetchone()
            if exists is None:
                raise ValueError("Program was not found.")
            connection.execute(
                """INSERT INTO organization_details
                   (program_id, travel_mode, supervision_days, distance_km)
                   VALUES (?, ?, ?, ?)
                   ON CONFLICT(program_id) DO UPDATE SET
                     travel_mode = excluded.travel_mode,
                     supervision_days = excluded.supervision_days,
                     distance_km = excluded.distance_km,
                     updated_at = CURRENT_TIMESTAMP""",
                (program_id, travel_mode, supervision_days, distance_km),
            )

    def get_organization(self, program_id: int) -> sqlite3.Row | None:
        with self.connect() as connection:
            return connection.execute(
                "SELECT * FROM organization_details WHERE program_id = ?",
                (program_id,),
            ).fetchone()

    def clear_workflow_stage_data(self, program_id: int, stage_key: str) -> None:
        """Delete only the locally entered data owned by one workflow tab."""
        allowed_stages = {"stage_one", "stage_two", "stage_three"}
        if stage_key not in allowed_stages:
            raise ValueError(f"Unknown workflow stage: {stage_key}")

        with self.connect() as connection:
            exists = connection.execute(
                "SELECT 1 FROM programs WHERE id = ?", (program_id,)
            ).fetchone()
            if exists is None:
                raise ValueError("Program was not found.")

            if stage_key == "stage_one":
                connection.execute(
                    "DELETE FROM organization_details WHERE program_id = ?",
                    (program_id,),
                )
                connection.execute(
                    "DELETE FROM personnel WHERE program_id = ? AND role = 'group'",
                    (program_id,),
                )
                connection.execute(
                    "DELETE FROM personnel_actions WHERE program_id = ?",
                    (program_id,),
                )
                connection.execute(
                    "DELETE FROM agreements WHERE program_id = ?",
                    (program_id,),
                )
                reset_keys = (
                    "organization", "group", "agreements",
                    "commendations", "discipline",
                )
            elif stage_key == "stage_two":
                connection.execute(
                    """DELETE FROM review_targets WHERE program_id = ?""",
                    (program_id,),
                )
                reset_keys = ("review",)
            else:
                # The final-stage progress display is transient UI state. It is
                # reset by the controller without touching data from earlier tabs.
                reset_keys = ()

            for key in reset_keys:
                details = (
                    "__VISITAGENT_STAGE_CLEARED__"
                    if stage_key == "stage_one" and key == "agreements"
                    else ""
                )
                connection.execute(
                    """UPDATE step_runs
                       SET status = 'pending', details = ?,
                           updated_at = CURRENT_TIMESTAMP
                       WHERE program_id = ? AND step_key = ?""",
                    (details, program_id, key),
                )

            if reset_keys:
                connection.execute(
                    """UPDATE programs SET current_step = ?, updated_at = CURRENT_TIMESTAMP
                       WHERE id = ?""",
                    (reset_keys[0], program_id),
                )

    def add_review_target(
        self, program_id: int, target_code: str, review_date: str
    ) -> int:
        code = target_code.strip()
        if not code:
            raise ValueError("target_code cannot be empty")
        with self.connect() as connection:
            program = connection.execute(
                "SELECT id FROM programs WHERE id = ?", (program_id,)
            ).fetchone()
            if program is None:
                raise ValueError("Program was not found.")
            date_value = str(review_date).strip()
            if not date_value:
                raise ValueError("Review date cannot be empty.")
            cursor = connection.execute(
                """INSERT INTO review_targets (program_id, target_code, review_date)
                   VALUES (?, ?, ?)""",
                (program_id, code, date_value),
            )
            return int(cursor.lastrowid)

    def list_review_targets(self, program_id: int) -> list[sqlite3.Row]:
        with self.connect() as connection:
            return connection.execute(
                """SELECT target.id, target.target_code, target.review_date,
                          target.source_path, COUNT(item.id) AS item_count
                   FROM review_targets AS target
                   LEFT JOIN review_items AS item ON item.target_id = target.id
                   WHERE target.program_id = ?
                   GROUP BY target.id
                   ORDER BY target.id""",
                (program_id,),
            ).fetchall()

    def get_review_target(self, target_id: int) -> sqlite3.Row | None:
        with self.connect() as connection:
            return connection.execute(
                """SELECT id, program_id, target_code, review_date, source_path
                   FROM review_targets WHERE id = ?""",
                (target_id,),
            ).fetchone()

    def set_review_target_source(self, target_id: int, source_path: str) -> None:
        path_value = source_path.strip()
        if not path_value:
            raise ValueError("Review source path cannot be empty.")
        with self.connect() as connection:
            cursor = connection.execute(
                "UPDATE review_targets SET source_path = ? WHERE id = ?",
                (path_value, target_id),
            )
            if cursor.rowcount == 0:
                raise ValueError("Review target was not found.")

    def add_review_item(
        self, target_id: int, item_text: str, score: float,
        execution_quality: float, own_rank: str = "",
        superior_rank: str = "", notes: str = "", item_order: int = 0,
    ) -> int:
        text_value = item_text.strip()
        if not text_value:
            raise ValueError("Review item text cannot be empty.")
        if not 0 <= score <= 100:
            raise ValueError("score must be between 0 and 100.")
        if not 0 <= execution_quality <= 4:
            raise ValueError("execution_quality must be between 0 and 4.")
        if item_order < 0:
            raise ValueError("item_order cannot be negative.")
        with self.connect() as connection:
            exists = connection.execute(
                "SELECT 1 FROM review_targets WHERE id = ?", (target_id,)
            ).fetchone()
            if exists is None:
                raise ValueError("Review target was not found.")
            cursor = connection.execute(
                """INSERT INTO review_items
                   (target_id, item_text, score, execution_quality, own_rank,
                    superior_rank, notes, item_order)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (target_id, text_value, score, execution_quality,
                 own_rank.strip(), superior_rank.strip(), notes.strip(), item_order),
            )
            return int(cursor.lastrowid)

    def replace_review_items(self, target_id: int, items: list[dict]) -> int:
        """Atomically replace checklist rows belonging to one review target."""
        if not items:
            raise ValueError("At least one review item is required.")
        prepared = []
        for order, item in enumerate(items, start=1):
            text_value = str(item.get("item_text", "")).strip()
            score = float(item.get("score", 0))
            quality = float(item.get("execution_quality", 0))
            if not text_value:
                raise ValueError("Review item text cannot be empty.")
            if not 0 <= score <= 100:
                raise ValueError("score must be between 0 and 100.")
            if not 0 <= quality <= 4:
                raise ValueError("execution_quality must be between 0 and 4.")
            prepared.append((
                target_id, text_value, score, quality,
                str(item.get("own_rank", "")).strip(),
                str(item.get("superior_rank", "")).strip(),
                str(item.get("notes", "")).strip(), order,
            ))
        with self.connect() as connection:
            exists = connection.execute(
                "SELECT 1 FROM review_targets WHERE id = ?", (target_id,)
            ).fetchone()
            if exists is None:
                raise ValueError("Review target was not found.")
            connection.execute("DELETE FROM review_items WHERE target_id = ?", (target_id,))
            connection.executemany(
                """INSERT INTO review_items
                   (target_id, item_text, score, execution_quality, own_rank,
                    superior_rank, notes, item_order)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                prepared,
            )
        return len(prepared)

    def list_review_items(self, target_id: int) -> list[sqlite3.Row]:
        with self.connect() as connection:
            return connection.execute(
                """SELECT id, item_text, score, execution_quality, own_rank,
                          superior_rank, notes, item_order, enabled
                   FROM review_items WHERE target_id = ?
                   ORDER BY item_order, id""",
                (target_id,),
            ).fetchall()

    def update_review_item(
        self, item_id: int, item_text: str, score: float,
        execution_quality: float, own_rank: str = "",
        superior_rank: str = "", notes: str = "",
    ) -> None:
        text_value = item_text.strip()
        if not text_value:
            raise ValueError("Review item text cannot be empty.")
        if not 0 <= score <= 100:
            raise ValueError("score must be between 0 and 100.")
        if not 0 <= execution_quality <= 4:
            raise ValueError("execution_quality must be between 0 and 4.")
        with self.connect() as connection:
            cursor = connection.execute(
                """UPDATE review_items
                   SET item_text = ?, score = ?, execution_quality = ?,
                       own_rank = ?, superior_rank = ?, notes = ?
                   WHERE id = ?""",
                (text_value, score, execution_quality, own_rank.strip(),
                 superior_rank.strip(), notes.strip(), item_id),
            )
            if cursor.rowcount == 0:
                raise ValueError("Review item was not found.")

    def set_review_item_enabled(self, item_id: int, enabled: bool) -> None:
        """Enable or disable a review row without changing its original position."""
        with self.connect() as connection:
            cursor = connection.execute(
                "UPDATE review_items SET enabled = ? WHERE id = ?",
                (int(enabled), item_id),
            )
            if cursor.rowcount == 0:
                raise ValueError("Review item was not found.")

    def delete_review_item(self, item_id: int) -> None:
        with self.connect() as connection:
            cursor = connection.execute(
                "DELETE FROM review_items WHERE id = ?", (item_id,)
            )
            if cursor.rowcount == 0:
                raise ValueError("Review item was not found.")

    def add_agreement(
        self, program_id: int, description: str,
        follow_up: bool = False, item_order: int = 0,
    ) -> int:
        text_value = description.strip()
        if not text_value:
            raise ValueError("Agreement description cannot be empty.")
        if item_order < 0:
            raise ValueError("item_order cannot be negative.")
        with self.connect() as connection:
            exists = connection.execute(
                "SELECT 1 FROM programs WHERE id = ?", (program_id,)
            ).fetchone()
            if exists is None:
                raise ValueError("Program was not found.")
            cursor = connection.execute(
                """INSERT INTO agreements
                   (program_id, description, follow_up, item_order)
                   VALUES (?, ?, ?, ?)""",
                (program_id, text_value, int(bool(follow_up)), item_order),
            )
            return int(cursor.lastrowid)

    def add_agreements(
        self, program_id: int, descriptions: list[str]
    ) -> int:
        values = [description.strip() for description in descriptions]
        if not values or any(not value for value in values):
            raise ValueError("Agreement descriptions must not be empty.")
        with self.connect() as connection:
            exists = connection.execute(
                "SELECT 1 FROM programs WHERE id = ?", (program_id,)
            ).fetchone()
            if exists is None:
                raise ValueError("Program was not found.")
            current_count = connection.execute(
                "SELECT COUNT(*) FROM agreements WHERE program_id = ?",
                (program_id,),
            ).fetchone()[0]
            connection.executemany(
                """INSERT INTO agreements
                   (program_id, description, follow_up, item_order)
                   VALUES (?, ?, 0, ?)""",
                [
                    (program_id, description, current_count + index)
                    for index, description in enumerate(values, start=1)
                ],
            )
            return len(values)

    def list_agreements(self, program_id: int) -> list[sqlite3.Row]:
        with self.connect() as connection:
            return connection.execute(
                """SELECT id, description, follow_up, item_order
                   FROM agreements WHERE program_id = ?
                   ORDER BY item_order, id""",
                (program_id,),
            ).fetchall()

    def update_agreement(
        self, agreement_id: int, description: str, follow_up: bool
    ) -> None:
        text_value = description.strip()
        if not text_value:
            raise ValueError("Agreement description cannot be empty.")
        with self.connect() as connection:
            cursor = connection.execute(
                """UPDATE agreements SET description = ?, follow_up = ?,
                   updated_at = CURRENT_TIMESTAMP WHERE id = ?""",
                (text_value, int(bool(follow_up)), agreement_id),
            )
            if cursor.rowcount == 0:
                raise ValueError("Agreement was not found.")

    def delete_agreement(self, agreement_id: int) -> bool:
        with self.connect() as connection:
            cursor = connection.execute(
                "DELETE FROM agreements WHERE id = ?", (agreement_id,)
            )
            return cursor.rowcount > 0

    def add_source_file(
        self, program_id: int, original_name: str, stored_path: str,
        category: str, sha256: str,
    ) -> int:
        name = original_name.strip()
        path_value = stored_path.strip()
        category_value = category.strip()
        digest = sha256.strip().lower()
        if not name or not path_value or not category_value:
            raise ValueError("Source file name, path, and category are required.")
        if len(digest) != 64 or any(ch not in "0123456789abcdef" for ch in digest):
            raise ValueError("A valid SHA-256 digest is required.")
        with self.connect() as connection:
            exists = connection.execute(
                "SELECT 1 FROM programs WHERE id = ?", (program_id,)
            ).fetchone()
            if exists is None:
                raise ValueError("Program was not found.")
            existing = connection.execute(
                """SELECT id FROM source_files
                   WHERE program_id = ? AND category = ? AND sha256 = ?""",
                (program_id, category_value, digest),
            ).fetchone()
            if existing is not None:
                return int(existing["id"])
            cursor = connection.execute(
                """INSERT INTO source_files
                   (program_id, original_name, stored_path, category, sha256)
                   VALUES (?, ?, ?, ?, ?)""",
                (program_id, name, path_value, category_value, digest),
            )
            return int(cursor.lastrowid)

    def list_source_files(
        self, program_id: int, category: str | None = None
    ) -> list[sqlite3.Row]:
        with self.connect() as connection:
            if category is None:
                rows = connection.execute(
                    """SELECT id, original_name, stored_path, category, sha256, added_at
                       FROM source_files WHERE program_id = ? ORDER BY id""",
                    (program_id,),
                ).fetchall()
            else:
                rows = connection.execute(
                    """SELECT id, original_name, stored_path, category, sha256, added_at
                       FROM source_files WHERE program_id = ? AND category = ?
                       ORDER BY id""",
                    (program_id, category),
                ).fetchall()
            return rows

    def delete_source_file(self, file_id: int) -> bool:
        with self.connect() as connection:
            cursor = connection.execute(
                "DELETE FROM source_files WHERE id = ?", (file_id,)
            )
            return cursor.rowcount > 0

    def add_personnel_action(
        self, program_id: int, action_type: str, personnel_code: str,
        reason: str, issuer: str = "فرمانده",
    ) -> int:
        code = personnel_code.strip()
        reason_value = reason.strip()
        issuer_value = issuer.strip()
        if action_type not in {"commendation", "discipline"}:
            raise ValueError("Invalid personnel action type.")
        if not code:
            raise ValueError("Personnel code cannot be empty.")
        if not reason_value:
            raise ValueError("Reason cannot be empty.")
        if not issuer_value:
            raise ValueError("Issuer cannot be empty.")
        article = 113 if action_type == "commendation" else 116
        with self.connect() as connection:
            exists = connection.execute(
                "SELECT 1 FROM programs WHERE id = ?", (program_id,)
            ).fetchone()
            if exists is None:
                raise ValueError("Program was not found.")
            cursor = connection.execute(
                """INSERT INTO personnel_actions
                   (program_id, action_type, personnel_code, article_number, issuer, reason)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (program_id, action_type, code, article, issuer_value, reason_value),
            )
            return int(cursor.lastrowid)

    def list_personnel_actions(
        self, program_id: int, action_type: str
    ) -> list[sqlite3.Row]:
        if action_type not in {"commendation", "discipline"}:
            raise ValueError("Invalid personnel action type.")
        with self.connect() as connection:
            return connection.execute(
                """SELECT id, personnel_code, article_number, issuer, reason
                   FROM personnel_actions
                   WHERE program_id = ? AND action_type = ? ORDER BY id""",
                (program_id, action_type),
            ).fetchall()

    def update_personnel_action(
        self, action_id: int, personnel_code: str, reason: str,
        issuer: str = "فرمانده",
    ) -> None:
        code = personnel_code.strip()
        reason_value = reason.strip()
        issuer_value = issuer.strip()
        if not code or not reason_value or not issuer_value:
            raise ValueError("Personnel code, issuer, and reason are required.")
        with self.connect() as connection:
            cursor = connection.execute(
                """UPDATE personnel_actions
                   SET personnel_code = ?, reason = ?, issuer = ?,
                       updated_at = CURRENT_TIMESTAMP
                   WHERE id = ?""",
                (code, reason_value, issuer_value, action_id),
            )
            if cursor.rowcount == 0:
                raise ValueError("Personnel action was not found.")

    def delete_personnel_action(self, action_id: int) -> bool:
        with self.connect() as connection:
            cursor = connection.execute(
                "DELETE FROM personnel_actions WHERE id = ?", (action_id,)
            )
            return cursor.rowcount > 0

    def add_personnel(self, program_id: int, personnel_code: str, role: str = "group") -> bool:
        """Add a personnel code once per program and role; return whether it was new."""
        code = personnel_code.strip()
        if not code:
            raise ValueError("personnel_code cannot be empty")
        if role not in {"group", "commendation", "discipline"}:
            raise ValueError(f"Invalid personnel role: {role}")
        if role == "group" and (len(code) != 9 or not code.isdigit()):
            raise ValueError("شماره پرسنلی اعضای گروه باید دقیقاً ۹ رقم باشد.")
        with self.connect() as connection:
            cursor = connection.execute(
                """INSERT OR IGNORE INTO personnel (program_id, personnel_code, role)
                   VALUES (?, ?, ?)""",
                (program_id, code, role),
            )
            if cursor.rowcount == 0:
                exists = connection.execute(
                    "SELECT 1 FROM programs WHERE id = ?", (program_id,)
                ).fetchone()
                if exists is None:
                    raise ValueError("Program was not found.")
                return False
            return True

    def update_personnel(
        self, program_id: int, old_code: str, new_code: str, role: str = "group"
    ) -> None:
        old_value = old_code.strip()
        new_value = new_code.strip()
        if not old_value or not new_value:
            raise ValueError("Personnel codes cannot be empty.")
        if role not in {"group", "commendation", "discipline"}:
            raise ValueError(f"Invalid personnel role: {role}")
        with self.connect() as connection:
            try:
                cursor = connection.execute(
                    """UPDATE personnel SET personnel_code = ?
                       WHERE program_id = ? AND personnel_code = ? AND role = ?""",
                    (new_value, program_id, old_value, role),
                )
            except sqlite3.IntegrityError as exc:
                raise ValueError("This personnel code is already registered for this role.") from exc
            if cursor.rowcount == 0:
                raise ValueError("Personnel record was not found.")

    def delete_personnel(
        self, program_id: int, personnel_code: str, role: str = "group"
    ) -> bool:
        if role not in {"group", "commendation", "discipline"}:
            raise ValueError(f"Invalid personnel role: {role}")
        with self.connect() as connection:
            cursor = connection.execute(
                """DELETE FROM personnel
                   WHERE program_id = ? AND personnel_code = ? AND role = ?""",
                (program_id, personnel_code.strip(), role),
            )
            return cursor.rowcount > 0

    def list_personnel(self, program_id: int, role: str = "group") -> list[str]:
        if role not in {"group", "commendation", "discipline"}:
            raise ValueError(f"Invalid personnel role: {role}")
        with self.connect() as connection:
            rows = connection.execute(
                """SELECT personnel_code FROM personnel
                   WHERE program_id = ? AND role = ? ORDER BY id""",
                (program_id, role),
            ).fetchall()
            return [row["personnel_code"] for row in rows]
