"""
auth.py — registration, login, logout, and route protection

Why sessions (Flask session cookie):
  HTTP is stateless: each request is independent. After login we store user_id
  in the signed session so the server knows who you are on the next click.
  The cookie is signed with SECRET_KEY so users cannot forge another user's id.

Why password hashing (werkzeug.security):
  Never store plain passwords. If the database leaks, attackers still cannot
  log in without cracking slow hashes. generate_password_hash() stores salt +
  algorithm metadata in one string; check_password_hash() verifies safely.

Why login_required decorator:
  Dashboard and applications routes repeat the same guard. A decorator keeps
  the rule in one place: no session → flash + redirect to login.
"""

from functools import wraps

from flask import (
    Blueprint,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

from db import execute_write, fetch_one

# Blueprint groups related URLs under a prefix and a name for url_for('auth.login').
auth_bp = Blueprint("auth", __name__)


def login_required(view):
    """
    Wrap a view so only logged-in users can access it.

    session is a dict-like object backed by a cookie; we set session['user_id']
    after a successful login in login().

    We also verify that user_id still exists in MySQL. If you recreated the
    database, switched from another DB, or truncated `users`, the cookie can
    still hold an old id — then INSERT into applications would fail with a
    foreign key error (user_id not in users). Clearing the session here turns
    that into a friendly "log in again" flow.
    """

    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to continue.", "warning")
            return redirect(url_for("auth.login", next=request.path))

        uid = session["user_id"]
        row = fetch_one("SELECT id FROM users WHERE id = %s LIMIT 1", (uid,))
        if not row:
            session.clear()
            flash(
                "Your session no longer matches any account in the database "
                "(for example after resetting the DB). Please log in or register again.",
                "warning",
            )
            return redirect(url_for("auth.login", next=request.path))

        return view(*args, **kwargs)

    return wrapped


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    """
    GET: show empty form.
    POST: validate email/password, block duplicate emails, insert user with hash.
    """
    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""

        errors = []
        if not email:
            errors.append("Email is required.")
        if not password:
            errors.append("Password is required.")
        elif len(password) < 8:
            errors.append("Password must be at least 8 characters.")

        # Duplicate check uses parameterized SELECT — same injection protection as writes.
        existing = None
        if email:
            existing = fetch_one(
                "SELECT id FROM users WHERE email = %s LIMIT 1",
                (email,),
            )
            if existing:
                errors.append("That email is already registered.")

        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template("register.html", email=email)

        # Hash includes random salt per user; store only this string in MySQL.
        pw_hash = generate_password_hash(password)

        # INSERT with %s — email and hash are data, not part of SQL syntax.
        execute_write(
            "INSERT INTO users (email, password_hash) VALUES (%s, %s)",
            (email, pw_hash),
        )
        flash("Account created. You can log in now.", "success")
        return redirect(url_for("auth.login"))

    return render_template("register.html", email="")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    """
    POST: find user by email, verify password with check_password_hash,
    then store user_id in session and redirect to dashboard (or ?next=).
    """
    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""

        if not email or not password:
            flash("Email and password are required.", "danger")
            return render_template("login.html", email=email)

        row = fetch_one(
            "SELECT id, password_hash FROM users WHERE email = %s LIMIT 1",
            (email,),
        )
        if not row or not check_password_hash(row["password_hash"], password):
            # Same message whether user missing or bad password — avoids email enumeration.
            flash("Invalid email or password.", "danger")
            return render_template("login.html", email=email)

        # Regenerate session id on login reduces fixation risk (good practice).
        session.clear()
        session["user_id"] = row["id"]
        session["user_email"] = email

        flash("Welcome back!", "success")
        # next may come from query string (GET) or hidden field (POST) after @login_required redirect.
        # Only allow same-site relative paths to avoid open redirects to external sites.
        nxt = (request.args.get("next") or request.form.get("next") or "").strip()
        if nxt.startswith("/") and not nxt.startswith("//"):
            return redirect(nxt)
        return redirect(url_for("dashboard.dashboard"))

    return render_template("login.html", email="")


@auth_bp.route("/logout", methods=["GET", "POST"])
def logout():
    """Clear session cookie server-side and send user to login."""
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("auth.login"))
