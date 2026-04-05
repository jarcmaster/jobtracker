"""
applications.py — CRUD for job applications plus follow-ups, resumes, interviews

Design notes for Angelica:
- Every SELECT/UPDATE/DELETE that loads or changes an application also checks
  user_id = session user. That way /applications/999 on another user's row
  returns 404, not a data leak.
- Forms POST to the same logical "resource" URLs; we validate on the server
  because browsers can bypass client-side checks.
- Parameterized SQL: all dynamic values go in the second argument tuple, not
  inside the SQL string.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for

from auth import login_required
from db import execute_write, fetch_all, fetch_one

applications_bp = Blueprint("applications", __name__)

# Must match MySQL ENUMs in init_db.sql — validating here avoids confusing DB errors.
WORK_MODES = ("Remote", "Hybrid", "Onsite")
SOURCES = ("LinkedIn", "Indeed", "Referral", "Company Website", "Other")
STATUSES = ("Saved", "Applied", "Interviewing", "Offer", "Rejected", "Withdrawn")


def _user_id():
    return session["user_id"]


def _get_application_for_user(app_id: int, uid: int):
    """
    Fetch one application row only if it belongs to uid.

    Returns None if missing or wrong owner — caller turns that into 404.
    """
    return fetch_one(
        """
        SELECT *
        FROM applications
        WHERE id = %s AND user_id = %s
        LIMIT 1
        """,
        (app_id, uid),
    )


def _parse_date_applied(raw: str):
    """HTML date input uses YYYY-MM-DD; empty means NULL in the database."""
    raw = (raw or "").strip()
    if not raw:
        return None
    try:
        return datetime.strptime(raw, "%Y-%m-%d").date()
    except ValueError:
        return None


def _parse_follow_up_date(raw: str):
    raw = (raw or "").strip()
    if not raw:
        return None
    try:
        return datetime.strptime(raw, "%Y-%m-%d").date()
    except ValueError:
        return None


def _parse_interview_datetime(raw: str):
    """
    datetime-local sends 'YYYY-MM-DDTHH:MM'. Store as MySQL DATETIME.
    """
    raw = (raw or "").strip()
    if not raw:
        return None
    try:
        # fromisoformat handles the 'T' separator in modern Python
        return datetime.fromisoformat(raw)
    except ValueError:
        return None


def _validate_application_form(form) -> Optional[Dict[str, Any]]:
    """
    Read POST fields, validate, return a dict of cleaned values or None if invalid.

    On invalid, this function flashes human messages — the route decides redirect.
    """
    company_name = (form.get("company_name") or "").strip()
    job_title = (form.get("job_title") or "").strip()
    location = (form.get("location") or "").strip()
    work_mode = form.get("work_mode") or ""
    salary_range = (form.get("salary_range") or "").strip()
    source = form.get("source") or ""
    status = form.get("status") or ""
    notes = (form.get("notes") or "").strip()
    date_applied = _parse_date_applied(form.get("date_applied") or "")

    errors = []
    if not company_name:
        errors.append("Company name is required.")
    if not job_title:
        errors.append("Job title is required.")
    if not status:
        errors.append("Status is required.")
    elif status not in STATUSES:
        errors.append("Invalid status selected.")

    if work_mode not in WORK_MODES:
        errors.append("Invalid work mode.")
    if source not in SOURCES:
        errors.append("Invalid source.")

    if errors:
        for e in errors:
            flash(e, "danger")
        return None

    return {
        "company_name": company_name,
        "job_title": job_title,
        "location": location,
        "work_mode": work_mode,
        "salary_range": salary_range,
        "source": source,
        "status": status,
        "date_applied": date_applied,
        "notes": notes or None,
    }


@applications_bp.route("/applications")
@login_required
def applications_list():
    """
    List applications with optional filters (GET query string).

    We build SQL with fixed fragments only; filter values are always passed as params.
    """
    uid = _user_id()
    company_q = (request.args.get("company") or "").strip()
    status = (request.args.get("status") or "").strip()
    source = (request.args.get("source") or "").strip()
    work_mode = (request.args.get("work_mode") or "").strip()

    sql = """
        SELECT id, company_name, job_title, location, work_mode, source, status,
               date_applied, updated_at
        FROM applications
        WHERE user_id = %s
    """
    params: List[Any] = [uid]

    if company_q:
        sql += " AND company_name LIKE %s"
        params.append(f"%{company_q}%")
    if status and status in STATUSES:
        sql += " AND status = %s"
        params.append(status)
    if source and source in SOURCES:
        sql += " AND source = %s"
        params.append(source)
    if work_mode and work_mode in WORK_MODES:
        sql += " AND work_mode = %s"
        params.append(work_mode)

    sql += " ORDER BY updated_at DESC"

    rows = fetch_all(sql, tuple(params))

    return render_template(
        "applications_list.html",
        applications=rows,
        filters={
            "company": company_q,
            "status": status,
            "source": source,
            "work_mode": work_mode,
        },
        statuses=STATUSES,
        sources=SOURCES,
        work_modes=WORK_MODES,
    )


@applications_bp.route("/applications/new", methods=["GET", "POST"])
@login_required
def application_new():
    """Create a row in applications; redirect to detail page with new id."""
    uid = _user_id()
    if request.method == "POST":
        data = _validate_application_form(request.form)
        if not data:
            return render_template(
                "application_form.html",
                form_title="New application",
                action_url=url_for("applications.application_new"),
                work_modes=WORK_MODES,
                sources=SOURCES,
                statuses=STATUSES,
                app=request.form,
            )

        new_id = execute_write(
            """
            INSERT INTO applications (
                user_id, company_name, job_title, location, work_mode,
                salary_range, source, status, date_applied, notes
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                uid,
                data["company_name"],
                data["job_title"],
                data["location"],
                data["work_mode"],
                data["salary_range"],
                data["source"],
                data["status"],
                data["date_applied"],
                data["notes"],
            ),
        )
        flash("Application saved.", "success")
        return redirect(url_for("applications.application_detail", app_id=new_id))

    return render_template(
        "application_form.html",
        form_title="New application",
        action_url=url_for("applications.application_new"),
        work_modes=WORK_MODES,
        sources=SOURCES,
        statuses=STATUSES,
        app={},
    )


@applications_bp.route("/applications/<int:app_id>/edit", methods=["GET", "POST"])
@login_required
def application_edit(app_id: int):
    uid = _user_id()
    row = _get_application_for_user(app_id, uid)
    if not row:
        abort(404)

    if request.method == "POST":
        data = _validate_application_form(request.form)
        if not data:
            return render_template(
                "application_form.html",
                form_title="Edit application",
                action_url=url_for("applications.application_edit", app_id=app_id),
                work_modes=WORK_MODES,
                sources=SOURCES,
                statuses=STATUSES,
                app=request.form,
            )

        execute_write(
            """
            UPDATE applications SET
                company_name = %s,
                job_title = %s,
                location = %s,
                work_mode = %s,
                salary_range = %s,
                source = %s,
                status = %s,
                date_applied = %s,
                notes = %s
            WHERE id = %s AND user_id = %s
            """,
            (
                data["company_name"],
                data["job_title"],
                data["location"],
                data["work_mode"],
                data["salary_range"],
                data["source"],
                data["status"],
                data["date_applied"],
                data["notes"],
                app_id,
                uid,
            ),
        )
        flash("Application updated.", "success")
        return redirect(url_for("applications.application_detail", app_id=app_id))

    return render_template(
        "application_form.html",
        form_title="Edit application",
        action_url=url_for("applications.application_edit", app_id=app_id),
        work_modes=WORK_MODES,
        sources=SOURCES,
        statuses=STATUSES,
        app=row,
    )


@applications_bp.route("/applications/<int:app_id>")
@login_required
def application_detail(app_id: int):
    """
    Show one application plus related follow_ups, resume_versions, interviews.

    Three separate SELECTs are easy to understand; one JOIN is also fine later.
    """
    uid = _user_id()
    app = _get_application_for_user(app_id, uid)
    if not app:
        abort(404)

    follow_ups = fetch_all(
        """
        SELECT * FROM follow_ups
        WHERE application_id = %s
        ORDER BY follow_up_date DESC, id DESC
        """,
        (app_id,),
    )
    resumes = fetch_all(
        """
        SELECT * FROM resume_versions
        WHERE application_id = %s
        ORDER BY id DESC
        """,
        (app_id,),
    )
    interviews = fetch_all(
        """
        SELECT * FROM interviews
        WHERE application_id = %s
        ORDER BY interview_date DESC, id DESC
        """,
        (app_id,),
    )

    return render_template(
        "application_detail.html",
        app=app,
        follow_ups=follow_ups,
        resumes=resumes,
        interviews=interviews,
    )


@applications_bp.route("/applications/<int:app_id>/delete", methods=["POST"])
@login_required
def application_delete(app_id: int):
    """
    POST-only delete: browsers should not remove data via accidental GET.

    CASCADE in MySQL removes child rows in follow_ups, resume_versions, interviews.
    """
    uid = _user_id()
    execute_write(
        "DELETE FROM applications WHERE id = %s AND user_id = %s",
        (app_id, uid),
    )
    flash("Application deleted.", "info")
    return redirect(url_for("applications.applications_list"))


@applications_bp.route("/applications/<int:app_id>/follow-ups", methods=["POST"])
@login_required
def add_follow_up(app_id: int):
    uid = _user_id()
    if not _get_application_for_user(app_id, uid):
        abort(404)

    fdate = _parse_follow_up_date(request.form.get("follow_up_date") or "")
    ftype = (request.form.get("follow_up_type") or "").strip()
    desc = (request.form.get("description") or "").strip()

    if not fdate:
        flash("Follow-up date is required.", "danger")
        return redirect(url_for("applications.application_detail", app_id=app_id))
    if not ftype:
        flash("Follow-up type is required.", "danger")
        return redirect(url_for("applications.application_detail", app_id=app_id))

    execute_write(
        """
        INSERT INTO follow_ups (application_id, follow_up_date, follow_up_type, description)
        VALUES (%s, %s, %s, %s)
        """,
        (app_id, fdate, ftype, desc or None),
    )
    flash("Follow-up added.", "success")
    return redirect(url_for("applications.application_detail", app_id=app_id))


@applications_bp.route("/applications/<int:app_id>/resumes", methods=["POST"])
@login_required
def add_resume_version(app_id: int):
    uid = _user_id()
    if not _get_application_for_user(app_id, uid):
        abort(404)

    name = (request.form.get("resume_name") or "").strip()
    notes = (request.form.get("resume_notes") or "").strip()
    if not name:
        flash("Resume name is required.", "danger")
        return redirect(url_for("applications.application_detail", app_id=app_id))

    execute_write(
        """
        INSERT INTO resume_versions (application_id, resume_name, resume_notes)
        VALUES (%s, %s, %s)
        """,
        (app_id, name, notes or None),
    )
    flash("Resume version added.", "success")
    return redirect(url_for("applications.application_detail", app_id=app_id))


@applications_bp.route("/applications/<int:app_id>/interviews", methods=["POST"])
@login_required
def add_interview(app_id: int):
    uid = _user_id()
    if not _get_application_for_user(app_id, uid):
        abort(404)

    when = _parse_interview_datetime(request.form.get("interview_date") or "")
    itype = (request.form.get("interview_type") or "").strip()
    notes = (request.form.get("interview_notes") or "").strip()

    if not when:
        flash("Interview date and time are required.", "danger")
        return redirect(url_for("applications.application_detail", app_id=app_id))
    if not itype:
        flash("Interview type is required.", "danger")
        return redirect(url_for("applications.application_detail", app_id=app_id))

    execute_write(
        """
        INSERT INTO interviews (application_id, interview_date, interview_type, interview_notes)
        VALUES (%s, %s, %s, %s)
        """,
        (app_id, when, itype, notes or None),
    )
    flash("Interview added.", "success")
    return redirect(url_for("applications.application_detail", app_id=app_id))
