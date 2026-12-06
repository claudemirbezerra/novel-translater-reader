"""Language-id adapter: decide whether chapter text is already Portuguese.

Deterministic, no network. Japanese/Korean/Chinese scripts always win as
non-Portuguese. For Latin text, Portuguese-specific evidence (exclusive
function words and orthography) must beat English/Spanish cues. Short
chapters can still qualify when the Portuguese markers are clear; ambiguous
Latin defaults to False so the literary path runs.
"""

from __future__ import annotations

import re
import unicodedata

_CJK_OR_HANGUL = re.compile(
    "[\u3040-\u30ff\u31f0-\u31ff\u3400-\u4dbf\u4e00-\u9fff\uff66-\uff9f"
    "\u1100-\u11ff\u3130-\u318f\ua960-\ua97f\uac00-\ud7af\ud7b0-\ud7ff]"
)
_WORD = re.compile(r"[A-Za-zÀ-ÖØ-öø-ÿ]+")
_PT_ORTHO = re.compile(r"[ãõÃÕ]|ç|Ç|\bnh|\blh|ção|ções|ões", re.IGNORECASE)

# Strong Portuguese signals (rare or different in English/Spanish).
_PT_STRONG = frozenset(
    """
    não voce você voces vocês tambem também entao então
    capitulo capítulo capitulos capítulos pelo pela pelos pelas
    uns umas lhe lhes pois aqui ali ja já só ate até
    esta está estão sao são foi foram sera será
    numa numas nestes nestas daquele daquela daqueles daquelas
    """.split()
)

_PT_WEAK = frozenset(
    """
    a o os as um uma de do da dos das em no na nos nas
    que e para por com sem como mais menos muito muita muitos muitas
    se ao à aos às este esta estes estas esse essa esses essas
    aquele aquela aqueles aquelas ele ela eles elas eu tu nos nós
    ser estar ter haver quando onde porque depois antes entre sobre
    """.split()
)

_EN = frozenset(
    """
    the a an of to in on for and or but with without as more less very
    not yes if he she they we you i it this that these those was were
    be being been have has had from into onto over under after before
    when where because then also already only until between about chapter
    chapters its their them him her his my our your
    """.split()
)

_ES = frozenset(
    """
    el los las una del al muy tambien entonces usted ustedes
    estos estas fue fueron despues
    """.split()
)


def _fold(word: str) -> str:
    decomposed = unicodedata.normalize("NFD", word.lower())
    return "".join(c for c in decomposed if unicodedata.category(c) != "Mn")


_PT_STRONG_FOLD = frozenset(_fold(w) for w in _PT_STRONG)
_PT_WEAK_FOLD = frozenset(_fold(w) for w in _PT_WEAK)
_EN_FOLD = frozenset(_fold(w) for w in _EN)
_ES_FOLD = frozenset(_fold(w) for w in _ES)


class HeuristicLanguageId:
    """Marks text as Portuguese when Portuguese-specific evidence dominates."""

    def is_portuguese(self, text: str) -> bool:
        sample = text.strip()
        if not sample:
            return False
        if _CJK_OR_HANGUL.search(sample):
            return False

        words = [w.lower() for w in _WORD.findall(sample)]
        if not words:
            return False

        strong = sum(1 for w in words if w in _PT_STRONG or _fold(w) in _PT_STRONG_FOLD)
        weak = sum(1 for w in words if _fold(w) in _PT_WEAK_FOLD)
        en = sum(1 for w in words if _fold(w) in _EN_FOLD)
        es = sum(
            1
            for w in words
            if _fold(w) in _ES_FOLD and _fold(w) not in _PT_STRONG_FOLD
        )
        ortho = 1 if _PT_ORTHO.search(sample) else 0
        evidence = strong + ortho

        if en > 0 and evidence == 0:
            return False
        if es > evidence and strong == 0:
            return False

        # Short Portuguese lines: strong cues win; otherwise a couple of weak
        # Portuguese function words with no English/Spanish markers still count
        # (e.g. "Ela entrou em casa.").
        if len(words) <= 12:
            if evidence >= 1 and en == 0 and es <= evidence:
                return True
            return evidence == 0 and en == 0 and es == 0 and weak >= 2

        return evidence >= 2 and evidence + weak > en * 1.5 and evidence >= es
