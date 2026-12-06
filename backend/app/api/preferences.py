"""Routes for specs/001-portuguese-novel-reader/contracts/openapi.yaml: preferences.

The theme lives apart from the reading position: saving it never touches
``reading_position``.
"""

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from app.deps import DbDep
from app.persistence import preferences as store

router = APIRouter(prefix="/api/preferences", tags=["preferences"])


class Preferences(BaseModel):
    theme: Literal["light", "night"]


@router.get("", response_model=Preferences)
def get_preferences(conn: DbDep) -> Preferences:
    return Preferences(theme=store.get_theme(conn))  # type: ignore[arg-type]


@router.put("", response_model=Preferences)
def put_preferences(body: Preferences, conn: DbDep) -> Preferences:
    store.set_theme(conn, body.theme)
    conn.commit()
    return body
