"""
Authentication utilities — session/cookie resolution and request hooks.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any, TypeVar

from flask import g, request, session

from ...config import app_settings
from ...database.services import UsersService
from ..core.cookies import extract_user_id
from .current_user import CurrentUser

FuncType = TypeVar("FuncType", bound=Callable[..., Any])

logger = logging.getLogger(__name__)


def get_current_user() -> CurrentUser | None:
    return getattr(g, "_current_user", None)


def _resolve_user_id(uid) -> int | None:
    if isinstance(uid, int):
        return uid
    try:
        return int(uid) if uid is not None else None
    except (TypeError, ValueError):
        return None


def _get_user_id() -> None | int:
    user_id = session.get("uid")

    if user_id is None:
        signed = request.cookies.get(app_settings.cookie.name)
        if signed:
            user_id = extract_user_id(signed)
            if user_id is not None:
                session["uid"] = user_id

    if user_id is not None:
        user_id = _resolve_user_id(user_id)
        if user_id is None:
            session.pop("uid", None)
            session.pop("username", None)

    return user_id


def _build_current_user(user_id: int | None) -> None | CurrentUser:
    if user_id is None:
        return None

    try:
        users_service = UsersService()
        user = users_service.get_user_by_id(user_id)

        if user:
            if session.get("username") != user.username:
                session["username"] = user.username
            return CurrentUser(
                user_id=user.user_id,
                username=user.username,
            )

        username = session.get("username")
        if username:
            return CurrentUser(
                user_id=user_id,
                username=username,
            )
        return None
    except Exception as e:
        logger.debug("Failed to load user from DB: %s", e)
        username = session.get("username")
        if username:
            return CurrentUser(
                user_id=user_id,
                username=username,
            )
        return None


def set_logged_in_user() -> None:
    if getattr(g, "_current_user", None) is not None:
        return
    user_id = _get_user_id()
    g._current_user = _build_current_user(user_id)


__all__ = [
    "get_current_user",
    "set_logged_in_user",
]
