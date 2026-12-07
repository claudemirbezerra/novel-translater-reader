"""Versioned prompts. The prompt files in this folder are product artifacts.

A prompt's version is its file name without the extension. Changing the text
means adding a new file with the next version, never editing a shipped one in
place, so a stored reading can say which prompt produced it.
"""

from dataclasses import dataclass
from functools import cache
from pathlib import Path

PROMPTS_DIR = Path(__file__).parent

LITERARY = "literary_pt_v2"
TITLE_IDENTIFY = "title_identify_v1"
TITLE_TRANSLATE = "title_translate_v1"


@dataclass(frozen=True)
class Prompt:
    version: str
    text: str


@cache
def load_prompt(version: str) -> Prompt:
    path = PROMPTS_DIR / f"{version}.md"
    return Prompt(version=version, text=path.read_text(encoding="utf-8"))
