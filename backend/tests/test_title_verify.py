"""Does a search result confirm the title the model produced?"""

import pytest

from app.domain.title_verify import title_confirmed
from app.providers.ports import SearchResult


def results(*texts: str) -> list[SearchResult]:
    return [SearchResult(title=t, url=f"https://s{i}.test") for i, t in enumerate(texts)]


def snippets(*texts: str) -> list[SearchResult]:
    return [SearchResult(title="x", url=f"https://s{i}.test", snippet=t) for i, t in enumerate(texts)]


def test_title_in_a_result_title_or_snippet() -> None:
    assert title_confirmed("ロディア・ザ・ハンマー", results("【DISC】ロディア・ザ・ハンマー 第1章"))
    assert title_confirmed("ロディア・ザ・ハンマー", snippets("連載中: ロディア・ザ・ハンマー"))


def test_no_results_or_unrelated_results_do_not_confirm() -> None:
    assert not title_confirmed("ロディア・ザ・ハンマー", [])
    assert not title_confirmed("ロディア・ザ・ハンマー", results("Warhammer", "USCIS Employer Data"))


def test_a_title_split_across_unrelated_results_does_not_confirm() -> None:
    assert not title_confirmed("ABCD EFGH", results("ABCD", "EFGH"))
    assert not title_confirmed("ABCD EFGH", snippets("ABCD", "EFGH"))
    # Not even across the title and the snippet of the same result.
    split = [SearchResult(title="ABCD", url="https://s.test", snippet="EFGH")]
    assert not title_confirmed("ABCD EFGH", split)


def test_a_close_but_different_title_does_not_confirm() -> None:
    real = results("ロディア・ザ・ハンマー：フラれてから始まるファンタジー")
    assert not title_confirmed("ハンマーのロディア", real)


@pytest.mark.parametrize(
    "title, text",
    [
        ("ロディア・ザ・ハンマー", "ロディア ザ ハンマー"),  # separators do not matter
        ("ROD-1 The Hammer", "rod 1 the hammer!"),  # case and punctuation do not matter
        ("ロディア", "ロディア"),  # full-width and half-width forms match
        ("로디아 더 해머", "로디아더해머 웹소설"),  # spacing does not matter
    ],
)
def test_matching_ignores_case_spacing_punctuation_and_width(title: str, text: str) -> None:
    assert title_confirmed(title, results(text))


def test_a_long_title_is_confirmed_by_its_main_part_when_results_cut_the_subtitle() -> None:
    title = "ロディア・ザ・ハンマー：フラれてから始まるファンタジー"
    assert title_confirmed(title, results("ロディア・ザ・ハンマー | カクヨム"))


def test_a_short_main_part_is_not_enough_on_its_own() -> None:
    # "魔王" is 2 characters: too weak to confirm a longer title.
    assert not title_confirmed("魔王：勇者の物語", results("魔王 とは"))
    # A short title still confirms when the full title is present.
    assert title_confirmed("魔王", results("魔王 とは"))


def test_an_empty_title_confirms_nothing() -> None:
    assert not title_confirmed("", results("anything"))
    assert not title_confirmed("・・・", results("anything"))
