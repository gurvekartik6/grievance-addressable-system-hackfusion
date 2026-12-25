"""Authenticated, bounded speech transcription for citizen and staff voice entry."""
import asyncio
import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from backend.app.core.auth import principal
from backend.app.core.config import settings
from backend.app.core.rate_limits import take_quota

router = APIRouter()
LANGUAGES = {"en": "en-IN", "hi": "hi-IN", "mr": "mr-IN", "gu": "gu-IN", "te": "te-IN"}
MIME_TYPES = {"audio/webm": "webm", "audio/ogg": "ogg", "audio/mp4": "mp4", "audio/mpeg": "mp3", "audio/wav": "wav"}

@router.post("/transcribe")
async def transcribe(request: Request, language: str = Query(..., min_length=2, max_length=2), actor=Depends(principal)):
    if not actor.user_id or not (actor.allows("citizen:self") or actor.allows("work:execute") or actor.allows("review:decide")):
        raise HTTPException(403, "Voice entry is not available for this account")
    if language not in LANGUAGES:
        raise HTTPException(422, "Unsupported voice language")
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
                data={"model": "saaras:v4", "language_code": LANGUAGES[language], "mode": "transcribe"},
                files={"file": ("voice." + MIME_TYPES[content_type], audio, content_type)},
            )
            response.raise_for_status()
            payload = response.json()
            transcript = payload.get("transcript")
            if not isinstance(transcript, str) or not transcript.strip() or len(transcript) > 10000:
                raise ValueError("Invalid transcript")
            return {"transcript": transcript.strip(), "language": LANGUAGES[language]}
    except (httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError):
        raise HTTPException(503, "Voice transcription is temporarily unavailable") from None
