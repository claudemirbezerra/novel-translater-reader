"""Confirm a model-made title against what the web search actually returns.

The model can produce a plausible title that was never published. A title is
only confirmed when it shows up in the title or snippet of an organic result
for its own search. The check is deliberately simple and a little strict: an
obscure novel with no result that names it is treated as unconfirmed.
"""

import re
import unicodedata
from collections.abc import Sequence

from app.providers.ports import SearchResult

# A subtitle usually follows one of these. Result titles often cut it off.
_SUBTITLE_SEPARATORS = re.compile(r"[：:｜|―—－\-~〜～（(【\[「『]")
_MIN_MAIN_PART = 4


def _squash(text: str) -> str:
    """Letters and digits only, width-folded and case-folded.

    Spacing, punctuation, and the dots between katakana words do not matter.
    """
    folded = unicodedata.normalize("NFKC", text).casefold()
    return "".join(ch for ch in folded if ch.isalnum())


def title_confirmed(title: str, results: Sequence[SearchResult]) -> bool:
    full = _squash(title)
    if not full:
        return False
    # Results may show only the main part of a long title.
    main = _squash(_SUBTITLE_SEPARATORS.split(title, maxsplit=1)[0])
    use_main = len(main) >= _MIN_MAIN_PART
    # Each result title and each snippet is checked on its own, so a title
    # cannot be assembled from pieces of unrelated results.
    for result in results:
        for text in (result.title, result.snippet or ""):
            squashed = _squash(text)
            if full in squashed or (use_main and main in squashed):
                return True
    return False
