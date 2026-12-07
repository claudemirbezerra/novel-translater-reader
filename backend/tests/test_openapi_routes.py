"""The routes the app serves are exactly the routes of the OpenAPI contract.

The contract is specs/001-portuguese-novel-reader/contracts/openapi.yaml. Frontend
and backend meet only there, so a route added, renamed, or dropped on one side
only must fail here, and that includes a route hidden from FastAPI's own schema
(``include_in_schema=False``) that is still callable.

The app side is read from the routes the app really serves, not from the schema
it publishes. FastAPI groups included routers behind a wrapper, so the walk below
unwraps it. An unrecognized kind of route fails the test on purpose: silently
skipping it would let a callable endpoint escape the comparison.
"""

from collections.abc import Iterator
from pathlib import Path

import yaml
from fastapi import APIRouter, FastAPI
from fastapi.routing import APIRoute
from starlette.routing import BaseRoute, Route

CONTRACT = (
    Path(__file__).resolve().parents[2]
    / "specs"
    / "001-portuguese-novel-reader"
    / "contracts"
    / "openapi.yaml"
)
# Every operation key OpenAPI 3.0 allows in a path item.
HTTP_METHODS = {"get", "put", "post", "delete", "options", "head", "patch", "trace"}
# FastAPI's own documentation pages, added as plain Starlette routes. Not product routes.
FRAMEWORK_PATHS = {"/openapi.json", "/docs", "/docs/oauth2-redirect", "/redoc"}


def _contract_routes() -> set[tuple[str, str]]:
    paths = yaml.safe_load(CONTRACT.read_text(encoding="utf-8"))["paths"]
    return {
        (method.upper(), path)
        for path, item in paths.items()
        for method in item
        if method in HTTP_METHODS
    }


def _served(routes: list[BaseRoute]) -> Iterator[tuple[str, set[str]]]:
    """(path, methods) of every endpoint, whether or not it is in the published schema."""
    for route in routes:
        if isinstance(route, APIRoute):
            yield route.path, set(route.methods)
        elif hasattr(route, "effective_route_contexts"):
            # A router included in the app: its endpoints carry the full prefixed path.
            for endpoint in route.effective_route_contexts():
                yield endpoint.path, set(endpoint.methods)
        elif isinstance(route, Route) and route.path in FRAMEWORK_PATHS:
            continue
        else:
            raise AssertionError(
                f"unrecognized route {type(route).__name__} at {getattr(route, 'path', '?')}: "
                "teach this test how to read it, so the endpoint is compared"
            )


def _app_routes(app: FastAPI) -> set[tuple[str, str]]:
    return {
        (method, path)
        for path, methods in _served(app.routes)
        for method in methods
        if method.lower() in HTTP_METHODS
    }


def test_the_contract_file_is_found_and_lists_routes() -> None:
    assert CONTRACT.is_file()
    assert len(_contract_routes()) >= 9


def test_every_route_of_the_contract_is_served(app: FastAPI) -> None:
    missing = _contract_routes() - _app_routes(app)

    assert not missing, f"in the contract but not served: {sorted(missing)}"


def test_the_app_serves_no_route_the_contract_does_not_describe(app: FastAPI) -> None:
    extra = _app_routes(app) - _contract_routes()

    assert not extra, f"served but not in the contract: {sorted(extra)}"


def test_a_callable_route_hidden_from_the_schema_is_still_compared(app: FastAPI) -> None:
    """``include_in_schema=False`` hides a route from /openapi.json, not from callers."""

    @app.get("/api/secret-direct", include_in_schema=False)
    def direct() -> dict[str, str]:
        return {}

    router = APIRouter()

    @router.get("/api/secret-included", include_in_schema=False)
    def included() -> dict[str, str]:
        return {}

    app.include_router(router)

    extra = _app_routes(app) - _contract_routes()

    assert extra == {("GET", "/api/secret-direct"), ("GET", "/api/secret-included")}
    assert "/api/secret-direct" not in app.openapi()["paths"]
    assert "/api/secret-included" not in app.openapi()["paths"]


def test_an_unrecognized_kind_of_route_fails_instead_of_being_skipped(app: FastAPI) -> None:
    app.mount("/static-files", app=lambda scope, receive, send: None)

    try:
        _app_routes(app)
    except AssertionError as error:
        assert "unrecognized route" in str(error)
    else:
        raise AssertionError("a mounted app slipped past the comparison")
