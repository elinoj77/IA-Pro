import pytest

from app.engines.language import language_engine


def test_detect_french():
    result = language_engine.detect(
        "Bonjour, comment allez-vous ? Merci pour votre aide."
    )
    assert result["detected_language"] == "fr"


def test_detect_malagasy():
    result = language_engine.detect(
        "Salama, manao ahoana ianao? Misaotra."
    )
    assert result["detected_language"] == "mg"


def test_detect_english():
    result = language_engine.detect(
        "Hello, how are you? Thanks for your help."
    )
    assert result["detected_language"] == "en"


def test_detect_mixed_french_malagasy():
    result = language_engine.detect(
        "Salama, bonjour, misaotra beaucoup."
    )
    assert result["detected_language"] == "mixed"


def test_preferred_response_language():
    result = language_engine.detect(
        "Salama, manao ahoana ianao?",
        preferred_language="fr",
    )
    assert result["detected_language"] == "mg"
    assert result["response_language"] == "fr"


def test_reject_unsupported_language():
    with pytest.raises(ValueError):
        language_engine.detect("Hello", preferred_language="de")


def test_reject_empty_text():
    with pytest.raises(ValueError):
        language_engine.detect("   ")
