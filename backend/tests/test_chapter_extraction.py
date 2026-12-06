"""Chapter-link extraction from one HTML page. Pure function, no network."""

from app.domain.chapters import ChapterLink, extract_chapter_links

BASE = "https://novels.test/series/x"


def titles(html: str, base: str = BASE) -> list[str]:
    return [c.title for c in extract_chapter_links(html, base)]


def test_returns_titles_and_absolute_urls_in_document_order() -> None:
    html = """
    <ul>
      <li><a href="/series/x/chapter-3">Three</a></li>
      <li><a href="chapter-2">Two</a></li>
      <li><a href="https://novels.test/series/x/chapter-1">One</a></li>
    </ul>"""

    assert extract_chapter_links(html, BASE + "/") == [
        ChapterLink(title="Three", url="https://novels.test/series/x/chapter-3"),
        ChapterLink(title="Two", url="https://novels.test/series/x/chapter-2"),
        ChapterLink(title="One", url="https://novels.test/series/x/chapter-1"),
    ]


def test_collapses_whitespace_and_nested_markup_in_a_title() -> None:
    html = """
    <a href="/c/1">  Chapter
        <span>1</span>\u3000 : The   start </a>
    <a href="/c/2"><b>Chapter 2</b></a>"""

    assert titles(html) == ["Chapter 1 : The start", "Chapter 2"]


def test_the_same_chapter_listed_twice_keeps_one_entry_at_its_first_place() -> None:
    html = """
    <a href="/c/1">Start reading</a>
    <a href="/c/1">Chapter 1: The beginning</a>
    <a href="/c/2">Chapter 2</a>
    <a href="/c/3#end">Chapter 3</a>
    <a href="/c/3">Chapter 3</a>"""

    assert titles(html) == ["Chapter 1: The beginning", "Chapter 2", "Chapter 3"]


def test_drops_non_http_empty_and_fragment_only_anchors() -> None:
    html = """
    <a href="mailto:a@b.test">mail</a>
    <a href="tel:123">call</a>
    <a href="javascript:go()">js</a>
    <a href="data:text/html,x">data</a>
    <a href="#top">top</a>
    <a href="">empty href</a>
    <a>no href</a>
    <a href="/c/9"></a>
    <a href="/c/10">   </a>
    <a href="/c/1">One</a>
    <a href="/c/2">Two</a>"""

    assert titles(html) == ["One", "Two"]


def test_ignores_scripts_styles_and_comments_in_the_markup() -> None:
    html = """
    <script>var s = '<a href="/c/8">fake</a>';</script>
    <style>a { color: red }</style>
    <!-- <a href="/c/9">commented</a> -->
    <a href="/c/1">One</a><a href="/c/2">Two</a>"""

    assert titles(html) == ["One", "Two"]


def test_tolerates_unclosed_and_misnested_tags() -> None:
    html = """
    <ul><li><a href="/c/1">One</a>
        <li><a href="/c/2">Two
        <li><a href="/c/3">Three</a></ul>
    <p>unclosed <b>bold <a href="/c/4">Four</a>"""

    assert titles(html) == ["One", "Two", "Three", "Four"]


def test_chrome_links_do_not_join_the_chapter_cluster_by_position() -> None:
    html = """
    <header><a href="/c/1">Continue reading</a></header>
    <div class="login"><a href="/c/2">log in</a></div>
    <a href="/c/1">One</a>
    <a href="/c/2">Two</a>
    <a href="/c/3">Three</a>"""

    assert titles(html) == ["One", "Two", "Three"]


def test_a_table_of_contents_inside_a_nav_is_still_found() -> None:
    html = """
    <nav aria-label="Table of contents">
      <a href="/series/x/chapter-1">One</a>
      <a href="/series/x/chapter-2">Two</a>
    </nav>"""

    assert titles(html) == ["One", "Two"]


def test_picks_the_chapter_cluster_over_a_bigger_cluster_of_other_links() -> None:
    reviews = "".join(f'<a href="/reviews/{900 - n * 7 + (n % 3) * 50}">Review {n}</a>' for n in range(10))
    chapters = "".join(f'<a href="/episodes/{100 + n}">Episode {n}</a>' for n in range(1, 6))

    assert titles(reviews + chapters) == [f"Episode {n}" for n in range(1, 6)]


def test_a_numbered_sequence_without_chapter_words_is_a_sequence() -> None:
    html = "".join(f'<a href="/n1234ab/{n}/">Scene {n}</a>' for n in range(1, 5))

    assert titles(html) == ["Scene 1", "Scene 2", "Scene 3", "Scene 4"]


def test_chapter_words_in_other_languages_count() -> None:
    html = """
    <a href="/v/abc">第1話 失恋</a>
    <a href="/v/def">第2話 不運</a>
    <a href="/v/ghi">第3話 魔導</a>"""

    assert titles(html) == ["第1話 失恋", "第2話 不運", "第3話 魔導"]


def test_links_to_the_same_page_with_another_query_are_not_chapters() -> None:
    html = """
    <a href="/series/x?page=2">2</a><a href="/series/x?page=3">3</a>
    <a href="/series/x?sort=new">new</a>"""

    assert titles(html) == []


def test_no_sequence_means_an_empty_list() -> None:
    assert titles("<p>Hello</p>") == []
    assert titles("") == []
    assert titles('<a href="/c/1">Only one</a>') == []
    assert titles('<a href="/about">About</a><a href="/terms">Terms</a>') == []


def test_a_malformed_link_does_not_break_the_page() -> None:
    html = """
    <a href="http://[bad">broken</a>
    <a href="/c/1">One</a><a href="/c/2">Two</a>"""

    assert titles(html) == ["One", "Two"]


def _links(prefix: str, label: str, numbers: tuple[int, ...]) -> str:
    return "".join(f'<a href="{prefix}{n}">{label} {n}</a>' for n in numbers)


def test_chapter_words_beat_a_bigger_numbered_cluster_of_unrelated_links() -> None:
    chapters = _links("/series/x/chapter-", "Chapter", (1, 2))
    users = _links("/users/", "User", (1, 2, 3))

    assert titles(chapters + users) == ["Chapter 1", "Chapter 2"]
    assert titles(users + chapters) == ["Chapter 1", "Chapter 2"]


def test_a_numbered_cluster_under_the_submitted_page_beats_one_elsewhere() -> None:
    scenes = _links("/series/x/", "Scene", (1, 2))
    other_series = _links("/series/other/", "Other", (1, 2, 3, 4))
    users = _links("/users/", "User", (1, 2, 3))

    assert titles(other_series + users + scenes) == ["Scene 1", "Scene 2"]


def test_an_unrelated_numbered_cluster_is_still_used_when_it_is_the_only_one() -> None:
    # The list may live on another path of the same site (or a mirror after a redirect).
    assert titles(_links("/read/", "Scene", (1, 2, 3))) == ["Scene 1", "Scene 2", "Scene 3"]


def test_chapters_of_two_works_with_numeric_ids_are_never_mixed() -> None:
    mine = _links("/works/100/chapter-", "Mine", (1, 2))
    theirs = _links("/works/200/chapter-", "Theirs", (1, 2, 3))

    # The submitted page is work 100, whichever list comes first and whichever is bigger.
    page = "https://novels.test/works/100"
    assert [c.title for c in extract_chapter_links(theirs + mine, page)] == ["Mine 1", "Mine 2"]
    assert [c.title for c in extract_chapter_links(mine + theirs, page)] == ["Mine 1", "Mine 2"]


def test_a_cluster_never_spans_two_numeric_folders() -> None:
    a = _links("/works/100/chapter-", "A", (1, 2))
    b = _links("/works/200/chapter-", "B", (1, 2))

    got = [c.title for c in extract_chapter_links(a + b, "https://novels.test/elsewhere")]

    assert got in (["A 1", "A 2"], ["B 1", "B 2"])