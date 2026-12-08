"""Secrets stay out of the repository.

Constitution VIII: provider keys live in environment variables and are never committed.
This checks, without any network:

- ``.env.example`` lists the expected variables once each and holds no real value;
- Git's *effective* ignore result: ``.env`` is ignored and ``.env.example`` is not;
- no env file other than the example is tracked, or ever was in any commit of the history
  this checkout has (a shallow clone, as CI often makes, cannot answer, so that one test skips);
- no tracked text file holds a key-shaped literal.

The literal scan is a heuristic for the usual provider key shapes. It narrows the risk;
it does not prove a secret is absent, so keep the real keys in the environment.
"""

import re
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
    "LLM_TIMEOUT_SECONDS",
    "SEARCH_API_URL",
    "SEARCH_API_KEY",
    "FRONTEND_ORIGINS",
}
# Only non-secret defaults may carry a value in the example
# (Vite origins, plus a generous local-model read timeout).
ALLOWED_VALUES = {
    "FRONTEND_ORIGINS": (
        "http://localhost:5173,http://127.0.0.1:5173,"
        "http://localhost:5174,http://127.0.0.1:5174"
    ),
    "LLM_TIMEOUT_SECONDS": "600",
}

# Shapes of real credentials: an `sk-` key, a long bearer token, or a quoted key assignment.
SECRET_PATTERNS = [
    re.compile(r"\bsk-[A-Za-z0-9_-]{16,}"),
    re.compile(r"Bearer\s+[A-Za-z0-9._~+/-]{20,}"),
    re.compile(r"(?i)\b(api[_-]?key|secret|token)\b\s*[=:]\s*[\"'][A-Za-z0-9_\-./+]{16,}[\"']"),
]
# Lockfiles carry integrity hashes, not credentials.
SKIPPED_NAMES = {"uv.lock", "package-lock.json"}
GIT_MISSING = shutil.which("git") is None


def parse_assignments(text: str) -> list[tuple[str, str]]:
    """Every ``KEY=value`` line, in order. A line that is neither blank, a comment, nor an
    assignment with a name is rejected, so nothing slips past the checks below."""
    assignments: list[tuple[str, str]] = []
    for number, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        key, separator, value = line.partition("=")
        if not separator or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key.strip()):
            raise ValueError(f"line {number} is not a KEY=value assignment: {raw!r}")
        assignments.append((key.strip(), value.strip()))
    return assignments


def duplicate_keys(assignments: list[tuple[str, str]]) -> list[str]:
    seen: set[str] = set()
    repeated: list[str] = []
    for key, _ in assignments:
        if key in seen and key not in repeated:
            repeated.append(key)
        seen.add(key)
    return repeated


def secret_hits(text: str) -> list[str]:
    return [m.group(0) for pattern in SECRET_PATTERNS for m in pattern.finditer(text)]


def _git(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args], cwd=ROOT, capture_output=True, text=True, check=False
    )


def _git_checkout_or_skip() -> None:
    if GIT_MISSING:
        pytest.skip("git is not installed")
    if _git("rev-parse", "--git-dir").returncode != 0:
        pytest.skip("not a git checkout")


def history_is_complete() -> bool:
    """True only when Git can say the clone is not shallow. A shallow clone lacks older
    commits, so an old ``.env`` could hide there; an unanswered question counts as shallow."""
    result = _git("rev-parse", "--is-shallow-repository")
    return result.returncode == 0 and result.stdout.strip() == "false"


def _is_env_file(path: str) -> bool:
    name = Path(path).name
    return name == ".env" or name.startswith(".env.")


# ------------------------------------------------------------------ the parser itself


def test_parser_keeps_every_assignment_in_order() -> None:
    parsed = parse_assignments("# note\nA=1\n\nB=\nA=2\n")

    assert parsed == [("A", "1"), ("B", ""), ("A", "2")]


def test_a_repeated_key_is_reported_even_when_the_last_value_is_empty() -> None:
    parsed = parse_assignments("LLM_API_KEY=real-secret\nLLM_API_KEY=\n")

    assert duplicate_keys(parsed) == ["LLM_API_KEY"]


@pytest.mark.parametrize("text", ["LLM_API_KEY", "=value", "two words=1", "1KEY=a"])
def test_a_malformed_line_is_rejected(text: str) -> None:
    with pytest.raises(ValueError):
        parse_assignments(text)


# Built at run time so this file holds no key-shaped literal of its own.
_FAKE = "x" * 24


@pytest.mark.parametrize(
    "text",
    [
        "key = " + "sk" + "-" + _FAKE,
        "Authorization: " + "Bearer" + " " + _FAKE,
        "api_key" + " = " + '"' + _FAKE + '"',
        "TOKEN" + ": " + "'" + _FAKE + "'",
    ],
)
def test_the_scan_recognizes_key_shaped_literals(text: str) -> None:
    assert secret_hits(text)


@pytest.mark.parametrize(
    "text",
    [
        "LLM_API_KEY=",
        "api_key = settings.llm_api_key",
        "task-management-system-with-a-long-name",
        'headers = {"Authorization": f"Bearer {token}"}',
    ],
)
def test_the_scan_leaves_ordinary_text_alone(text: str) -> None:
    assert secret_hits(text) == []


def _fake_git(output: str, returncode: int = 0):
    def run(*_args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(["git"], returncode, stdout=output, stderr="")

    return run


@pytest.mark.parametrize(
    ("output", "returncode", "complete"),
    [
        ("false\n", 0, True),
        ("true\n", 0, False),  # a shallow clone
        ("", 129, False),  # a git too old to know the question
        ("something else\n", 0, False),
    ],
)
def test_only_a_clone_git_calls_complete_counts_as_whole_history(
    monkeypatch: pytest.MonkeyPatch, output: str, returncode: int, complete: bool
) -> None:
    monkeypatch.setattr(f"{__name__}._git", _fake_git(output, returncode))

    assert history_is_complete() is complete


# ------------------------------------------------------------------ .env.example


def test_example_lists_every_variable_of_the_quickstart_once() -> None:
    assignments = parse_assignments(EXAMPLE.read_text(encoding="utf-8"))

    assert duplicate_keys(assignments) == []
    assert {key for key, _ in assignments} == EXPECTED_KEYS


def test_example_holds_no_real_value() -> None:
    assignments = parse_assignments(EXAMPLE.read_text(encoding="utf-8"))

    filled = {key: value for key, value in assignments if value}

    assert filled == ALLOWED_VALUES


# ------------------------------------------------------------------ Git, as it really behaves


@pytest.mark.parametrize("name", [".env", ".env.local", ".env.production"])
def test_git_ignores_env_files(name: str) -> None:
    _git_checkout_or_skip()

    # --no-index judges the rules alone, even when the file is already tracked.
    result = _git("check-ignore", "--no-index", "-q", name)

    assert result.returncode == 0, f"{name} is not ignored by the effective .gitignore rules"


def test_git_does_not_ignore_the_example() -> None:
    _git_checkout_or_skip()

    result = _git("check-ignore", "--no-index", "-q", ".env.example")

    assert result.returncode == 1, ".env.example must stay trackable"


def test_no_env_file_other_than_the_example_is_tracked() -> None:
    _git_checkout_or_skip()

    tracked = [path for path in _git("ls-files").stdout.splitlines() if _is_env_file(path)]

    assert tracked == [".env.example"]


def test_no_env_file_other_than_the_example_was_ever_committed() -> None:
    _git_checkout_or_skip()
    if not history_is_complete():
        pytest.skip("shallow clone: older commits are missing, so the history cannot be checked")

    # Every path touched by any commit on any branch, including files since deleted.
    log = _git("log", "--all", "--name-only", "--pretty=format:")
    assert log.returncode == 0, log.stderr
    ever = {path for path in log.stdout.splitlines() if path and _is_env_file(path)}

    assert ever <= {".env.example"}, f"env files in the history: {sorted(ever - {'.env.example'})}"


def test_no_tracked_text_file_holds_a_key_shaped_literal() -> None:
    _git_checkout_or_skip()

    offenders: dict[str, list[str]] = {}
    for path in _git("ls-files").stdout.splitlines():
        file = ROOT / path
        if file.name in SKIPPED_NAMES or not file.is_file():
            continue
        try:
            text = file.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue  # binary file
        hits = secret_hits(text)
        if hits:
            offenders[path] = hits

    assert not offenders, f"key-shaped literals in tracked files: {sorted(offenders)}"
