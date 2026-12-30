"""Configuration and language normalization tests for the Sarvam voice endpoints."""
import pytest

from backend.app.api.v1.endpoints import voice
from pydantic import ValidationError


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("en", "en"),
        ("en-IN", "en"),
        ("hi-IN", "hi"),
        ("mr_IN", "mr"),
        ("GU-in", "gu"),
        ("te", "te"),
    ],
)
def test_normalize_voice_language(value, expected):
    assert voice.normalize_language(value) == expected


@pytest.mark.parametrize("value", ["", "fr", "ta-IN", "mr-MH-extra"])
def test_reject_unsupported_voice_language(value):
    assert voice.normalize_language(value) is None


def test_legacy_bulbul_model_name_is_normalized(monkeypatch):
    monkeypatch.setattr(voice.settings, "sarvam_tts_model", "bulbulv3")
    assert voice.configured_tts_model() == "bulbul:v3"


def test_explicit_bulbul_model_name_is_preserved(monkeypatch):
    monkeypatch.setattr(voice.settings, "sarvam_tts_model", "bulbul:v3")
    assert voice.configured_tts_model() == "bulbul:v3"


def test_synthesis_request_requires_bounded_nonempty_text():
    assert voice.SynthesisRequest(text="  नमस्कार  ").text == "नमस्कार"
    with pytest.raises(ValidationError):
        voice.SynthesisRequest(text="   ")
    with pytest.raises(ValidationError):
        voice.SynthesisRequest(text="x" * 1201)
    with pytest.raises(ValidationError):
        voice.SynthesisRequest(text="hello", unexpected="field")
