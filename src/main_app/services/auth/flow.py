"""
AuthFlowService — orchestrates login, OAuth callback, and logout.
"""

from __future__ import annotations

import logging
import secrets
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlencode

from flask import g, make_response, redirect, session, url_for
from mwoauth import AccessToken
from werkzeug.wrappers import Response as WerkzeugResponse

from ...config import app_settings
from ...database.services import UsersService
from ..core.cookies import (
    extract_user_id,
    sign_state_token,
    sign_user_id,
    verify_state_token,
)
from .auth_exceptions import OAuthCallbackError, OAuthIdentityError
from .auth_service import OAuthService
from .current_user import CurrentUser

logger = logging.getLogger(__name__)

request_secret_key = app_settings.sessions.request_secret_key
request_token_key = app_settings.sessions.request_token_key
oauth_state_nonce = app_settings.sessions.state_key


@dataclass(frozen=True)
class LoginStartResult:
    """Outcome of starting the OAuth login flow."""

    success: bool
    redirect_url: str | None = None
    error_message: str | None = None
    flash_category: str = "danger"


@dataclass(frozen=True)
class CallbackResult:
    """Outcome of completing the OAuth callback."""

    success: bool
    response: WerkzeugResponse | None = None
    error_message: str | None = None
    flash_category: str = "danger"


@dataclass(frozen=True)
class LogoutResult:
    """Outcome of logout."""

    response: WerkzeugResponse
    message: str
    flash_category: str = "info"


class AuthFlowService:
    """High-level orchestration for the OAuth login lifecycle."""

    def __init__(self) -> None:
        self.oauth_service = OAuthService(
            consumer_key=app_settings.oauth.consumer_key,
            consumer_secret=app_settings.oauth.consumer_secret,
            oauth_mwuri=app_settings.oauth.mw_uri,
            user_agent=app_settings.other.user_agent,
        )
        self.user_svc = UsersService()

    def build_callback_url(self, signed_state: str) -> str:
        return url_for(
            "auth.callback",
            _external=True,
            state=signed_state,
        )

    def start_login(self) -> LoginStartResult:
        """Begin OAuth flow."""
        state_nonce = secrets.token_urlsafe(32)
        session[oauth_state_nonce] = state_nonce

        signed_state = sign_state_token(state_nonce)
        callback_url = self.build_callback_url(signed_state)

        try:
            auth_url, request_token, request_secret = self.oauth_service.create_authorization_url(callback_url)
            logger.info("OAuth login started successfully, redirecting to MediaWiki")
        except (RuntimeError, Exception):
            logger.exception("Failed to start OAuth login")
            return LoginStartResult(
                success=False,
                error_message="Failed to initiate OAuth login",
                flash_category="danger",
            )

        session[request_token_key] = request_token
        session[request_secret_key] = request_secret

        logger.debug("OAuth request token stored in session")

        return LoginStartResult(success=True, redirect_url=auth_url)

    def complete_callback(
        self,
        request_args: dict[str, Any],
        post_login_redirect: str,
    ) -> CallbackResult:
        """
        Validate state, exchange verifier for access token, identify user, set session + cookie.
        """
        state_error = self._verify_oauth_state(request_args.get(app_settings.sessions.request_token_key))
        if state_error:
            return state_error

        oauth_verifier = request_args.get("oauth_verifier")
        request_token = session.pop(request_token_key, None)
        request_secret = session.pop(request_secret_key, None)

        if not request_token or not request_secret or not oauth_verifier:
            logger.warning("OAuth callback failed: missing request token or verifier")
            return CallbackResult(
                success=False,
                error_message="Invalid OAuth verifier",
                flash_category="danger",
            )

        query_string = urlencode(request_args)
        try:
            token_data: AccessToken = self.oauth_service.fetch_access_token(
                query_string=query_string,
                oauth_token=request_token,
                oauth_token_secret=request_secret,
            )
        except OAuthCallbackError as exc:
            logger.exception("OAuth callback failed: %s", exc)
            return CallbackResult(
                success=False,
                error_message=str(exc),
                flash_category=exc.flash_category,
            )
        except Exception as exc:
            logger.exception("OAuth callback failed: %s", exc)
            return CallbackResult(
                success=False,
                error_message="OAuth login failed. Please try again.",
                flash_category="danger",
            )

        try:
            identity = self.oauth_service.identify(token_data)
        except OAuthIdentityError:
            logger.exception("OAuth identity verification failed")
            return CallbackResult(
                success=False,
                error_message="Failed to verify OAuth identity",
                flash_category="danger",
            )
        except OAuthCallbackError as exc:
            logger.exception("OAuth callback failed: %s", exc)
            return CallbackResult(
                success=False,
                error_message=str(exc),
                flash_category=exc.flash_category,
            )

        username = identity.get("username") or identity.get("name") or ""
        if not username:
            logger.error("OAuth callback failed: missing username in identity")
            return CallbackResult(
                success=False,
                error_message="Missing username in OAuth identity",
                flash_category="danger",
            )

        try:
            user_id = self._resolve_user_id(username)
        except Exception as exc:
            logger.exception("Failed to resolve user ID: %s", exc)
            return CallbackResult(
                success=False,
                error_message="Failed to resolve user ID",
                flash_category="danger",
            )

        session["uid"] = user_id
        session["username"] = username

        response = make_response(redirect(post_login_redirect))
        self._set_auth_cookie(user_id, response)

        g._current_user = CurrentUser(user_id=user_id, username=username)

        return CallbackResult(success=True, response=response)

    def _verify_oauth_state(self, returned_state: str | None) -> CallbackResult | None:
        expected_state = session.pop(oauth_state_nonce, None)
        if not expected_state or not returned_state:
            logger.warning("OAuth callback failed: missing state token")
            return CallbackResult(
                success=False,
                error_message="Invalid OAuth state",
                flash_category="danger",
            )

        verified_state = verify_state_token(returned_state)
        if verified_state != expected_state:
            logger.warning("OAuth callback failed: state mismatch")
            return CallbackResult(
                success=False,
                error_message="oauth-state-mismatch",
                flash_category="danger",
            )
        return None

    def _resolve_user_id(self, username: str) -> int:
        record = self.user_svc.ensure_exists(username)
        return record.user_id

    @staticmethod
    def _set_auth_cookie(user_id: int, response: WerkzeugResponse) -> None:
        response.set_cookie(
            app_settings.cookie.name,
            sign_user_id(user_id),
            httponly=app_settings.cookie.httponly,
            secure=app_settings.cookie.secure,
            samesite=app_settings.cookie.samesite,
            max_age=app_settings.cookie.max_age,
            path="/",
        )

    def logout(
        self,
        session_uid: int | None,
        cookie_value: str | None,
        index_url: str,
    ) -> LogoutResult:
        """Clear session and auth cookie."""
        session.pop("uid", None)
        session.pop(request_token_key, None)
        session.pop(request_secret_key, None)
        session.pop(oauth_state_nonce, None)
        session.pop("username", None)

        response = make_response(redirect(index_url))
        response.delete_cookie(app_settings.cookie.name, path="/")
        g._current_user = None

        return LogoutResult(
            response=response,
            message="You have been logged out successfully.",
            flash_category="info",
        )


__all__ = [
    "AuthFlowService",
    "CallbackResult",
    "LoginStartResult",
    "LogoutResult",
]
