"""Application configuration for StyleLane."""

import os
from dotenv import load_dotenv

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))


def _str_to_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


class Config:
    """Base configuration loaded from environment variables."""

    APP_NAME = "StyleLane"
    SECRET_KEY = os.environ.get("SECRET_KEY", "stylelane-dev-secret-key-change-in-prod")
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"

    # Database selection: 'sqlite' or 'dynamodb'
    DB_BACKEND = os.environ.get("DB_BACKEND", "sqlite").strip().lower()
    SQLITE_DB_PATH = os.environ.get(
        "SQLITE_DB_PATH",
        os.path.join(BASE_DIR, "stylelane.db"),
    )
    if not os.path.isabs(SQLITE_DB_PATH):
        SQLITE_DB_PATH = os.path.join(BASE_DIR, SQLITE_DB_PATH)

    # AWS General
    AWS_REGION = os.environ.get("AWS_REGION", "us-east-1")
    AWS_ACCESS_KEY_ID = os.environ.get("AWS_ACCESS_KEY_ID") or None
    AWS_SECRET_ACCESS_KEY = os.environ.get("AWS_SECRET_ACCESS_KEY") or None

    # DynamoDB
    DYNAMODB_TABLE_PREFIX = os.environ.get("DYNAMODB_TABLE_PREFIX", "stylelane_")
    DYNAMODB_ENDPOINT_URL = os.environ.get("DYNAMODB_ENDPOINT_URL") or None

    # SNS
    SNS_ENABLED = _str_to_bool(os.environ.get("SNS_ENABLED"), False)
    SNS_TOPIC_ARN = os.environ.get("SNS_TOPIC_ARN", "")

    # S3 (Optional product image uploads)
    S3_ENABLED = _str_to_bool(os.environ.get("S3_ENABLED"), False)
    S3_BUCKET_NAME = os.environ.get("S3_BUCKET_NAME", "")
    UPLOAD_FOLDER = os.path.join(BASE_DIR, "static", "images", "uploads")
    ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif"}
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # 5 MB


class TestConfig(Config):
    """Testing configuration using isolated SQLite database."""

    TESTING = True
    DB_BACKEND = "sqlite"
    SNS_ENABLED = False
    S3_ENABLED = False
    SECRET_KEY = "test-secret-key"
