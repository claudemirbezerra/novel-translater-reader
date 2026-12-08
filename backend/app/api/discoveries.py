"""Routes for specs/001-portuguese-novel-reader/contracts/openapi.yaml: discoveries."""

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from app.deps import DbDep, ProvidersDep
from app.domain import discovery as flow
from app.errors import ApiError

router = APIRouter(prefix="/api/discoveries", tags=["discoveries"])

Outcome = Literal["single", "ambiguous", "unrecognized", "no_published_title", "empty_title"]


class DiscoveryRequest(BaseModel):
    title: str


class SelectionRequest(BaseModel):
    candidate_id: str


class DiscoveryCandidate(BaseModel):
    id: str
    original_title: str


class Site(BaseModel):
    rank: int
    title: str
    url: str
    snippet: str | None = None


class SearchErrorBody(BaseModel):
    message: str


class Discovery(BaseModel):
    id: str
    outcome: Outcome
    candidates: list[DiscoveryCandidate]
    selected_candidate_id: str | None = None
    sites: list[Site]
    target_language: str | None = None
    search_error: SearchErrorBody | None = None
    notice: str | None = None


def _to_response(result: flow.DiscoveryResult) -> Discovery:
    record = result.record
    return Discovery(
        id=record.id,
        target_language=record.target_language,
        outcome=record.outcome,  # type: ignore[arg-type]
        candidates=[
            DiscoveryCandidate(id=c.id, original_title=c.original_title) for c in record.candidates
        ],
        selected_candidate_id=record.selected_candidate_id,
        sites=[
            Site(rank=s.rank, title=s.title, url=s.url, snippet=s.snippet) for s in record.sites
        ],
        search_error=(
            SearchErrorBody(message=result.search_error) if result.search_error else None
        ),
        notice=result.notice,
    )


@router.post("", response_model=Discovery, response_model_exclude_none=True)
def create_discovery(body: DiscoveryRequest, conn: DbDep, providers: ProvidersDep) -> Discovery:
    result = flow.create_discovery(conn, providers, body.title)
    return _to_response(result)


@router.post(
    "/{discovery_id}/selection", response_model=Discovery, response_model_exclude_none=True
)
def select_discovery_candidate(
    discovery_id: str, body: SelectionRequest, conn: DbDep, providers: ProvidersDep
) -> Discovery:
    try:
        result = flow.select_candidate(conn, providers, discovery_id, body.candidate_id)
    except flow.DiscoveryNotFound as exc:
        raise ApiError(404, "not_found", "Consulta não encontrada.") from exc
    except flow.SelectionConflict as exc:
        raise ApiError(
            409, "conflict", "Essa escolha não vale para esta consulta."
        ) from exc
    return _to_response(result)


@router.post(
    "/{discovery_id}/sites", response_model=Discovery, response_model_exclude_none=True
)
def search_discovery_sites(
    discovery_id: str, conn: DbDep, providers: ProvidersDep
) -> Discovery:
    try:
        result = flow.search_sites(conn, providers, discovery_id)
    except flow.DiscoveryNotFound as exc:
        raise ApiError(404, "not_found", "Consulta não encontrada.") from exc
    except flow.SelectionConflict as exc:
        raise ApiError(
            409, "conflict", "Escolha uma novel antes de procurar os sites."
        ) from exc
    return _to_response(result)
