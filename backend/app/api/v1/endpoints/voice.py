"""Authenticated, bounded speech transcription and fixed prompt playback."""
import asyncio
import logging
from base64 import b64decode

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field
from fastapi.responses import Response
from backend.app.core.auth import principal
from backend.app.core.config import settings
from backend.app.core.rate_limits import take_quota

router = APIRouter()

class SynthesisRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    text: str = Field(min_length=1, max_length=1200)
logger = logging.getLogger(__name__)
LANGUAGES = {"en": "en-IN", "hi": "hi-IN", "mr": "mr-IN", "gu": "gu-IN", "te": "te-IN"}
MIME_TYPES = {"audio/webm": "webm", "audio/ogg": "ogg", "audio/mp4": "mp4", "audio/mpeg": "mp3", "audio/wav": "wav"}


def normalize_language(value: str) -> str | None:
    """Accept short language codes and their standard regional tags."""
    normalized = value.strip().replace("_", "-").lower()
    parts = normalized.split("-")
    if len(parts) not in (1, 2) or (len(parts) == 2 and parts[1] != "in"):
        return None
    short_code = parts[0]
    return short_code if short_code in LANGUAGES else None


def configured_tts_model() -> str:
    """Normalize the legacy dashboard spelling to Sarvam API model syntax."""
    model = settings.sarvam_tts_model.strip()
    return "bulbul:v3" if model.lower() == "bulbulv3" else model

@router.post("/transcribe")
async def transcribe(request: Request, language: str = Query(..., min_length=2, max_length=5), actor=Depends(principal)):
    if not actor.user_id or not (actor.allows("citizen:self") or actor.allows("work:execute") or actor.allows("review:decide")):
        raise HTTPException(403, "Voice entry is not available for this account")
    language_code = normalize_language(language)
    if language_code is None:
        raise HTTPException(422, "Unsupported voice language")
    if settings.stt_provider.strip().lower() != "sarvam":
        raise HTTPException(503, "Speech transcription provider is not configured for Sarvam")
    if not settings.sarvam_api_key:
        raise HTTPException(503, "Regional voice service is not configured")
    content_type = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    if content_type not in MIME_TYPES:
        raise HTTPException(415, "Unsupported audio format")
    await take_quota(actor.user_id, "voice_transcription", 10, 60)
    audio = await request.body()
    if not audio or len(audio) > 950_000:
        raise HTTPException(413, "Voice recording is empty or exceeds the upload limit")
    try:
        async with asyncio.timeout(18), httpx.AsyncClient(timeout=16, follow_redirects=False, trust_env=False) as client:
            response = await client.post(
                "https://api.sarvam.ai/speech-to-text",
                headers={"api-subscription-key": settings.sarvam_api_key},
                data={"model": "saaras:v4", "language_code": LANGUAGES[language_code], "mode": "transcribe"},
                files={"file": ("voice." + MIME_TYPES[content_type], audio, content_type)},
            )
            response.raise_for_status()
            payload = response.json()
            transcript = payload.get("transcript")
            if not isinstance(transcript, str) or not transcript.strip() or len(transcript) > 10000:
                raise ValueError("Invalid transcript")
            return {"transcript": transcript.strip(), "language": LANGUAGES[language_code]}
    except httpx.HTTPStatusError as exc:
        logger.warning("Sarvam STT request failed with HTTP %s", exc.response.status_code)
        raise HTTPException(503, "Voice transcription is temporarily unavailable") from None
    except (httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError):
        logger.warning("Sarvam STT request failed due to transport or response validation")
        raise HTTPException(503, "Voice transcription is temporarily unavailable") from None

@router.post("/synthesize")
async def synthesize(data: SynthesisRequest, language: str = Query(..., min_length=2, max_length=5), actor=Depends(principal)):
    """Synthesize user-requested assistant prompts with Sarvam; never use browser voices."""
    if not actor.user_id or not (actor.allows("citizen:self") or actor.allows("work:execute") or actor.allows("review:decide")):
        raise HTTPException(403, "Voice playback is not available for this account")
    language_code = normalize_language(language)
    if language_code is None:
        raise HTTPException(422, "Unsupported voice language")
    if settings.tts_provider.strip().lower() != "sarvam" or not settings.sarvam_api_key:
        raise HTTPException(503, "Sarvam voice service is not configured")
    text = data.text.strip()
    if not text:
        raise HTTPException(422, "Text is required")
    await take_quota(actor.user_id, "voice_synthesis", 20, 60)
    try:
        async with asyncio.timeout(12), httpx.AsyncClient(timeout=10, follow_redirects=False, trust_env=False) as client:
            response = await client.post(
                "https://api.sarvam.ai/text-to-speech",
                headers={"api-subscription-key": settings.sarvam_api_key},
                json={"text": text, "language_code": LANGUAGES[language_code],
                      "model": configured_tts_model(), "speaker": settings.sarvam_tts_speaker.strip(),
                      "pace": 0.9, "speech_sample_rate": 22050, "output_audio_codec": "wav"},
            )
            response.raise_for_status()
            audios = response.json().get("audios")
            if not isinstance(audios, list) or len(audios) != 1 or not isinstance(audios[0], str):
                raise ValueError("Invalid audio response")
            audio = b64decode(audios[0], validate=True)
            if not 1000 < len(audio) <= 2_000_000 or not audio.startswith(b"RIFF"):
                raise ValueError("Invalid audio response")
            return Response(content=audio, media_type="audio/wav", headers={"Cache-Control": "private, no-store"})
    except httpx.HTTPStatusError as exc:
        logger.warning("Sarvam TTS request failed with HTTP %s", exc.response.status_code)
        raise HTTPException(503, "Voice playback is temporarily unavailable") from None
    except (httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError):
        logger.warning("Sarvam TTS request failed due to transport or response validation")
        raise HTTPException(503, "Voice playback is temporarily unavailable") from None

PROMPTS = {
 "en": ["What happened?", "Where? Include a landmark.", "For how long?", "How many people are affected?", "Is anyone in immediate danger?"],
 "hi": ["क्या समस्या है?", "स्थान और पहचान बताएं।", "कब से?", "कितने लोग प्रभावित हैं?", "क्या तत्काल खतरा है?"],
 "mr": ["समस्या काय आहे?", "ठिकाण आणि जवळची खूण सांगा.", "कधीपासून?", "किती लोक प्रभावित आहेत?", "तातडीचा धोका आहे का?"],
 "gu": ["સમસ્યા શું છે?", "સ્થળ અને નજીકની નિશાની જણાવો.", "ક્યારથી?", "કેટલા લોકોને અસર થઈ?", "તાત્કાલિક જોખમ છે?"],
 "te": ["సమస్య ఏమిటి?", "ప్రదేశం, గుర్తు చెప్పండి.", "ఎప్పటి నుంచి?", "ఎంత మందికి ఇబ్బంది?", "తక్షణ ప్రమాదం ఉందా?"],
}
@router.get("/prompt")
async def speak_prompt(language: str = Query(..., min_length=2, max_length=5), step: int = Query(..., ge=0, le=4), actor=Depends(principal)):
    if not actor.user_id or not (actor.allows("citizen:self") or actor.allows("work:execute") or actor.allows("review:decide")):
        raise HTTPException(403, "Voice entry is not available for this account")
    language_code = normalize_language(language)
    if language_code is None:
        raise HTTPException(422, "Unsupported voice language")
    if settings.tts_provider.strip().lower() != "sarvam":
        raise HTTPException(503, "Speech playback provider is not configured for Sarvam")
    if not settings.sarvam_api_key:
        raise HTTPException(503, "Regional voice service is not configured")
    await take_quota(actor.user_id, "voice_prompt", 20, 60)
    text = PROMPTS[language_code][step]
    try:
        async with asyncio.timeout(12), httpx.AsyncClient(timeout=10, follow_redirects=False, trust_env=False) as client:
            response = await client.post(
                "https://api.sarvam.ai/text-to-speech",
                headers={"api-subscription-key": settings.sarvam_api_key},
                json={"text": text, "language_code": LANGUAGES[language_code],
                      "model": configured_tts_model(), "speaker": settings.sarvam_tts_speaker.strip(),
                      "pace": 0.9, "speech_sample_rate": 22050, "output_audio_codec": "wav"},
            )
            response.raise_for_status()
            audios = response.json().get("audios")
            if not isinstance(audios, list) or len(audios) != 1 or not isinstance(audios[0], str):
                raise ValueError("Invalid audio response")
            audio = b64decode(audios[0], validate=True)
            if not 1000 < len(audio) <= 2_000_000 or not audio.startswith(b"RIFF"):
                raise ValueError("Invalid audio response")
            return Response(content=audio, media_type="audio/wav", headers={"Cache-Control": "private, no-store"})
    except httpx.HTTPStatusError as exc:
        logger.warning("Sarvam TTS request failed with HTTP %s", exc.response.status_code)
        raise HTTPException(503, "Voice playback is temporarily unavailable") from None
    except (httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError):
        logger.warning("Sarvam TTS request failed due to transport or response validation")
        raise HTTPException(503, "Voice playback is temporarily unavailable") from None
