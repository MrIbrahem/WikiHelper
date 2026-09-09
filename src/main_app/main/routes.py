"""
main/routes.py - Main Blueprint Routes

Routes for dashboard and general endpoints.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from flask import (
    Response,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.wrappers import Response as WerkzeugResponse

from main_app.main import bp
from config import Config
from wikiops.storage import list_workspaces
from wikiops.utils import slugify_title

RouteResponse = str | Response | WerkzeugResponse


def _validate_username(username: str) -> bool:
    if not username:
        return False
    if ".." in username or "/" in username or "\\" in username:
        return False
    reserved = {
        "con", "prn", "aux", "nul",
        "com1", "com2", "com3", "com4", "com5", "com6", "com7", "com8", "com9",
        "lpt1", "lpt2", "lpt3", "lpt4", "lpt5", "lpt6", "lpt7", "lpt8", "lpt9"
    }
    if username.lower() in reserved:
        return False
    return True


def _get_user_root() -> Optional[Path]:
    from flask import current_app

    username = session.get("username")
    if not username:
        return None

    if not _validate_username(username):
        return None

    root: Path = current_app.config["WIKI_WORK_ROOT"]
    user_root = root / username

    try:
        resolved_user_root = user_root.resolve()
        resolved_root = root.resolve()
        if not resolved_user_root.is_relative_to(resolved_root):
            return None
    except (OSError, ValueError):
        return None

    resolved_user_root.mkdir(parents=True, exist_ok=True)
    return resolved_user_root


@bp.route("/logout")
def logout() -> RouteResponse:
    """
    Redirect to OAuth logout endpoint.
    """
    return redirect(url_for("auth.logout"))


@bp.route("/health")
def health() -> dict:
    from flask import jsonify
    return jsonify({
        "status": "healthy",
        "service": "wikihelper",
        "version": "1.0.0"
    })


@bp.route("/")
def index() -> str:
    user_root = _get_user_root()
    if not user_root:
        return render_template("index.html", active_workspaces=[], done_workspaces=[])

    all_workspaces = list_workspaces(user_root)
    active_workspaces = [ws for ws in all_workspaces if ws.get("status") != "done"]
    done_workspaces = [ws for ws in all_workspaces if ws.get("status") == "done"]

    return render_template(
        "index.html",
        active_workspaces=active_workspaces,
        done_workspaces=done_workspaces
    )
