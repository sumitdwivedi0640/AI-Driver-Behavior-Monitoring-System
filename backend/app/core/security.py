from __future__ import annotations

from typing import Optional


def verify_jwt_token(token: str) -> bool:
    """
    Placeholder for JWT verification.

    This project focuses on real-time behavior detection; auth can be added later.
    """

    # Implement JWT verification (PyJWT / jose) if you need protected endpoints.
    return bool(token)


def get_bearer_token(authorization_header: Optional[str]) -> Optional[str]:
    if not authorization_header:
        return None
    parts = authorization_header.split(" ", 1)
    if len(parts) == 2 and parts[0].lower() == "bearer":
        return parts[1]
    return None

