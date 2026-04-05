"""
dashboard.py — high-level stats for the logged-in user

Each query filters by user_id so one user never sees another user's counts.
This is defense in depth: even if a template leaked an id, routes still scope data.
"""

from flask import Blueprint, render_template, session

from auth import login_required
from db import fetch_all, fetch_one

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/dashboard")
@login_required
def dashboard():
    """
    Aggregate counts and recent rows for the dashboard cards and table.

    We use separate COUNT queries for clarity (easier to read than one big JOIN).
    All SQL uses %s for user_id — never format strings into SQL.
    """
    uid = session["user_id"]

    total_apps = fetch_one(
        "SELECT COUNT(*) AS c FROM applications WHERE user_id = %s",
        (uid,),
    )["c"]

    total_interviews = fetch_one(
        """
        SELECT COUNT(*) AS c FROM interviews i
        INNER JOIN applications a ON a.id = i.application_id
        WHERE a.user_id = %s
        """,
        (uid,),
    )["c"]

    total_offers = fetch_one(
        """
        SELECT COUNT(*) AS c FROM applications
        WHERE user_id = %s AND status = 'Offer'
        """,
        (uid,),
    )["c"]

    total_rejected = fetch_one(
        """
        SELECT COUNT(*) AS c FROM applications
        WHERE user_id = %s AND status = 'Rejected'
        """,
        (uid,),
    )["c"]

    # GROUP BY status → one row per status for a small chart/table.
    by_status = fetch_all(
        """
        SELECT status, COUNT(*) AS cnt
        FROM applications
        WHERE user_id = %s
        GROUP BY status
        ORDER BY status
        """,
        (uid,),
    )

    recent = fetch_all(
        """
        SELECT id, company_name, job_title, status, date_applied, updated_at
        FROM applications
        WHERE user_id = %s
        ORDER BY updated_at DESC
        LIMIT 8
        """,
        (uid,),
    )

    return render_template(
        "dashboard.html",
        total_apps=total_apps,
        total_interviews=total_interviews,
        total_offers=total_offers,
        total_rejected=total_rejected,
        by_status=by_status,
        recent=recent,
    )
