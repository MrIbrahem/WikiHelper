"""
Helpers for loading the current authenticated user.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


def parse_bool(value: str | int) -> bool:
    """Parse boolean value from string or int."""
    if not value:
        return False
    if isinstance(value, int):
        value = str(value)
    return value.strip().lower() in {"yes", "true", "1", "y"}


@dataclass(frozen=True)
class CurrentUser:
    """Bundles user identity."""

    user_id: int
    username: str
    is_active_admin: bool = False
    can_run_jobs: bool = False
    can_run_bg_jobs: bool = False

    def __init__(self, **kwargs: Any) -> None:
        fields = self.__dataclass_fields__
        for key, value in kwargs.items():
            if key in fields:
                if key in ("can_run_jobs", "can_run_bg_jobs"):
                    value = parse_bool(value)
                object.__setattr__(self, key, value)

    def to_auth_payload(self) -> dict[str, int | str]:
        return {
            "id": self.user_id,
            "username": self.username,
        }

    @property
    def is_authenticated(self) -> bool:
        return True


__all__ = [
    "CurrentUser",
]
