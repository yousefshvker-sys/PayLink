import os
import secrets
from typing import Annotated

from fastapi import Header, HTTPException


def require_admin(x_admin_key: Annotated[str | None, Header()] = None) -> None:
    expected = os.getenv("ADMIN_API_KEY", "dev-admin-key")
    if x_admin_key is None or not secrets.compare_digest(x_admin_key, expected):
        raise HTTPException(403, "Admin access required")
