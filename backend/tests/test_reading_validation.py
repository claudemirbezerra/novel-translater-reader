"""Model-output validator for a literary chapter reading.

A rejected answer is never stored. These cases are the ones the task names:
invalid JSON, wrong paragraph count, empty paragraph, length far off the
source, and a glossary update that changes an existing Portuguese form.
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


def test_paragraph_count_different_from_source_is_rejected() -> None:
    payload = _ok_payload(paragraphs=["Só um parágrafo."])

    with pytest.raises(ValidationError, match="paragraph"):
        validate_model_reading(
            json.dumps(payload, ensure_ascii=False),
            source_paragraphs=SOURCE_PARAS,
            existing_glossary={},
        )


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
    payload = {
        "paragraphs": [
            "This is a very long invented paragraph that has nothing to do with Hi "
            "and keeps going far past any reasonable expansion of a two-letter greeting.",
            "And another very long invented paragraph that has nothing to do with Bye "
            "and also keeps inventing bulk text that the source never contained at all.",
        ],
        "glossary": [],
    }

    with pytest.raises(ValidationError, match="length|ratio|shorter|longer"):
        validate_model_reading(
            json.dumps(payload, ensure_ascii=False),
            source_paragraphs=short_source,
            existing_glossary={},
        )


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


def test_glossary_update_that_changes_existing_portuguese_form_is_rejected() -> None:
    payload = _ok_payload(
        glossary=[
            {
                "source_form": "Rodja",
                "portuguese_form": "Ródia",  # different from the stored form
                "original_shown": True,
            }
        ]
    )

    with pytest.raises(ValidationError, match="glossary|portuguese_form"):
        validate_model_reading(
            json.dumps(payload, ensure_ascii=False),
            source_paragraphs=SOURCE_PARAS,
            existing_glossary={"Rodja": "Ródjia"},
        )


def test_duplicate_source_form_in_the_same_answer_is_rejected() -> None:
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

    with pytest.raises(ValidationError, match="source_form"):
        validate_model_reading(
            json.dumps(payload, ensure_ascii=False),
            source_paragraphs=SOURCE_PARAS,
            existing_glossary={},
        )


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
