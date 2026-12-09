"""Model-output validator for a literary chapter reading.

A rejected answer is never stored. Hard rejects: invalid JSON, wrong paragraph
count, empty paragraph, length far off the source. Soft glossary slips
(duplicate keys, reinvented Portuguese forms) are repaired in place.
"""

import json

import pytest

from app.domain.reading_validation import ValidationError, validate_model_reading


SOURCE = (
    "Rodja walked into the forge.\n\n"
    "The hammer rang once against the anvil."
)
SOURCE_PARAS = [
    "Rodja walked into the forge.",
    "The hammer rang once against the anvil.",
]


def _ok_payload(**overrides: object) -> dict:
    data: dict = {
        "paragraphs": [
            "Ródjia entrou na forja.",
            "O martelo ecoou uma vez contra a bigorna.",
        ],
        "glossary": [
            {
                "source_form": "Rodja",
                "portuguese_form": "Ródjia",
                "original_shown": True,
            }
        ],
    }
    data.update(overrides)
    return data


def test_faithful_one_to_one_output_passes() -> None:
    result = validate_model_reading(
        json.dumps(_ok_payload(), ensure_ascii=False),
        source_paragraphs=SOURCE_PARAS,
        existing_glossary={},
    )

    assert result.paragraphs == _ok_payload()["paragraphs"]
    assert result.glossary_updates[0].source_form == "Rodja"
    assert result.glossary_updates[0].portuguese_form == "Ródjia"
    assert result.glossary_updates[0].original_shown is True


def test_invalid_json_is_rejected() -> None:
    with pytest.raises(ValidationError, match="JSON"):
        validate_model_reading(
            "not json at all",
            source_paragraphs=SOURCE_PARAS,
            existing_glossary={},
        )


def test_json_wrapped_in_prose_or_fence_is_accepted() -> None:
    payload = _ok_payload()
    body = json.dumps(payload, ensure_ascii=False)

    for raw in (
        f"Aqui vai a tradução:\n{body}\nPronto.",
        f"```json\n{body}\n```",
        f"Segue:\n```\n{body}\n```\nfim",
    ):
        result = validate_model_reading(
            raw,
            source_paragraphs=SOURCE_PARAS,
            existing_glossary={},
        )
        assert result.paragraphs == payload["paragraphs"]


def test_too_few_paragraphs_is_rejected() -> None:
    payload = _ok_payload(paragraphs=["Só um parágrafo."])

    with pytest.raises(ValidationError, match="paragraph count"):
        validate_model_reading(
            json.dumps(payload, ensure_ascii=False),
            source_paragraphs=SOURCE_PARAS,
            existing_glossary={},
        )


def test_over_split_paragraphs_are_joined_to_match_source() -> None:
    payload = _ok_payload(
        paragraphs=[
            "Ródjia entrou na forja.",
            "Olhou ao redor.",
            "O martelo ecoou uma vez contra a bigorna.",
        ]
    )

    result = validate_model_reading(
        json.dumps(payload, ensure_ascii=False),
        source_paragraphs=SOURCE_PARAS,
        existing_glossary={},
    )

    assert result.paragraphs == [
        "Ródjia entrou na forja.",
        "Olhou ao redor. O martelo ecoou uma vez contra a bigorna.",
    ]


def test_single_source_paragraph_over_split_is_joined() -> None:
    payload = {
        "paragraphs": ["Ródjia entrou.", "Na forja silenciosa."],
        "glossary": [],
    }

    result = validate_model_reading(
        json.dumps(payload, ensure_ascii=False),
        source_paragraphs=["Rodja walked into the forge."],
        existing_glossary={},
    )

    assert result.paragraphs == ["Ródjia entrou. Na forja silenciosa."]


def test_empty_paragraph_is_rejected() -> None:
    payload = _ok_payload(paragraphs=["Ródjia entrou na forja.", "   "])

    with pytest.raises(ValidationError, match="empty"):
        validate_model_reading(
            json.dumps(payload, ensure_ascii=False),
            source_paragraphs=SOURCE_PARAS,
            existing_glossary={},
        )


def test_paragraph_far_shorter_than_source_is_rejected() -> None:
    # Need sources long enough that low bound stays above a one-word reply
    # after MIN_LENGTH_RATIO and LENGTH_SLACK.
    long_source = [
        "Rodja walked slowly into the forge and looked at every tool on the wall "
        "before he touched the cold iron of the hammer, then turned toward the "
        "bellows and the rack of tongs that lined the far side of the room.",
        "The hammer rang once against the anvil and the sound filled the room "
        "while sparks jumped across the dark floor toward the open door.",
    ]
    payload = _ok_payload(paragraphs=["Ok.", "Ok."])

    with pytest.raises(ValidationError, match="length|ratio|shorter|longer"):
        validate_model_reading(
            json.dumps(payload, ensure_ascii=False),
            source_paragraphs=long_source,
            existing_glossary={},
        )


def test_paragraph_far_longer_than_source_is_rejected() -> None:
    short_source = ["Hi.", "Bye."]
    # Must exceed SHORT_SOURCE_MAX_ABS (160), not only the ratio band.
    bulk = (
        "This is a very long invented paragraph that has nothing to do with the "
        "source greeting and keeps going far past any reasonable expansion, adding "
        "still more filler so the absolute short-source ceiling also rejects it."
    )
    assert len(bulk) > 160
    payload = {
        "paragraphs": [bulk, bulk],
        "glossary": [],
    }

    with pytest.raises(
        ValidationError, match=r"length.*source=\d+.*translated=\d+"
    ):
        validate_model_reading(
            json.dumps(payload, ensure_ascii=False),
            source_paragraphs=short_source,
            existing_glossary={},
        )


def test_short_source_may_expand_to_a_full_portuguese_sentence() -> None:
    payload = {
        "paragraphs": [
            "Ele assentiu em silêncio, sem ousar contradizer o mestre da forja."
        ],
        "glossary": [],
    }
    assert len(payload["paragraphs"][0]) == 66

    result = validate_model_reading(
        json.dumps(payload, ensure_ascii=False),
        source_paragraphs=["はい。"],
        existing_glossary={},
    )
    assert len(result.paragraphs) == 1


def test_literary_cjk_style_expansion_within_new_band_passes() -> None:
    # Dense short source → fluent Portuguese can legitimately grow several times.
    source = ["彼は静かに部屋へ入った。"]
    payload = {
        "paragraphs": [
            "Ele entrou no quarto em silêncio, com o cuidado de quem não queria "
            "acordar ninguém na casa."
        ],
        "glossary": [],
    }

    result = validate_model_reading(
        json.dumps(payload, ensure_ascii=False),
        source_paragraphs=source,
        existing_glossary={},
    )

    assert len(result.paragraphs) == 1


def test_malformed_glossary_rows_are_skipped() -> None:
    payload = _ok_payload(
        glossary=[
            {"source_form": "Rodja"},  # missing portuguese_form
            "not-an-object",
            {
                "source_form": "Hammer",
                "portuguese_form": "Martelo",
                "original_shown": True,
            },
        ]
    )

    result = validate_model_reading(
        json.dumps(payload, ensure_ascii=False),
        source_paragraphs=SOURCE_PARAS,
        existing_glossary={},
    )

    assert len(result.glossary_updates) == 1
    assert result.glossary_updates[0].source_form == "Hammer"


def test_glossary_original_shown_missing_or_string_is_coerced() -> None:
    payload = _ok_payload(
        glossary=[
            {
                "source_form": "Rodja",
                "portuguese_form": "Ródjia",
                # original_shown omitted
            }
        ]
    )
    # json.dumps drops nothing if key absent — build explicitly
    payload["glossary"] = [
        {"source_form": "Rodja", "portuguese_form": "Ródjia"}
    ]

    result = validate_model_reading(
        json.dumps(payload, ensure_ascii=False),
        source_paragraphs=SOURCE_PARAS,
        existing_glossary={},
    )
    assert result.glossary_updates[0].original_shown is False

    payload["glossary"] = [
        {
            "source_form": "Hammer",
            "portuguese_form": "Martelo",
            "original_shown": "true",
        }
    ]
    result = validate_model_reading(
        json.dumps(payload, ensure_ascii=False),
        source_paragraphs=SOURCE_PARAS,
        existing_glossary={},
    )
    assert result.glossary_updates[0].original_shown is True


def test_glossary_update_that_changes_existing_portuguese_form_keeps_stored() -> None:
    payload = _ok_payload(
        glossary=[
            {
                "source_form": "Rodja",
                "portuguese_form": "Ródia",  # different from the stored form
                "original_shown": True,
            }
        ]
    )

    result = validate_model_reading(
        json.dumps(payload, ensure_ascii=False),
        source_paragraphs=SOURCE_PARAS,
        existing_glossary={"Rodja": "Ródjia"},
    )

    assert len(result.glossary_updates) == 1
    assert result.glossary_updates[0].portuguese_form == "Ródjia"
    assert result.glossary_updates[0].original_shown is True


def test_duplicate_source_form_in_the_same_answer_keeps_first() -> None:
    payload = _ok_payload(
        glossary=[
            {
                "source_form": "Rodja",
                "portuguese_form": "Ródjia",
                "original_shown": True,
            },
            {
                "source_form": "Rodja",
                "portuguese_form": "Ródia",
                "original_shown": False,
            },
        ]
    )

    result = validate_model_reading(
        json.dumps(payload, ensure_ascii=False),
        source_paragraphs=SOURCE_PARAS,
        existing_glossary={},
    )

    assert len(result.glossary_updates) == 1
    assert result.glossary_updates[0].portuguese_form == "Ródjia"
    assert result.glossary_updates[0].original_shown is True


def test_glossary_may_flip_original_shown_without_changing_form() -> None:
    payload = _ok_payload(
        glossary=[
            {
                "source_form": "Rodja",
                "portuguese_form": "Ródjia",
                "original_shown": True,
            }
        ]
    )

    result = validate_model_reading(
        json.dumps(payload, ensure_ascii=False),
        source_paragraphs=SOURCE_PARAS,
        existing_glossary={"Rodja": "Ródjia"},
    )

    assert result.glossary_updates[0].portuguese_form == "Ródjia"
    assert result.glossary_updates[0].original_shown is True


def test_substantial_cjk_residue_is_rejected() -> None:
    leftover = (
        "ロッドジャは鍛冶屋に入った。"
        "ハンマーが金床に一度響いた。"
    )
    payload = _ok_payload(
        paragraphs=[leftover, "O martelo ecoou uma vez contra a bigorna."],
        glossary=[],
    )

    with pytest.raises(ValidationError, match="source-script"):
        validate_model_reading(
            json.dumps(payload, ensure_ascii=False),
            source_paragraphs=SOURCE_PARAS,
            existing_glossary={},
        )


def test_portuguese_with_parenthetical_original_is_accepted() -> None:
    payload = _ok_payload(
        paragraphs=[
            "Ródjia (ロッドジャ) entrou na forja.",
            "O martelo ecoou uma vez contra a bigorna.",
        ],
        glossary=[
            {
                "source_form": "ロッドジャ",
                "portuguese_form": "Ródjia",
                "original_shown": True,
            }
        ],
    )

    result = validate_model_reading(
        json.dumps(payload, ensure_ascii=False),
        source_paragraphs=SOURCE_PARAS,
        existing_glossary={},
    )

    assert "Ródjia" in result.paragraphs[0]


def test_hangul_residue_block_is_rejected() -> None:
    leftover = "로드자는 대장간에 들어갔다. 망치가 한 번 울렸다."
    payload = _ok_payload(
        paragraphs=[leftover, "O martelo ecoou uma vez contra a bigorna."],
        glossary=[],
    )

    with pytest.raises(ValidationError, match="source-script"):
        validate_model_reading(
            json.dumps(payload, ensure_ascii=False),
            source_paragraphs=SOURCE_PARAS,
            existing_glossary={},
        )
