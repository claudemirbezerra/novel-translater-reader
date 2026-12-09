"""Routes for specs/001-portuguese-novel-reader/contracts/openapi.yaml: preferences.

Theme and chapter list order live apart from the reading position: saving them
never touches ``reading_position``.
"""

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from app.deps import DbDep
from app.errors import ApiError
from app.persistence import preferences as store

router = APIRouter(prefix="/api/preferences", tags=["preferences"])


class Preferences(BaseModel):
    theme: Literal["light", "night"]
    chapter_sort: Literal["source", "reversed"]


@router.get("", response_model=Preferences)
def get_preferences(conn: DbDep) -> Preferences:
    return Preferences(
        theme=store.get_theme(conn),  # type: ignore[arg-type]
        chapter_sort=store.get_chapter_sort(conn),  # type: ignore[arg-type]
    )


@router.put("", response_model=Preferences)
def put_preferences(body: Preferences, conn: DbDep) -> Preferences:
    try:
        store.set_preferences(conn, theme=body.theme, chapter_sort=body.chapter_sort)
    except ValueError as exc:
        raise ApiError(422, "invalid_request", "Preferência inválida.") from exc
    conn.commit()
    return body
