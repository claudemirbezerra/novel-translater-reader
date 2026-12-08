"""Routes for specs/001-portuguese-novel-reader/contracts/openapi.yaml: works."""

import sqlite3

from fastapi import APIRouter
from pydantic import BaseModel

from app.api.position import Position, to_position
from app.deps import DbDep, ProvidersDep
from app.domain import chapter_lookup as lookup
from app.domain import works as flow
from app.errors import ApiError
from app.persistence import position as position_store
from app.persistence import works as store

router = APIRouter(prefix="/api/works", tags=["works"])
chapter_requests_router = APIRouter(tags=["works"])


class OpenWorkRequest(BaseModel):
    source_url: str


class ChapterSummary(BaseModel):
    id: str
    title: str
    title_pt: str | None = None
    order_index: int


class WorkSummary(BaseModel):
    id: str
    source_url: str
    source_title: str | None = None
    title_pt: str | None = None
    position: Position | None = None


class Work(BaseModel):
    id: str
    source_url: str
    source_title: str | None = None
    title_pt: str | None = None
    already_existed: bool
    chapters: list[ChapterSummary]
    chapters_incomplete: bool = False
    position: Position | None = None


def _to_work(conn: sqlite3.Connection, record: store.WorkRecord, *, already_existed: bool) -> Work:
    return Work(
        id=record.id,
        source_url=record.source_url,
        source_title=record.source_title,
        title_pt=record.title_pt,
        already_existed=already_existed,
        chapters_incomplete=record.chapters_incomplete == 1,
        position=to_position(position_store.get(conn, record.id)),
        chapters=[
            ChapterSummary(
                id=c.id,
                title=c.title,
                title_pt=c.title_pt,
                order_index=c.order_index,
            )
            for c in record.chapters
        ],
    )


@router.get("", response_model=list[WorkSummary])
def list_works(conn: DbDep) -> list[WorkSummary]:
    return [
        WorkSummary(
            id=w.id,
            source_url=w.source_url,
            source_title=w.source_title,
            title_pt=w.title_pt,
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
def get_work(work_id: str, conn: DbDep, providers: ProvidersDep) -> Work:
    record = flow.get_work(conn, providers, work_id)
    if record is None:
        raise ApiError(404, "not_found", "Obra não encontrada.")
    return _to_work(conn, record, already_existed=True)


class ChapterRequest(BaseModel):
    query: str
    work_id: str | None = None
    source_url: str | None = None


class ChapterRequestResult(BaseModel):
    matches: list[ChapterSummary]
    work: Work | None = None
    message: str | None = None


@chapter_requests_router.post(
    "/api/chapter-requests",
    response_model=ChapterRequestResult,
    response_model_exclude_none=True,
)
def request_chapter(
    body: ChapterRequest, conn: DbDep, providers: ProvidersDep
) -> ChapterRequestResult:
    has_work = bool(body.work_id)
    has_url = bool(body.source_url)
    if has_work == has_url:
        raise ApiError(
            400,
            "invalid_request",
            "Informe exatamente um de work_id ou source_url.",
        )
    try:
        if body.work_id is not None:
            result = lookup.lookup_by_work(conn, providers, body.work_id, body.query)
        else:
            assert body.source_url is not None
            result = lookup.lookup_by_source_url(
                conn, providers, body.source_url, body.query
            )
    except lookup.BlankQuery as exc:
        raise ApiError(400, "invalid_request", "Informe o capítulo que deseja abrir.") from exc
    except lookup.WorkNotFound as exc:
        raise ApiError(404, "not_found", "Obra não encontrada.") from exc
    except flow.InvalidUrl as exc:
        raise ApiError(
            422, "invalid_url", "Esse endereço não é válido. Informe um endereço http ou https."
        ) from exc
    except flow.PageUnreachable as exc:
        raise ApiError(
            502, "unreachable", "Não foi possível abrir essa página agora. Tente de novo."
        ) from exc

    return ChapterRequestResult(
        matches=[
            ChapterSummary(
                id=m.id,
                title=m.title,
                title_pt=m.title_pt,
                order_index=m.order_index,
            )
            for m in result.matches
        ],
        work=(
            _to_work(conn, result.work, already_existed=True) if result.work is not None else None
        ),
        message=result.message,
    )
