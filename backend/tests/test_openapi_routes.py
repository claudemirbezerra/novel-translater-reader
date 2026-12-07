"""The routes the app serves are exactly the routes of the OpenAPI contract.

The contract is specs/001-portuguese-novel-reader/contracts/openapi.yaml. Frontend
and backend meet only there, so a route added, renamed, or dropped on one side
only must fail here. FastAPI's own documentation routes are not part of the product.
"""

from pathlib import Path

import yaml
from fastapi import FastAPI

CONTRACT = (
    Path(__file__).resolve().parents[2]
    / "specs"
    / "001-portuguese-novel-reader"
    / "contracts"
    / "openapi.yaml"
)
# Every operation key OpenAPI 3.0 allows in a path item.
HTTP_METHODS = {"get", "put", "post", "delete", "options", "head", "patch", "trace"}


def _routes(paths: dict[str, dict[str, object]]) -> set[tuple[str, str]]:
    return {
        (method.upper(), path)
        for path, item in paths.items()
        for method in item
        if method in HTTP_METHODS
    }


def _contract_routes() -> set[tuple[str, str]]:
    return _routes(yaml.safe_load(CONTRACT.read_text(encoding="utf-8"))["paths"])


def _app_routes(app: FastAPI) -> set[tuple[str, str]]:
    # The schema FastAPI builds from the routers it serves; it leaves out its own
    # documentation pages (/docs, /redoc, /openapi.json).
    return _routes(app.openapi()["paths"])

def test_the_contract_file_is_found_and_lists_routes() -> None:
    assert CONTRACT.is_file()
    assert len(_contract_routes()) >= 9


def test_every_route_of_the_contract_is_served(app: FastAPI) -> None:
    missing = _contract_routes() - _app_routes(app)

    assert not missing, f"in the contract but not served: {sorted(missing)}"


def test_the_app_serves_no_route_the_contract_does_not_describe(app: FastAPI) -> None:
    extra = _app_routes(app) - _contract_routes()

    assert not extra, f"served but not in the contract: {sorted(extra)}"
