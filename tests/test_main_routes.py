"""
tests/test_main_routes.py - Tests for main blueprint routes
"""

from __future__ import annotations

import pytest


class TestHealthRoute:
    """Tests for the /health endpoint."""

    def test_health_returns_json(self, client):
        response = client.get("/health")
        assert response.status_code == 200
        assert response.content_type == "application/json"

    def test_health_has_status_field(self, client):
        response = client.get("/health")
        data = response.get_json()
        assert "status" in data
        assert data["status"] == "healthy"

    def test_health_has_service_field(self, client):
        response = client.get("/health")
        data = response.get_json()
        assert "service" in data
        assert data["service"] == "wikihelper"

    def test_health_has_version_field(self, client):
        response = client.get("/health")
        data = response.get_json()
        assert "version" in data
        assert isinstance(data["version"], str)


class TestIndexRoute:
    """Tests for the / (index) route."""

    def test_index_requires_authentication(self, client):
        response = client.get("/", follow_redirects=False)
        assert response.status_code == 302
        assert "/auth/login" in response.location

    def test_index_with_authentication(self, auth_client):
        response = auth_client.get("/")
        assert response.status_code == 200

    def test_index_shows_workspace_sections(self, auth_client):
        response = auth_client.get("/")
        assert response.status_code == 200
        data = response.data.lower()
        assert b"workspace" in data or b"dashboard" in data

    def test_index_with_no_workspaces(self, auth_client):
        response = auth_client.get("/")
        assert response.status_code == 200
