"""Shared fixtures: temporary SQLite and in-memory fakes. No network, no model."""

import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.config import Settings
from app.deps import Providers
from app.main import create_app
from app.persistence.db import connect, init_db
from app.providers.fakes import FakeLanguageId, FakeLlm, FakePageFetch, FakeWebSearch

TEST_ORIGIN = "http://localhost:5173"


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    path = tmp_path / "reader.sqlite3"
    init_db(path)
    return path


@pytest.fixture
def db(db_path: Path) -> Iterator[sqlite3.Connection]:
    conn = connect(db_path)
    try:
        yield conn
    finally:
        conn.close()


@pytest.fixture
def settings(db_path: Path) -> Settings:
    # _env_file=None keeps a real .env (with real keys) out of the suite.
    return Settings(
        _env_file=None,
        database_path=db_path,
        frontend_origins=TEST_ORIGIN,
    )


@pytest.fixture
def llm() -> FakeLlm:
    return FakeLlm()


@pytest.fixture
def search() -> FakeWebSearch:
    return FakeWebSearch()


@pytest.fixture
def fetch() -> FakePageFetch:
    return FakePageFetch()


@pytest.fixture
def language() -> FakeLanguageId:
    return FakeLanguageId()


@pytest.fixture
def providers(
    llm: FakeLlm, search: FakeWebSearch, fetch: FakePageFetch, language: FakeLanguageId
) -> Providers:
    return Providers(llm=llm, search=search, fetch=fetch, language=language)


@pytest.fixture
def app(settings: Settings, providers: Providers) -> FastAPI:
    return create_app(settings, providers)


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client
