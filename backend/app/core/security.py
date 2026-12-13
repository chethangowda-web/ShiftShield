"""Lightweight HMAC-signed session tokens for worker access control."""

import base64
import hashlib
import hmac
import json
import time
import uuid

from app.core.config import get_settings


def create_worker_token(worker_id: uuid.UUID, secret_key: str | None = None, ttl_seconds: int | None = None) -> str:
    """Create a signed bearer token bound to a specific worker UUID."""
    settings = get_settings()
    secret = (secret_key or settings.auth_secret_key).encode("utf-8")
    ttl = ttl_seconds if ttl_seconds is not None else settings.auth_token_ttl_seconds

    payload = {
        "sub": str(worker_id),
        "exp": int(time.time()) + ttl,
    }
    payload_bytes = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    payload_b64 = base64.urlsafe_b64encode(payload_bytes).decode("ascii").rstrip("=")
    signature = hmac.new(secret, payload_b64.encode("ascii"), hashlib.sha256).digest()
    sig_b64 = base64.urlsafe_b64encode(signature).decode("ascii").rstrip("=")
    return f"{payload_b64}.{sig_b64}"


def verify_worker_token(token: str, secret_key: str | None = None) -> uuid.UUID:
    """Verify token signature and expiry, returning the authenticated worker UUID."""
    settings = get_settings()
    secret = (secret_key or settings.auth_secret_key).encode("utf-8")

    try:
        payload_b64, sig_b64 = token.split(".", 1)
    except ValueError as exc:
        raise ValueError("Malformed token") from exc

    expected_sig = hmac.new(secret, payload_b64.encode("ascii"), hashlib.sha256).digest()
    expected_b64 = base64.urlsafe_b64encode(expected_sig).decode("ascii").rstrip("=")
    if not hmac.compare_digest(sig_b64, expected_b64):
        raise ValueError("Invalid token signature")

    padded = payload_b64 + "=" * (-len(payload_b64) % 4)
    payload = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8"))
    if int(payload.get("exp", 0)) < int(time.time()):
        raise ValueError("Token expired")

    return uuid.UUID(payload["sub"])
