"""
Public Package Init for authentication and public blueprints.
"""

from flask import Blueprint, Flask
from .auth.routes import AuthRoutes

def register_auth_routes(app: Flask):
    bp = Blueprint("auth", __name__, url_prefix="/auth")
    AuthRoutes(bp=bp)
    app.register_blueprint(bp)

__all__ = ["register_auth_routes"]
