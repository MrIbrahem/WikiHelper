"""
tests/test_app_factory.py - Tests for application factory pattern
"""

from __future__ import annotations

import pytest
from flask import Flask, session


class TestCreateApp:
    """Tests for create_app factory function."""

    def test_create_app_returns_flask_instance(self, app):
        assert isinstance(app, Flask)

    def test_create_app_with_default_config(self, app):
        assert app.config["TESTING"] is True


class TestRequestHooks:
    """Tests for before_request and after_request hooks."""

    def test_check_user_redirects_without_username(self, client):
        response = client.get("/", follow_redirects=False)
        assert response.status_code == 302
        assert "/auth/login" in response.location

    def test_check_user_allows_auth_route(self, client):
        response = client.get("/auth/login", follow_redirects=False)
        assert response.status_code in [200, 302]

    def test_check_user_with_valid_username(self, auth_client):
        response = auth_client.get("/")
        assert response.status_code == 200


class TestSecurityHeaders:
    """Tests for security headers added by after_request hook."""

    def test_security_headers_present(self, client):
        response = client.get("/health")
        assert response.headers.get("X-Content-Type-Options") == "nosniff"
        assert response.headers.get("X-Frame-Options") == "SAMEORIGIN"
        assert response.headers.get("X-XSS-Protection") == "1; mode=block"

    def test_hsts_not_set_without_secure_cookies(self, client):
        response = client.get("/health")
        assert "Strict-Transport-Security" not in response.headers

    def test_hsts_set_with_secure_cookies(self, app, client):
        app.config["SESSION_COOKIE_SECURE"] = True
        response = client.get("/health")
        assert "Strict-Transport-Security" in response.headers
