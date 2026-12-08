"""Unit tests for organic original-title extraction (no LLM, no network)."""

from app.domain.original_name import extract_original_titles
from app.providers.ports import SearchResult

RODYA = "鉄槌のロージャ ～フラレた後のファンタジー～"
RODYA_SHORT = "鉄槌のロージャ"


def test_verbatim_cjk_span_in_snippet_is_a_candidate() -> None:
    results = [
        SearchResult(
            title="Rodya the Hammer - Novel Updates",
            url="https://nu.test/rodya",
            snippet=f"Original name: {RODYA} is a fantasy novel.",
        )
    ]
    assert extract_original_titles("Rodya the hammer", results) == [RODYA]


def test_cjk_span_in_result_title_alone_is_enough() -> None:
    results = [SearchResult(title=f"{RODYA} | Kakuyomu", url="https://k.test")]
    assert extract_original_titles("Rodya the hammer", results) == [RODYA]


def test_hangul_span_is_accepted() -> None:
    title = "로디아 더 해머"
    results = [SearchResult(title=f"{title} - namu", url="https://n.test", snippet="web novel")]
    assert extract_original_titles("Rodya", results) == [title]


def test_marker_phrase_allows_a_latin_original() -> None:
    results = [
        SearchResult(
            title="About the book",
            url="https://a.test",
            snippet="original title: The Hammer of Rodya | more",
        )
    ]
    assert extract_original_titles("Rodya the hammer", results) == ["The Hammer of Rodya"]


def test_typed_title_echoed_back_is_not_a_candidate() -> None:
    results = [
        SearchResult(
            title="Rodya the hammer original name",
            url="https://a.test",
            snippet="People search for Rodya the hammer a lot.",
        )
    ]
    assert extract_original_titles("Rodya the hammer", results) == []


def test_phrase_original_name_alone_is_not_a_candidate() -> None:
    results = [SearchResult(title="original name", url="https://a.test", snippet="original name")]
    assert extract_original_titles("Rodya", results) == []


def test_single_script_character_is_not_enough() -> None:
    results = [SearchResult(title="鉄 alone", url="https://a.test")]
    assert extract_original_titles("Rodya", results) == []


def test_prefix_candidate_yields_to_the_longer_one() -> None:
    results = [
        SearchResult(title=RODYA_SHORT, url="https://a.test"),
        SearchResult(title=RODYA, url="https://b.test", snippet=f"Also {RODYA}"),
    ]
    assert extract_original_titles("Rodya the hammer", results) == [RODYA]


def test_two_non_prefix_candidates_are_both_kept_in_order() -> None:
    other = "ハンマーの少年"
    results = [
        SearchResult(title=RODYA_SHORT, url="https://a.test"),
        SearchResult(title=other, url="https://b.test"),
    ]
    assert extract_original_titles("hammer", results) == [RODYA_SHORT, other]


def test_candidates_are_not_assembled_across_results() -> None:
    """Half a title in one result and the rest in another must not become one title."""
    results = [
        SearchResult(title="鉄槌の", url="https://a.test"),
        SearchResult(title="ロージャ", url="https://b.test"),
    ]
    # Each span has ≥2 script chars? 鉄槌の has 3; ロージャ has 4. They stay separate.
    titles = extract_original_titles("Rodya", results)
    assert "鉄槌のロージャ" not in titles
    assert titles == ["鉄槌の", "ロージャ"]
