"""Flask web pages, JSON REST endpoints, and administrator authentication."""
import hmac
import os
import secrets
from datetime import date, datetime
from decimal import Decimal
from functools import wraps
from pathlib import Path

import click
import mysql.connector
from flask import (Flask, abort, flash, jsonify, redirect, render_template,
                   request, session, url_for)
from flask.json.provider import DefaultJSONProvider
from werkzeug.exceptions import HTTPException
from werkzeug.security import check_password_hash, generate_password_hash

import services
from db import close_db, execute, get_db, query


class GymJSONProvider(DefaultJSONProvider):
    @staticmethod
    def default(value):
        if isinstance(value, (date, datetime)):
            return value.isoformat()
        if isinstance(value, Decimal):
            return str(value)  # Keep exact currency precision in JSON.
        return DefaultJSONProvider.default(value)


app = Flask(__name__)
app.json = GymJSONProvider(app)
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.getenv("GYM_HTTPS") == "1",
    MAX_CONTENT_LENGTH=1024 * 1024,
)
# Generate a local secret on first launch, or use an environment variable.
secret = os.getenv("GYM_SECRET_KEY")
if not secret:
    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    secret_path = Path(app.instance_path) / "secret_key"
    if not secret_path.exists():
        try:
            with secret_path.open("x") as file:
                file.write(secrets.token_hex(32))
            secret_path.chmod(0o600)
        except FileExistsError:
            pass
    secret = secret_path.read_text().strip()
app.secret_key = secret
app.teardown_appcontext(close_db)


def is_api():
    return request.path.startswith("/api/")


def csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(32)
    return session["csrf_token"]


@app.context_processor
def template_context():
    return {"csrf_token": csrf_token, "resources": services.RESOURCES,
            "today": date.today().isoformat()}


@app.template_filter("display")
def display(value):
    if value is None:
        return "—"
    if isinstance(value, Decimal):
        return f"₹{value:,.2f}"
    if isinstance(value, date):
        return value.strftime("%d %b %Y")
    return value


@app.before_request
def protect_forms():
    # All write requests require an anti-CSRF token, including login and logout.
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        supplied = request.headers.get("X-CSRF-Token") if is_api() else request.form.get("csrf_token")
        expected = session.get("csrf_token")
        if not supplied or not expected or not hmac.compare_digest(supplied.encode(), expected.encode()):
            abort(400, description="Invalid or missing CSRF token. Refresh the page or obtain a new API session.")


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("admin_id"):
            if is_api():
                return jsonify(error="Please log in first."), 401
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def sign_in(username, password):
    if not isinstance(username, str) or not isinstance(password, str):
        return False
    admin = query("SELECT id, username, password_hash FROM admins WHERE username=%s",
                  (username.strip(),), one=True)
    if not admin or not check_password_hash(admin["password_hash"], password):
        return False
    session.clear()
    session["admin_id"] = admin["id"]
    session["username"] = admin["username"]
    csrf_token()
    return True


@app.cli.command("create-admin")
@click.option("--username", prompt=True)
@click.password_option()
def create_admin(username, password):
    """Create an administrator without storing a plain-text password."""
    username = username.strip()
    if not username or len(username) > 60 or len(password) < 8:
        raise click.ClickException("Use a username of 1–60 characters and a password of at least 8 characters.")
    try:
        execute("INSERT INTO admins (username, password_hash) VALUES (%s, %s)",
                (username, generate_password_hash(password)))
        get_db().commit()
    except mysql.connector.IntegrityError:
        get_db().rollback()
        raise click.ClickException("That username already exists.") from None
    click.echo("Administrator created. You can now log in.")


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("admin_id"):
        return redirect(url_for("home"))
    if request.method == "POST":
        if sign_in(request.form.get("username", ""), request.form.get("password", "")):
            return redirect(url_for("home"))
        flash("Incorrect username or password.", "error")
    return render_template("login.html")


@app.post("/logout")
@login_required
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.get("/")
@login_required
def home():
    stats, expiring = services.dashboard()
    return render_template("dashboard.html", stats=stats, expiring=expiring)


def resource_config(resource):
    if resource not in services.RESOURCES:
        abort(404)
    return services.RESOURCES[resource]


def required_row(resource, row_id):
    row = services.get_row(resource, row_id)
    if row is None:
        abort(404, description="Record not found.")
    return row


def readable_error(error):
    if isinstance(error, services.InputError):
        return str(error)
    if isinstance(error, mysql.connector.IntegrityError):
        if error.errno == 1062:
            return "This record already exists (or a unique email, plan name, or attendance date is duplicated)."
        if error.errno == 1451:
            return "This record is linked to other records. Remove those dependencies first."
        if error.errno == 1452:
            return "A related record is missing. Refresh and choose an existing record."
        return "The record violates a database constraint."
    return "Unable to save the record."


# Browser routes share the same service functions as the API.
@app.get("/<resource>")
@login_required
def records(resource):
    config = resource_config(resource)
    search = request.args.get("q", "").strip()
    rows = services.list_rows(resource, search)
    return render_template("records.html", resource=resource, config=config, rows=rows, search=search)


@app.route("/<resource>/new", methods=["GET", "POST"])
@app.route("/<resource>/<int:row_id>/edit", methods=["GET", "POST"])
@login_required
def record_form(resource, row_id=None):
    config = resource_config(resource)
    if row_id is not None and config.get("create_only"):
        abort(405, description="Create a renewal instead of editing historical membership terms.")
    values = required_row(resource, row_id) if row_id is not None else {}
    if request.method == "POST":
        values = request.form.to_dict()
        try:
            services.save_row(resource, values, row_id)
            flash(f"{config['singular'].capitalize()} saved successfully.", "success")
            return redirect(url_for("records", resource=resource))
        except (services.InputError, mysql.connector.IntegrityError) as error:
            get_db().rollback()
            flash(readable_error(error), "error")
    return render_template("form.html", resource=resource, config=config,
                           fields=services.form_fields(resource), values=values, row_id=row_id)


@app.route("/<resource>/<int:row_id>/delete", methods=["GET", "POST"])
@login_required
def remove_record(resource, row_id):
    config = resource_config(resource)
    row = required_row(resource, row_id)
    if request.method == "POST":
        try:
            services.delete_row(resource, row_id)
            flash(f"{config['singular'].capitalize()} deleted.", "success")
        except (services.InputError, mysql.connector.IntegrityError) as error:
            get_db().rollback()
            flash(readable_error(error), "error")
        return redirect(url_for("records", resource=resource))
    return render_template("delete.html", resource=resource, config=config, row=row)


# REST API: JSON in, JSON out. Use the signed session cookie and CSRF header.
@app.get("/api/session")
def api_session():
    return jsonify(authenticated=bool(session.get("admin_id")), csrf_token=csrf_token(),
                   username=session.get("username"))


def json_body():
    if not request.is_json:
        abort(415, description="Send Content-Type: application/json.")
    data = request.get_json()
    if not isinstance(data, dict):
        abort(400, description="Send a JSON object.")
    return data


@app.post("/api/login")
def api_login():
    data = json_body()
    if not sign_in(data.get("username"), data.get("password")):
        return jsonify(error="Incorrect username or password."), 401
    return jsonify(message="Logged in.", csrf_token=csrf_token(), username=session["username"])


@app.post("/api/logout")
@login_required
def api_logout():
    session.clear()
    return jsonify(message="Logged out.")


@app.get("/api/dashboard")
@login_required
def api_dashboard():
    stats, expiring = services.dashboard()
    return jsonify(stats=stats, expiring=expiring)


@app.route("/api/<resource>", methods=["GET", "POST"])
@login_required
def api_collection(resource):
    resource_config(resource)
    if request.method == "GET":
        return jsonify(services.list_rows(resource, request.args.get("q", "").strip()))
    row_id = services.save_row(resource, json_body())
    response = jsonify(required_row(resource, row_id))
    response.status_code = 201
    response.headers["Location"] = url_for("api_item", resource=resource, row_id=row_id)
    return response


@app.route("/api/<resource>/<int:row_id>", methods=["GET", "PUT", "DELETE"])
@login_required
def api_item(resource, row_id):
    config = resource_config(resource)
    row = required_row(resource, row_id)
    if request.method == "GET":
        return jsonify(row)
    if request.method == "DELETE":
        services.delete_row(resource, row_id)
        return "", 204
    if config.get("create_only"):
        abort(405, description="Membership terms cannot be edited; add a new membership to renew.")
    services.save_row(resource, json_body(), row_id)
    return jsonify(required_row(resource, row_id))


@app.errorhandler(services.InputError)
@app.errorhandler(mysql.connector.IntegrityError)
def invalid_record(error):
    get_db().rollback()
    status = 409 if isinstance(error, mysql.connector.IntegrityError) else 400
    message = readable_error(error)
    if is_api():
        return jsonify(error=message), status
    return render_template("error.html", status=status, message=message), status


@app.errorhandler(mysql.connector.Error)
def database_error(error):
    app.logger.error("MySQL error: %s", error)
    message = "Database unavailable or operation failed. Check MySQL and your connection settings."
    if is_api():
        return jsonify(error=message), 503
    return render_template("error.html", status=503, message=message), 503


@app.errorhandler(HTTPException)
def http_error(error):
    if is_api():
        return jsonify(error=error.description), error.code
    return render_template("error.html", status=error.code, message=error.description), error.code


@app.after_request
def response_headers(response):
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    return response


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)
