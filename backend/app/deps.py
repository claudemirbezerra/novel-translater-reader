"""Shared FastAPI dependencies: settings, providers, and a SQLite connection."""

import sqlite3
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Request

from app.config import Settings
from app.persistence.db import connect
from app.providers.ports import LanguageId, Llm, PageFetch, WebSearch
from app.providers.unconfigured import (
    UnconfiguredLanguageId,
    UnconfiguredLlm,
    UnconfiguredPageFetch,
    UnconfiguredWebSearch,
)


@dataclass
class Providers:
    llm: Llm
    search: WebSearch
    fetch: PageFetch
    language: LanguageId


def default_providers(settings: Settings) -> Providers:
    """Real adapters are wired here by the stories that implement them."""
    return Providers(
        llm=UnconfiguredLlm(),
        search=UnconfiguredWebSearch(),
        fetch=UnconfiguredPageFetch(),
        language=UnconfiguredLanguageId(),
    )


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_providers(request: Request) -> Providers:
    return request.app.state.providers


def get_db(request: Request) -> Iterator[sqlite3.Connection]:
    conn = connect(request.app.state.settings.database_path)
    try:
        yield conn
    finally:
        conn.close()


SettingsDep = Annotated[Settings, Depends(get_settings)]
ProvidersDep = Annotated[Providers, Depends(get_providers)]
DbDep = Annotated[sqlite3.Connection, Depends(get_db)]
