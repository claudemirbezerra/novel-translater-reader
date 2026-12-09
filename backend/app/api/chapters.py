"""Routes for reading one chapter: GET /api/works/{work_id}/chapters/{chapter_id}."""

import logging

from fastapi import APIRouter, Query
from pydantic import BaseModel

from app.deps import DbDep, ProvidersDep
from app.domain import reading as flow
from app.errors import ApiError

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/works", tags=["chapters"])


class ChapterReading(BaseModel):
    id: str
    work_id: str
    title: str
    title_pt: str | None = None
    order_index: int
    paragraphs: list[str]
    served_from_cache: bool
    source_was_portuguese: bool
    prompt_version: str | None = None
    warning: str | None = None


@router.get("/{work_id}/chapters/{chapter_id}", response_model=ChapterReading)
def read_chapter(
    work_id: str,
    chapter_id: str,
    conn: DbDep,
    providers: ProvidersDep,
    refresh: bool = Query(False),
) -> ChapterReading:
    try:
        result = flow.read_chapter(
            conn, providers, work_id, chapter_id, refresh=refresh
        )
    except flow.ChapterNotFound as exc:
        raise ApiError(404, "not_found", "Capítulo não encontrado.") from exc
    except flow.ChapterEmpty as exc:
        raise ApiError(
            422,
            "chapter_empty",
            "Este capítulo não tem texto legível.",
        ) from exc
    except flow.GenerationFailed as exc:
        logger.exception("chapter generation failed: %s", exc)
        raise ApiError(
            502,
            "unreachable",
            "Não foi possível preparar a leitura deste capítulo agora. Tente de novo.",
        ) from exc
    # Display title matches Capítulos: title_pt ?? source title.
    display_title = result.chapter.title_pt or result.chapter.title
    return ChapterReading(
        id=result.chapter.id,
        work_id=result.work_id,
        title=display_title,
        title_pt=result.chapter.title_pt,
        order_index=result.chapter.order_index,
        paragraphs=result.paragraphs,
        served_from_cache=result.served_from_cache,
        source_was_portuguese=result.source_was_portuguese,
        prompt_version=result.prompt_version,
        warning=result.warning,
    )
