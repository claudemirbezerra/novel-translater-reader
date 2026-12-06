"""Portuguese language detector: false negatives and false positives."""

from app.providers.language import HeuristicLanguageId


def test_short_portuguese_sentence_is_portuguese() -> None:
    lang = HeuristicLanguageId()
    assert lang.is_portuguese("Ela entrou em casa.")
    assert lang.is_portuguese("Ela não entrou em casa.")
    assert lang.is_portuguese("Você está bem?")


def test_english_is_not_portuguese() -> None:
    lang = HeuristicLanguageId()
    assert not lang.is_portuguese(
        "Rodja walked into the forge. The hammer rang once against the anvil."
    )


def test_japanese_is_not_portuguese() -> None:
    lang = HeuristicLanguageId()
    assert not lang.is_portuguese("ロディヤは鍛冶場に入った。ハンマーが一度鳴った。")


def test_spanish_is_not_portuguese() -> None:
    lang = HeuristicLanguageId()
    assert not lang.is_portuguese(
        "Ella entró en la casa. El martillo sonó una vez contra el yunque."
    )


def test_longer_portuguese_prose_is_portuguese() -> None:
    lang = HeuristicLanguageId()
    text = (
        "Ródjia entrou na forja e olhou para cada ferramenta na parede. "
        "O martelo ecoou uma vez contra a bigorna e ela não quis sair dali."
    )
    assert lang.is_portuguese(text)
