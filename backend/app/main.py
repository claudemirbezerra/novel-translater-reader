"""FastAPI application: JSON errors, CORS limited to FRONTEND_ORIGINS, SQLite."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import chapters, discoveries, position, preferences, works
from app.config import Settings
from app.deps import Providers, default_providers
from app.errors import install_error_handlers
from app.persistence.db import init_db


def create_app(
    settings: Settings | None = None,
    providers: Providers | None = None,
) -> FastAPI:
    settings = settings or Settings()
    providers = providers or default_providers(settings)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        init_db(settings.database_path)
        yield

    app = FastAPI(title="Leitor de novels", version="0.1.0", lifespan=lifespan)
    app.state.settings = settings
    app.state.providers = providers

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST", "PUT"],
        allow_headers=["Content-Type"],
    )
    install_error_handlers(app)
    app.include_router(discoveries.router)
    app.include_router(works.router)
    app.include_router(works.chapter_requests_router)
    app.include_router(chapters.router)
    app.include_router(position.router)
    app.include_router(preferences.router)
    return app


app = create_app()
