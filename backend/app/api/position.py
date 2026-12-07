"""Route for specs/001-portuguese-novel-reader/contracts/openapi.yaml: reading position.

``PUT /api/works/{work_id}/position`` stores the chapter and paragraph the reader
reached. It never calls the model or fetches the source page. The saved position
comes back from ``GET /api/works`` and ``GET /api/works/{work_id}``.
"""

from fastapi import APIRouter
from pydantic import BaseModel, Field, StrictInt

from app.deps import DbDep
from app.errors import ApiError
from app.persistence import position as store
from app.persistence import works

router = APIRouter(prefix="/api/works", tags=["position"])


class Position(BaseModel):
    chapter_id: str
    paragraph_index: StrictInt = Field(ge=0)


def to_position(record: store.PositionRecord | None) -> Position | None:
    if record is None:
        return None
    return Position(chapter_id=record.chapter_id, paragraph_index=record.paragraph_index)


@router.put("/{work_id}/position", response_model=Position)
def put_position(work_id: str, body: Position, conn: DbDep) -> Position:
    if works.get(conn, work_id) is None:
        raise ApiError(404, "not_found", "Obra não encontrada.")
    try:
        saved = store.save(conn, work_id, body.chapter_id, body.paragraph_index)
    except store.ChapterNotInWork as exc:
        raise ApiError(404, "not_found", "Capítulo não encontrado nesta obra.") from exc
    conn.commit()
    return Position(chapter_id=saved.chapter_id, paragraph_index=saved.paragraph_index)
