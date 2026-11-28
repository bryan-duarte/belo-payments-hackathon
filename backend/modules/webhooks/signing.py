import hashlib
import hmac
import secrets

SECRET_PREFIX = "whsec_"
SECRET_BYTES = 32
SECRET_HINT_CHARS = 4
SIGNATURE_VERSION = "v1"


def new_secret() -> str:
    return f"{SECRET_PREFIX}{secrets.token_urlsafe(SECRET_BYTES)}"


def secret_hint(secret: str) -> str:
    return f"{SECRET_PREFIX}...{secret[-SECRET_HINT_CHARS:]}"


def sign(secret: str, timestamp: int, body: bytes) -> str:
    """Sign `{timestamp}.{body}` with HMAC-SHA256.

    The header value is `t=<unix seconds>,v1=<hex digest>`. Receivers recompute the digest
    over the raw body and reject old timestamps to stop replays.
    """
    signed_content = f"{timestamp}.".encode() + body
    digest = hmac.new(secret.encode(), signed_content, hashlib.sha256).hexdigest()
    return f"t={timestamp},{SIGNATURE_VERSION}={digest}"


def verify(secret: str, header: str, body: bytes) -> bool:
    parts = dict(part.split("=", 1) for part in header.split(",") if "=" in part)
    timestamp = parts.get("t")
    if timestamp is None or not timestamp.isdigit():
        return False
    expected = sign(secret, int(timestamp), body)
    return hmac.compare_digest(expected, header)
