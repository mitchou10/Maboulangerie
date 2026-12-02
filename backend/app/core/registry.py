"""Rules of the service registry: liveness, status, and worker keys."""

import hashlib
import secrets
from datetime import UTC, datetime, timedelta

HEARTBEAT_INTERVAL_SECONDS = 30
# Three missed beats: tolerates a slow request or a short network blip before an instance is
# considered gone.
ALIVE_TTL_SECONDS = 3 * HEARTBEAT_INTERVAL_SECONDS
# Instances silent for this long are forgotten (a crashed worker never says goodbye): until then a
# silent instance counts against the health of its service, after it the service stops expecting it.
FORGET_AFTER = timedelta(minutes=15)

KEY_PREFIX = "mbk_"
# Keys a person or a group uses to call the API (see app.core.client_keys).
CLIENT_KEY_PREFIX = "mbc_"
# Only refresh `last_used_at` this often: a heartbeat every 30s must not write twice per beat.
LAST_USED_REFRESH = timedelta(minutes=1)


def now() -> datetime:
    return datetime.now(UTC)


def alive_cutoff() -> datetime:
    return now() - timedelta(seconds=ALIVE_TTL_SECONDS)


def forget_cutoff() -> datetime:
    return now() - FORGET_AFTER


def generate_api_key(prefix: str = KEY_PREFIX) -> tuple[str, str, str]:
    """Returns (key, display prefix, hash). The key is only ever shown once."""
    key = f"{prefix}{secrets.token_urlsafe(32)}"
    return key, key[: len(prefix) + 6], hash_api_key(key)


def hash_api_key(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def service_status(*, alive: int, silent: int, registered: bool) -> str:
    """One word for the state of a service. Nobody tells the backend how many instances to expect:
    the instances that registered and have not been forgotten are the ones that count.

    healthy   - instances answer, and none that is known stays silent
    degraded  - some answer, but others that registered have gone silent
    down      - registered once, but nothing answers now
    pending   - no worker has registered yet
    """
    if not registered:
        return "pending"
    if alive == 0:
        return "down"
    return "degraded" if silent > 0 else "healthy"
