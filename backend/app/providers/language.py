"""Language-id adapter: decide whether chapter text is already Portuguese.

The detector is deterministic and has no network. Scripts that mark Japanese,
Korean or Chinese text as non-Portuguese win first. Otherwise a small set of
Portuguese function words is compared with English ones; Portuguese wins only
when it is clearly ahead. Ambiguous Latin text returns False so the literary
path runs rather than treating a foreign chapter as already done.
"""

from __future__ import annotations

import re

_CJK_OR_HANGUL = re.compile(
    "[\u3040-\u30ff\u31f0-\u31ff\u3400-\u4dbf\u4e00-\u9fff\uff66-\uff9f"
    "\u1100-\u11ff\u3130-\u318f\ua960-\ua97f\uac00-\ud7af\ud7b0-\ud7ff]"
)
_WORD = re.compile(r"[A-Za-zÀ-ÖØ-öø-ÿ]+")

_PT = frozenset(
    """
    a o os as um uma uns umas de do da dos das em no na nos nas
    que e é para por com sem como mais menos muito muita muitos muitas
    não sim se ao à aos às pelo pela pelos pelas este esta estes estas
    esse essa esses essas aquele aquela aqueles aquelas ele ela eles elas
    eu tu você vocês nós lhe lhes foi ser estar ter haver quando onde
    porque porque pois então também já só até entre sobre depois antes
    capítulo capítulos
    """.split()
)

_EN = frozenset(
    """
    the a an of to in on for and or but with without as more less very
    not yes if he she they we you i it this that these those was were
    be being been have has had from into onto over under after before
    when where because then also already only until between about chapter
    chapters
    """.split()
)


class HeuristicLanguageId:
    """Marks text as Portuguese when Latin Portuguese cues clearly dominate."""

    def is_portuguese(self, text: str) -> bool:
        sample = text.strip()
        if not sample:
            return False
        if _CJK_OR_HANGUL.search(sample):
            return False
        words = [w.lower() for w in _WORD.findall(sample)]
        if not words:
            return False
        pt = sum(1 for w in words if w in _PT)
        en = sum(1 for w in words if w in _EN)
        # Need a clear Portuguese lead over English function words.
        return pt >= 3 and pt > en * 1.5
