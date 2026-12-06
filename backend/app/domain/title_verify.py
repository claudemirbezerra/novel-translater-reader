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
    haystack = _squash(" ".join(f"{r.title} {r.snippet or ''}" for r in results))
    full = _squash(title)
    if not full or not haystack:
        return False
    if full in haystack:
        return True
    # Results may show only the main part of a long title.
    main = _squash(_SUBTITLE_SEPARATORS.split(title, maxsplit=1)[0])
    return len(main) >= _MIN_MAIN_PART and main in haystack
