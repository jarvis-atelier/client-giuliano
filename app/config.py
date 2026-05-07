import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
INSTANCE_DIR = BASE_DIR / "instance"


def _bool(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


class BaseConfig:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-change-me")
    BASE_URL = os.environ.get("BASE_URL", "http://localhost:5000")

    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        f"sqlite:///{(INSTANCE_DIR / 'giuliano.db').as_posix()}",
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
    }

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = "Lax"

    WTF_CSRF_TIME_LIMIT = 60 * 60 * 4

    MAIL_SERVER = os.environ.get("MAIL_SERVER", "localhost")
    MAIL_PORT = int(os.environ.get("MAIL_PORT", "1025"))
    MAIL_USE_TLS = _bool("MAIL_USE_TLS", False)
    MAIL_USE_SSL = _bool("MAIL_USE_SSL", False)
    MAIL_USERNAME = os.environ.get("MAIL_USERNAME")
    MAIL_PASSWORD = os.environ.get("MAIL_PASSWORD")
    MAIL_DEFAULT_SENDER = os.environ.get(
        "MAIL_DEFAULT_SENDER", "AutoBit <noreply@autobit.pe>"
    )
    MAIL_SUPPRESS_SEND = _bool("MAIL_SUPPRESS_SEND", False)

    # Payments — PMV ships with a SIMULATED checkout (no real gateway).
    # The real Perú gateway (Culqi/Yape/Niubiz) lands post-PMV; the MP_*
    # placeholders below are kept only so legacy env files don't crash.
    COMMISSION_PCT = float(os.environ.get("COMMISSION_PCT", "0.07"))
    MP_ACCESS_TOKEN = os.environ.get("MP_ACCESS_TOKEN", "")
    MP_WEBHOOK_SECRET = os.environ.get("MP_WEBHOOK_SECRET", "")

    # Locale — Perú PMV.
    LANG = os.environ.get("LANG", "es-PE")
    CURRENCY_CODE = os.environ.get("CURRENCY_CODE", "PEN")
    CURRENCY_SYMBOL = os.environ.get("CURRENCY_SYMBOL", "S/")
    PHONE_CC = os.environ.get("PHONE_CC", "+51")

    NOMINATIM_USER_AGENT = os.environ.get(
        "NOMINATIM_USER_AGENT", "autobit-pmv/0.1"
    )

    UPLOAD_MAX_MB = int(os.environ.get("UPLOAD_MAX_MB", "5"))
    MAX_CONTENT_LENGTH = UPLOAD_MAX_MB * 1024 * 1024

    BEHIND_PROXY = _bool("BEHIND_PROXY", False)

    RATELIMIT_STORAGE_URI = "memory://"
    RATELIMIT_DEFAULT = "300 per hour"

    # Bottom-nav sizing — exposed so server-rendered emails / partials can reference if needed
    BOTTOM_NAV_HEIGHT = 68
    HEADER_HEIGHT = 56


class DevConfig(BaseConfig):
    DEBUG = True
    TESTING = False
    SESSION_COOKIE_SECURE = False
    REMEMBER_COOKIE_SECURE = False
    SEND_FILE_MAX_AGE_DEFAULT = 0
    TEMPLATES_AUTO_RELOAD = True


class TestConfig(BaseConfig):
    DEBUG = False
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    WTF_CSRF_ENABLED = False
    MAIL_SUPPRESS_SEND = True
    SESSION_COOKIE_SECURE = False
    REMEMBER_COOKIE_SECURE = False
    RATELIMIT_ENABLED = False


class ProdConfig(BaseConfig):
    DEBUG = False
    TESTING = False
    SESSION_COOKIE_SECURE = True
    REMEMBER_COOKIE_SECURE = True
    PREFERRED_URL_SCHEME = "https"


class TestRateLimitedConfig(TestConfig):
    """Dedicated config for security tests that exercise rate-limit."""

    RATELIMIT_ENABLED = True
    RATELIMIT_STORAGE_URI = "memory://"


config_map = {
    "dev": DevConfig,
    "test": TestConfig,
    "test-ratelimit": TestRateLimitedConfig,
    "prod": ProdConfig,
}
