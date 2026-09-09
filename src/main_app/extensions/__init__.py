"""
Flask extensions initialization.
"""

from __future__ import annotations

from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_migrate import Migrate

from ._csrf import (
    csrf,
    csrf_exempt,
    csrf_init_app,
)
from .data_base import (
    BaseModel,
    db,
    metadata,
)

limiter = Limiter(
    key_func=get_remote_address,
    default_limits=["200 per day", "50 per hour"],
    storage_uri="memory://"
)

migrate = Migrate()

__all__ = [
    "db",
    "BaseModel",
    "migrate",
    "csrf",
    "csrf_init_app",
    "csrf_exempt",
    "limiter",
    "metadata",
]
