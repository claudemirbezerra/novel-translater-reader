"""Secrets stay out of the repository: ``.env`` is ignored and ``.env.example`` is empty.

Constitution VIII: provider keys live in environment variables and are never committed.
"""

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
EXAMPLE = ROOT / ".env.example"
EXPECTED_KEYS = {
    "LLM_API_KEY",
    "LLM_BASE_URL",
    "LLM_MODEL",
    "SEARCH_API_URL",
    "SEARCH_API_KEY",
    "FRONTEND_ORIGINS",
}
# Only the development origin of the frontend may carry a value in the example.
ALLOWED_VALUES = {"FRONTEND_ORIGINS": "http://localhost:5173"}


def _example_values() -> dict[str, str]:
    values: dict[str, str] = {}
    for line in EXAMPLE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        key, _, value = line.partition("=")
        values[key.strip()] = value.strip()
    return values


def test_example_lists_every_variable_of_the_quickstart() -> None:
    assert set(_example_values()) == EXPECTED_KEYS


def test_example_holds_no_real_value() -> None:
    values = _example_values()

    filled = {key: value for key, value in values.items() if value}

    assert filled == ALLOWED_VALUES


def test_gitignore_ignores_env_files_but_keeps_the_example() -> None:
    lines = {line.strip() for line in (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()}

    assert ".env" in lines
    assert "!.env.example" in lines


@pytest.mark.skipif(shutil.which("git") is None, reason="git is not installed")
def test_no_env_file_other_than_the_example_is_tracked() -> None:
    result = subprocess.run(
        ["git", "ls-files"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        pytest.skip("not a git checkout")

    tracked = [
        path
        for path in result.stdout.splitlines()
        if Path(path).name == ".env" or Path(path).name.startswith(".env.")
    ]

    assert tracked == [".env.example"]
