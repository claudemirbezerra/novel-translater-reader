"""Routes for specs/001-portuguese-novel-reader/contracts/openapi.yaml: works."""

import sqlite3

from fastapi import APIRouter
from pydantic import BaseModel

from app.api.position import Position, to_position
from app.deps import DbDep, ProvidersDep
from app.domain import works as flow
from app.errors import ApiError
from app.persistence import position as position_store
from app.persistence import works as store

router = APIRouter(prefix="/api/works", tags=["works"])


class OpenWorkRequest(BaseModel):
    source_url: str


class ChapterSummary(BaseModel):
    id: str
    title: str
    order_index: int


class WorkSummary(BaseModel):
    id: str
    source_url: str
    position: Position | None = None


class Work(BaseModel):
    id: str
    source_url: str
    already_existed: bool
    chapters: list[ChapterSummary]
    position: Position | None = None


def _to_work(conn: sqlite3.Connection, record: store.WorkRecord, *, already_existed: bool) -> Work:
    return Work(
        id=record.id,
        source_url=record.source_url,
        already_existed=already_existed,
        position=to_position(position_store.get(conn, record.id)),
        chapters=[
            ChapterSummary(id=c.id, title=c.title, order_index=c.order_index)
            for c in record.chapters
        ],
    )


@router.get("", response_model=list[WorkSummary])
def list_works(conn: DbDep) -> list[WorkSummary]:
    return [
        WorkSummary(
            id=w.id,
            source_url=w.source_url,
            position=to_position(position_store.get(conn, w.id)),
        )
        for w in store.list_all(conn)
    ]


@router.post("", response_model=Work)
def open_work(body: OpenWorkRequest, conn: DbDep, providers: ProvidersDep) -> Work:
    try:
        opened = flow.open_work(conn, providers, body.source_url)
    except flow.InvalidUrl as exc:
        raise ApiError(
            422, "invalid_url", "Esse endereço não é válido. Informe um endereço http ou https."
        ) from exc
    except flow.PageUnreachable as exc:
        raise ApiError(
            502, "unreachable", "Não foi possível abrir essa página agora. Tente de novo."
        ) from exc
    except flow.NoChapters as exc:
        raise ApiError(
            422, "no_chapters", "Essa página não apresenta uma lista de capítulos."
        ) from exc
    return _to_work(conn, opened.work, already_existed=opened.already_existed)


@router.get("/{work_id}", response_model=Work)
def get_work(work_id: str, conn: DbDep) -> Work:
    record = store.get(conn, work_id)
    if record is None:
        raise ApiError(404, "not_found", "Obra não encontrada.")
    return _to_work(conn, record, already_existed=True)
