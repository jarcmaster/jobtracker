"""
app.py — Flask application factory / entry point for Angelica Job Tracker

What Flask does here:
  - Creates the WSGI app object.
  - Loads configuration from environment (SECRET_KEY, FLASK_ENV).
  - Registers Blueprints so URLs from auth.py, dashboard.py, applications.py
    all attach to the same app.
  - Enables session support (cookie backed by SECRET_KEY).

Why SECRET_KEY must be set:
  Flask signs the session cookie. If the key is guessable, attackers could
  forge a session. In production, use a long random string and keep it secret
  (environment variable, not git).
"""

import os
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, redirect, session, url_for

# Load this project's .env (folder containing app.py), not whatever directory the shell uses.
# override=True: if Windows has DB_NAME=posdega (or similar) in User/System env vars,
# python-dotenv would normally KEEP that value — your .env would be ignored. We prefer .env here.
_PROJECT_ROOT = Path(__file__).resolve().parent
load_dotenv(_PROJECT_ROOT / ".env", override=True)


def create_app() -> Flask:
    app = Flask(__name__)

    secret_key = os.environ.get("SECRET_KEY")
    if not secret_key:
        raise RuntimeError(
            "SECRET_KEY is missing. Copy .env.example to .env and set SECRET_KEY."
        )
    app.config["SECRET_KEY"] = secret_key

    # DEBUG enables the interactive debugger — never enable in real production.
    flask_env = os.environ.get("FLASK_ENV", "production")
    app.config["DEBUG"] = flask_env == "development"

    # Import inside factory avoids circular imports while blueprints are registered.
    from auth import auth_bp
    from dashboard import dashboard_bp
    from applications import applications_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(applications_bp)

    @app.route("/")
    def index():
        """Send visitors to dashboard if logged in, otherwise to login."""
        if "user_id" in session:
            return redirect(url_for("dashboard.dashboard"))
        return redirect(url_for("auth.login"))

    return app


# WSGI servers (and `python app.py`) expect an `app` variable by convention.
app = create_app()


if __name__ == "__main__":
    # host=0.0.0.0 makes the server reachable from other machines and from Docker.
    app.run(host="0.0.0.0", port=5000, debug=app.config.get("DEBUG", False))
