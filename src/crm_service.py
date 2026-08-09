"""Read-only query/business logic for the CRM database.

Plain functions only - no MCP/tool-framework code lives here. Every function
opens its own short-lived sqlite3 connection, uses parameterized SQL, and
returns plain dicts/lists so callers (e.g. server.py) can serialize freely.
"""

import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "crm.db"


def _connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _rows_to_dicts(rows):
    return [dict(row) for row in rows]


def search_contacts(query: str) -> list:
    """Search contacts by first/last name, email, or company name (case-insensitive substring match)."""
    like = f"%{query}%"
    sql = """
        SELECT
            c.id, c.first_name, c.last_name, c.email, c.phone, c.title,
            c.company_id, co.name AS company_name
        FROM contacts c
        JOIN companies co ON co.id = c.company_id
        WHERE c.first_name LIKE ? COLLATE NOCASE
           OR c.last_name LIKE ? COLLATE NOCASE
           OR c.email LIKE ? COLLATE NOCASE
           OR co.name LIKE ? COLLATE NOCASE
        ORDER BY co.name, c.last_name, c.first_name
    """
    with _connect() as conn:
        rows = conn.execute(sql, (like, like, like, like)).fetchall()
    return _rows_to_dicts(rows)


def search_deals(query: str = None, stage: str = None) -> list:
    """Search deals by deal/company name substring and/or exact pipeline stage."""
    clauses = []
    params = []

    if query:
        clauses.append("(d.name LIKE ? COLLATE NOCASE OR co.name LIKE ? COLLATE NOCASE)")
        like = f"%{query}%"
        params.extend([like, like])

    if stage:
        clauses.append("d.stage = ?")
        params.append(stage)

    where_clause = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    sql = f"""
        SELECT
            d.id, d.name, d.stage, d.amount, d.probability,
            d.expected_close_date, d.company_id, co.name AS company_name,
            d.primary_contact_id, d.created_at, d.updated_at
        FROM deals d
        JOIN companies co ON co.id = d.company_id
        {where_clause}
        ORDER BY d.amount DESC
    """
    with _connect() as conn:
        rows = conn.execute(sql, params).fetchall()
    return _rows_to_dicts(rows)


def get_account_360(company_id: int) -> dict:
    """Return a single combined view of a company: its info, all contacts, all deals, and recent activities."""
    with _connect() as conn:
        company_row = conn.execute(
            "SELECT id, name, industry, website, employee_count, created_at FROM companies WHERE id = ?",
            (company_id,),
        ).fetchone()

        if company_row is None:
            return {"error": f"No company found with id {company_id}"}

        contacts = conn.execute(
            """SELECT id, first_name, last_name, email, phone, title, created_at
               FROM contacts WHERE company_id = ? ORDER BY last_name, first_name""",
            (company_id,),
        ).fetchall()

        deals = conn.execute(
            """SELECT id, primary_contact_id, name, stage, amount, probability,
                      expected_close_date, created_at, updated_at
               FROM deals WHERE company_id = ? ORDER BY created_at DESC""",
            (company_id,),
        ).fetchall()

        activities = conn.execute(
            """SELECT a.id, a.deal_id, a.contact_id, a.activity_type, a.summary, a.occurred_at
               FROM activities a
               JOIN deals d ON d.id = a.deal_id
               WHERE d.company_id = ?
               ORDER BY a.occurred_at DESC
               LIMIT 20""",
            (company_id,),
        ).fetchall()

    return {
        "company": dict(company_row),
        "contacts": _rows_to_dicts(contacts),
        "deals": _rows_to_dicts(deals),
        "recent_activities": _rows_to_dicts(activities),
    }


def find_stale_deals(days_inactive: int = 14) -> list:
    """Find open (non-closed) deals with no activity in the last `days_inactive` days, most-stale first."""
    sql = """
        SELECT
            d.id, d.name, d.stage, d.amount, d.probability,
            d.expected_close_date, d.company_id, co.name AS company_name,
            MAX(a.occurred_at) AS last_activity_at,
            CAST(JULIANDAY('now') - JULIANDAY(MAX(a.occurred_at)) AS INTEGER) AS days_since_last_activity
        FROM deals d
        JOIN companies co ON co.id = d.company_id
        LEFT JOIN activities a ON a.deal_id = d.id
        WHERE d.stage NOT IN ('closed_won', 'closed_lost')
        GROUP BY d.id
        HAVING last_activity_at IS NULL
            OR JULIANDAY('now') - JULIANDAY(last_activity_at) >= ?
        ORDER BY last_activity_at IS NOT NULL, last_activity_at ASC
    """
    with _connect() as conn:
        rows = conn.execute(sql, (days_inactive,)).fetchall()
    return _rows_to_dicts(rows)


def pipeline_summary() -> dict:
    """Summarize the pipeline: deal counts and total value per stage, plus overall weighted pipeline value."""
    by_stage_sql = """
        SELECT
            stage,
            COUNT(*) AS deal_count,
            COALESCE(SUM(amount), 0) AS total_value,
            COALESCE(SUM(amount * probability), 0) AS weighted_value
        FROM deals
        GROUP BY stage
    """
    weighted_open_sql = """
        SELECT COALESCE(SUM(amount * probability), 0) AS weighted_open_pipeline_value
        FROM deals
        WHERE stage NOT IN ('closed_won', 'closed_lost')
    """
    with _connect() as conn:
        by_stage = conn.execute(by_stage_sql).fetchall()
        weighted_open = conn.execute(weighted_open_sql).fetchone()

    return {
        "by_stage": _rows_to_dicts(by_stage),
        "weighted_open_pipeline_value": weighted_open["weighted_open_pipeline_value"],
    }
