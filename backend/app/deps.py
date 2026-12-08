"""Shared FastAPI dependencies: settings, providers, and a SQLite connection."""

import sqlite3
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Request

from app.config import Settings
from app.persistence.db import connect
from app.providers.fetch import HttpPageFetch
from app.providers.language import HeuristicLanguageId
from app.providers.llm import ChatCompletionsLlm
from app.providers.ports import LanguageId, Llm, PageFetch, WebSearch
from app.providers.search import SerperWebSearch
from app.providers.unconfigured import UnconfiguredLlm, UnconfiguredWebSearch


@dataclass
class Providers:
    llm: Llm
    search: WebSearch
    fetch: PageFetch
    language: LanguageId


def default_providers(settings: Settings) -> Providers:
    """Real adapters where the environment configures them, else a clear failure.

    The page fetcher and the language detector need no secret, so they are
    always the real ones. Model and search stay unconfigured until keys exist.
    """
    llm: Llm = UnconfiguredLlm()
    if settings.llm_base_url and settings.llm_api_key and settings.llm_model:
        llm = ChatCompletionsLlm(
            base_url=settings.llm_base_url,
            api_key=settings.llm_api_key,
            model=settings.llm_model,
            timeout=settings.llm_timeout_seconds,
        )
    search: WebSearch = UnconfiguredWebSearch()
    if settings.search_api_url and settings.search_api_key:
        search = SerperWebSearch(url=settings.search_api_url, api_key=settings.search_api_key)
    return Providers(
        llm=llm,
        search=search,
        fetch=HttpPageFetch(),
        language=HeuristicLanguageId(),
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
