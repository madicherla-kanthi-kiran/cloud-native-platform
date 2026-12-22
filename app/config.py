import os
from dataclasses import dataclass


def _env_int(name: str, default: int) -> int:
    """Parse an int env var, falling back instead of crashing at boot
    on a typo -- a bad rate-limit value should not take the API down."""
    try:
        value = int(os.getenv(name, ""))
    except ValueError:
        return default
    return value if value > 0 else default


@dataclass(frozen=True)
class Settings:
    service_name: str = os.getenv("SERVICE_NAME", "cloud-native-platform")
    environment: str = os.getenv("ENVIRONMENT", "local")
    database_url: str = os.getenv("DATABASE_URL", "memory://local")
    redis_url: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    log_level: str = os.getenv("LOG_LEVEL", "INFO")
    # Per-client burst capacity for /api/* (see app.ratelimit).
    # Generous by default; tighten per environment via env var.
    rate_limit_capacity: int = _env_int("RATE_LIMIT_CAPACITY", 600)
    rate_limit_refill_per_second: int = _env_int(
        "RATE_LIMIT_REFILL_PER_SECOND", 100)
    # How long an Idempotency-Key is remembered (see app.idempotency).
    # 24h matches common payment-API practice; the entry cap bounds
    # memory if clients mint endless unique keys.
    idempotency_ttl_seconds: int = _env_int(
        "IDEMPOTENCY_TTL_SECONDS", 86_400)
    idempotency_max_entries: int = _env_int(
        "IDEMPOTENCY_MAX_ENTRIES", 10_000)


settings = Settings()
