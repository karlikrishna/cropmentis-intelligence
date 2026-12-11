from pathlib import Path
import sqlite3
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
DB_DIR = ROOT / "data" / "verification"
DB_PATH = DB_DIR / "cropmentis_verification.db"


def get_connection():
    DB_DIR.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_database():
    with get_connection() as connection:
        connection.executescript("""
            CREATE TABLE IF NOT EXISTS case_updates (
                case_id TEXT PRIMARY KEY,
                status TEXT NOT NULL DEFAULT 'Pending Review',
                officer_name TEXT,
                officer_remarks TEXT NOT NULL DEFAULT '',
                evidence_note TEXT NOT NULL DEFAULT '',
                field_verified INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS evidence (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                case_id TEXT NOT NULL,
                filename TEXT NOT NULL,
                stored_path TEXT NOT NULL,
                content_type TEXT,
                uploaded_by TEXT,
                uploaded_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS district_assignments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                case_id TEXT NOT NULL,
                officer_name TEXT NOT NULL,
                designation TEXT NOT NULL DEFAULT 'Field Officer',
                village TEXT NOT NULL DEFAULT 'Kaukuntla',
                mandal TEXT NOT NULL DEFAULT 'Devarkadara',
                assigned_by TEXT NOT NULL,
                assignment_status TEXT NOT NULL DEFAULT 'Assigned',
                assigned_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS audit_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                case_id TEXT NOT NULL,
                action TEXT NOT NULL,
                details TEXT,
                updated_by TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS field_inspections (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                case_id TEXT NOT NULL,
                officer_name TEXT NOT NULL,
                observed_crop TEXT NOT NULL,
                inspected_area_guntas REAL NOT NULL,
                inspection_date TEXT NOT NULL,
                latitude REAL NOT NULL,
                longitude REAL NOT NULL,
                location_accuracy_m REAL,
                remarks TEXT NOT NULL DEFAULT '',
                field_visit_confirmed INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );
        """)


def get_case_update(case_id):
    with get_connection() as connection:
        row = connection.execute(
            "SELECT * FROM case_updates WHERE case_id = ?",
            (case_id,)
        ).fetchone()
        return dict(row) if row else None


def save_case_update(
    case_id,
    status,
    officer_name,
    officer_remarks,
    evidence_note,
    field_verified
):
    now = datetime.now(timezone.utc).isoformat()

    with get_connection() as connection:
        connection.execute("""
            INSERT INTO case_updates (
                case_id, status, officer_name, officer_remarks,
                evidence_note, field_verified, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(case_id) DO UPDATE SET
                status = excluded.status,
                officer_name = excluded.officer_name,
                officer_remarks = excluded.officer_remarks,
                evidence_note = excluded.evidence_note,
                field_verified = excluded.field_verified,
                updated_at = excluded.updated_at
        """, (
            case_id, status, officer_name, officer_remarks,
            evidence_note, int(field_verified), now
        ))

        connection.execute("""
            INSERT INTO audit_history (
                case_id, action, details, updated_by, created_at
            ) VALUES (?, ?, ?, ?, ?)
        """, (
            case_id, "Case updated",
            f"Status: {status}; Field verified: {field_verified}",
            officer_name, now
        ))


def get_audit_history(case_id):
    with get_connection() as connection:
        rows = connection.execute("""
            SELECT * FROM audit_history
            WHERE case_id = ?
            ORDER BY id DESC
        """, (case_id,)).fetchall()
        return [dict(row) for row in rows]


def add_evidence(
    case_id, filename, stored_path, content_type, uploaded_by
):
    now = datetime.now(timezone.utc).isoformat()

    with get_connection() as connection:
        connection.execute("""
            INSERT INTO evidence (
                case_id, filename, stored_path,
                content_type, uploaded_by, uploaded_at
            ) VALUES (?, ?, ?, ?, ?, ?)
        """, (
            case_id, filename, stored_path,
            content_type, uploaded_by, now
        ))

        connection.execute("""
            INSERT INTO audit_history (
                case_id, action, details, updated_by, created_at
            ) VALUES (?, ?, ?, ?, ?)
        """, (
            case_id, "Evidence uploaded", filename, uploaded_by, now
        ))


def get_evidence(case_id):
    with get_connection() as connection:
        rows = connection.execute("""
            SELECT id, case_id, filename, content_type,
                   uploaded_by, uploaded_at
            FROM evidence
            WHERE case_id = ?
            ORDER BY id DESC
        """, (case_id,)).fetchall()
        return [dict(row) for row in rows]


def create_district_assignment(
    case_id, officer_name, designation, village, mandal, assigned_by
):
    now = datetime.now(timezone.utc).isoformat()

    with get_connection() as connection:
        cursor = connection.execute("""
            INSERT INTO district_assignments (
                case_id, officer_name, designation, village, mandal,
                assigned_by, assignment_status, assigned_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, 'Assigned', ?, ?)
        """, (
            case_id, officer_name, designation, village, mandal,
            assigned_by, now, now
        ))

        connection.execute("""
            INSERT INTO audit_history (
                case_id, action, details, updated_by, created_at
            ) VALUES (?, ?, ?, ?, ?)
        """, (
            case_id, "District assignment created",
            f"Assigned to {officer_name}; Village: {village}; Mandal: {mandal}",
            assigned_by, now
        ))
        return cursor.lastrowid


def get_district_assignments():
    with get_connection() as connection:
        rows = connection.execute("""
            SELECT * FROM district_assignments
            ORDER BY id DESC
        """).fetchall()
        return [dict(row) for row in rows]


def update_district_assignment(assignment_id, status, updated_by):
    allowed_statuses = {
        "Assigned", "In Progress", "Completed",
        "Reassigned", "Cancelled"
    }

    if status not in allowed_statuses:
        raise ValueError("Invalid assignment status")

    now = datetime.now(timezone.utc).isoformat()

    with get_connection() as connection:
        row = connection.execute(
            "SELECT * FROM district_assignments WHERE id = ?",
            (assignment_id,)
        ).fetchone()

        if not row:
            return None

        connection.execute("""
            UPDATE district_assignments
            SET assignment_status = ?, updated_at = ?
            WHERE id = ?
        """, (status, now, assignment_id))

        connection.execute("""
            INSERT INTO audit_history (
                case_id, action, details, updated_by, created_at
            ) VALUES (?, ?, ?, ?, ?)
        """, (
            row["case_id"],
            "District assignment status updated",
            f"Assignment #{assignment_id}: {row['assignment_status']} -> {status}",
            updated_by,
            now
        ))

        return dict(connection.execute(
            "SELECT * FROM district_assignments WHERE id = ?",
            (assignment_id,)
        ).fetchone())


def reassign_district_assignment(
    assignment_id, officer_name, designation, assigned_by
):
    now = datetime.now(timezone.utc).isoformat()

    with get_connection() as connection:
        old = connection.execute(
            "SELECT * FROM district_assignments WHERE id = ?",
            (assignment_id,)
        ).fetchone()

        if not old:
            return None

        if old["assignment_status"] in {"Completed", "Cancelled", "Reassigned"}:
            raise ValueError("This assignment cannot be reassigned")

        connection.execute("""
            UPDATE district_assignments
            SET assignment_status = 'Reassigned', updated_at = ?
            WHERE id = ?
        """, (now, assignment_id))

        cursor = connection.execute("""
            INSERT INTO district_assignments (
                case_id, officer_name, designation, village, mandal,
                assigned_by, assignment_status, assigned_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, 'Assigned', ?, ?)
        """, (
            old["case_id"], officer_name, designation,
            old["village"], old["mandal"], assigned_by, now, now
        ))

        connection.execute("""
            INSERT INTO audit_history (
                case_id, action, details, updated_by, created_at
            ) VALUES (?, ?, ?, ?, ?)
        """, (
            old["case_id"],
            "District assignment reassigned",
            f"Assignment #{assignment_id}: {old['officer_name']} -> {officer_name}; New assignment #{cursor.lastrowid}",
            assigned_by,
            now
        ))

        return cursor.lastrowid


def save_field_inspection(
    case_id,
    officer_name,
    observed_crop,
    inspected_area_guntas,
    inspection_date,
    latitude,
    longitude,
    location_accuracy_m,
    remarks,
    field_visit_confirmed,
):
    now = datetime.now(timezone.utc).isoformat()

    with get_connection() as connection:
        cursor = connection.execute("""
            INSERT INTO field_inspections (
                case_id, officer_name, observed_crop,
                inspected_area_guntas, inspection_date,
                latitude, longitude, location_accuracy_m,
                remarks, field_visit_confirmed, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            case_id, officer_name, observed_crop,
            inspected_area_guntas, inspection_date,
            latitude, longitude, location_accuracy_m,
            remarks, int(field_visit_confirmed), now
        ))

        connection.execute("""
            INSERT INTO audit_history (
                case_id, action, details, updated_by, created_at
            ) VALUES (?, ?, ?, ?, ?)
        """, (
            case_id,
            "Field inspection recorded",
            f"Crop: {observed_crop}; Area: {inspected_area_guntas} guntas; "
            f"Date: {inspection_date}; GPS: {latitude}, {longitude}; "
            f"Field visit confirmed: {field_visit_confirmed}",
            officer_name,
            now
        ))

        return cursor.lastrowid


def get_field_inspections(case_id):
    with get_connection() as connection:
        rows = connection.execute("""
            SELECT * FROM field_inspections
            WHERE case_id = ?
            ORDER BY id DESC
        """, (case_id,)).fetchall()

        return [dict(row) for row in rows]
