"""Pytest fixtures providing isolated temporary SQLite databases and Flask test clients."""

import os
import pytest

os.environ.setdefault("STYLELANE_SKIP_DEFAULT_APP", "true")

from app import create_app
from config import TestConfig


@pytest.fixture()
def app(tmp_path):
    db_file = tmp_path / "test_stylelane.db"

    class IsolatedTestConfig(TestConfig):
        SQLITE_DB_PATH = str(db_file)
        UPLOAD_FOLDER = str(tmp_path / "uploads")

    application = create_app(IsolatedTestConfig)
    yield application


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def db(app):
    return app.extensions["db"]


def login_as(client, username: str, password: str):
    return client.post(
        "/login",
        data={"username": username, "password": password},
        follow_redirects=True,
    )
