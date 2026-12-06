"""Main-text extraction drops document chrome, including <head>."""

from app.domain.extract_text import extract_main_text, split_paragraphs


def test_document_title_is_not_part_of_the_chapter() -> None:
    html = """
    <html>
      <head><title>Rodya the Hammer - Chapter 1</title><meta charset="utf-8"></head>
      <body>
        <header>Site menu</header>
        <article>
          <p>Rodja walked into the forge.</p>
          <p>The hammer rang once against the anvil.</p>
        </article>
        <footer>© novels.test</footer>
      </body>
    </html>
    """
    text = extract_main_text(html)
    assert "Rodya the Hammer - Chapter 1" not in text
    assert "Site menu" not in text
    assert split_paragraphs(text) == [
        "Rodja walked into the forge.",
        "The hammer rang once against the anvil.",
    ]
