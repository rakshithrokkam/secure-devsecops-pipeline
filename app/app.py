"""A deliberately vulnerable Flask app used to demonstrate security tooling."""

import os
import sqlite3
from pathlib import Path

from flask import Flask, g, render_template, request

BASE_DIR = Path(__file__).resolve().parent.parent
DATABASE = os.environ.get("DATABASE_PATH", str(BASE_DIR / "instance" / "users.db"))


def create_app(test_config=None):
    """Application factory: enables isolated database tests."""
    app = Flask(__name__)

    # INTENTIONAL VULNERABILITY (SAST): hardcoded secret for the initial demo.
    # Replace with an environment-injected, rotation-managed value during remediation.
    app.config["SECRET_KEY"] = "devsecops-demo-hardcoded-secret-change-me"

    if test_config:
        app.config.update(test_config)

    def get_db():
        if "db" not in g:
            database_path = app.config.get("DATABASE_PATH", DATABASE)
            Path(database_path).parent.mkdir(parents=True, exist_ok=True)
            g.db = sqlite3.connect(database_path)
            g.db.row_factory = sqlite3.Row
        return g.db

    @app.teardown_appcontext
    def close_db(_error=None):
        db = g.pop("db", None)
        if db is not None:
            db.close()

    def init_db():
        db = get_db()
        db.execute(
            "CREATE TABLE IF NOT EXISTS users "
            "(id INTEGER PRIMARY KEY, username TEXT UNIQUE, password TEXT)"
        )
        db.execute(
            "INSERT OR IGNORE INTO users (username, password) VALUES (?, ?)",
            ("demo", "demo-password"),
        )
        db.commit()

    @app.before_request
    def ensure_database():
        init_db()

    @app.route("/")
    def index():
        return render_template("index.html")

    @app.route("/login", methods=["GET", "POST"])
    def login():
        message = None
        if request.method == "POST":
            username = request.form.get("username", "")
            password = request.form.get("password", "")
            user = get_db().execute(
                "SELECT id FROM users WHERE username = ? AND password = ?",
                (username, password),
            ).fetchone()
            message = "Login successful" if user else "Invalid credentials"
        return render_template("login.html", message=message)

    @app.get("/search")
    def search():
        query = request.args.get("q", "")
        # INTENTIONAL VULNERABILITY (SAST/DAST): SQL is built by concatenating
        # untrusted input. It is here solely for the initial failing pipeline demo.
        sql = "SELECT username FROM users WHERE username LIKE '%" + query + "%'"
        users = get_db().execute(sql).fetchall()
        return render_template("search.html", users=users, query=query)

    @app.get("/health")
    def health():
        return {"status": "ok"}, 200

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000, debug=False)
