"""
app - Flask Application Package

This package contains the WikiHelper Flask application using the factory pattern.
The create_app() function is the entry point for creating application instances.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Optional

from flask import Flask, Response, request, session, redirect, url_for
from werkzeug.exceptions import RequestEntityTooLarge

from config import Config, DevelopmentConfig, TestingConfig, ProductionConfig
from main_app.extensions import csrf, db as _db, limiter
from main_app.public import register_auth_routes
from main_app.services.auth.utils import set_logged_in_user, get_current_user
from main_app.database import init_db


def create_app(config_class: Optional[type] = None) -> Flask:
    """
    Create and configure a Flask application with extensions, blueprints, error handlers, and request hooks registered.
    """
    if config_class is None:
        if os.environ.get("FLASK_DEBUG") == "1":
            config_class = DevelopmentConfig
        else:
            config_class = Config

    src_dir = Path(__file__).parent.parent
    app = Flask(
        __name__,
        template_folder=str(src_dir / "templates"),
        static_folder=str(src_dir / "static")
    )
    app.config.from_object(config_class)

    # Set default SQLite database URI for testing/dev if none provided
    if not app.config.get("SQLALCHEMY_DATABASE_URI"):
        app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///:memory:"

    # Initialize extensions
    csrf.init_app(app)
    limiter.init_app(app)

    # Initialize Database
    _db.init_app(app)
    with app.app_context():
        try:
            init_db(_db)
        except Exception as e:
            app.logger.error("Database init error: %s", e)

    # Ensure workspace root directory exists
    root: Path = app.config["WIKI_WORK_ROOT"]
    root.mkdir(parents=True, exist_ok=True)

    # Register blueprints
    from main_app.main import bp as main_bp
    from main_app.workspaces import bp as workspaces_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(workspaces_bp, url_prefix="/w")
    register_auth_routes(app)

    # Register error handlers
    app.register_error_handler(RequestEntityTooLarge, _handle_large_request)

    # Register request handlers
    app.before_request(set_logged_in_user)
    app.before_request(_check_user)
    app.after_request(_add_security_headers)

    if not app.debug and not app.testing:
        _configure_logging(app)

    return app


def _handle_large_request(e: RequestEntityTooLarge) -> tuple[Response, int]:
    from flask import jsonify
    return jsonify({
        "error": "Request too large",
        "message": "Uploaded data exceeds the allowed size limit"
    }), 413


def _check_user() -> Optional[Response]:
    """
    Ensure a user is logged in before processing a request.
    If no user is logged in, redirect to OAuth login.
    """
    user = get_current_user()

    # Allow authentication routes, static files, and health checks without login
    if request.endpoint and (
        request.endpoint.startswith("auth.") or
        request.endpoint in ["main.health", "static"]
    ):
        return None

    # Sync username in session for workspace directory routing if current_user is authenticated
    if user and getattr(user, "username", None):
        session["username"] = user.username
    elif session.get("username"):
        # Fallback if username is stored in session (e.g. test environment)
        pass
    else:
        # If user is not authenticated and not accessing allowed routes, redirect to login
        return redirect(url_for("auth.login"))

    return None


def _add_security_headers(response: Response) -> Response:
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["X-XSS-Protection"] = "1; mode=block"

    from flask import current_app
    if current_app.config.get("SESSION_COOKIE_SECURE"):
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"

    return response


def _configure_logging(app: Flask) -> None:
    if not os.path.exists("logs"):
        os.mkdir("logs")

    from logging.handlers import RotatingFileHandler
    file_handler = RotatingFileHandler(
        "logs/wikihelper.log",
        maxBytes=10240,
        backupCount=10
    )
    file_handler.setFormatter(logging.Formatter(
        "%(asctime)s %(levelname)s: %(message)s [in %(pathname)s:%(lineno)d]"
    ))
    file_handler.setLevel(logging.INFO)

    app.logger.addHandler(file_handler)
    app.logger.setLevel(logging.INFO)
    app.logger.info("WikiHelper startup")
