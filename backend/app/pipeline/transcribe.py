"""
Transcription provider abstraction. Deepgram is the default (cheapest
batch rate in the July 2026 pricing research: ~$0.0043-0.0046/min).
AssemblyAI is kept as a swappable alternative since it bundles more
audio-intelligence features if you need them later (PII redaction,
sentiment, topic detection) -- see settings.transcription_provider.
"""

import httpx

from app.config import settings


def transcribe_deepgram(audio_path: str) -> dict:
    with open(audio_path, "rb") as f:
        audio_bytes = f.read()

    resp = httpx.post(
        "https://api.deepgram.com/v1/listen",
        params={
            "model": "nova-3",
            "smart_format": "true",
            "diarize": "true",
            "punctuate": "true",
            "utterances": "true",
        },
        headers={
            "Authorization": f"Token {settings.deepgram_api_key}",
            "Content-Type": "audio/wav",
        },
        content=audio_bytes,
        timeout=600,
    )
    resp.raise_for_status()
    data = resp.json()

    channel = data["results"]["channels"][0]
    transcript_text = channel["alternatives"][0]["transcript"]

    segments = []
    for utt in data["results"].get("utterances", []):
        segments.append({
            "speaker": f"Speaker {utt.get('speaker', 0)}",
            "start": utt["start"],
            "end": utt["end"],
            "text": utt["transcript"],
        })

    return {
        "raw_text": transcript_text,
        "segments": segments,
        "provider": "deepgram",
    }


def transcribe_assemblyai(audio_path: str) -> dict:
    # Upload
    with open(audio_path, "rb") as f:
        upload_resp = httpx.post(
            "https://api.assemblyai.com/v2/upload",
            headers={"authorization": settings.assemblyai_api_key},
            content=f.read(),
            timeout=600,
        )
    upload_resp.raise_for_status()
    audio_url = upload_resp.json()["upload_url"]

    # Request transcript
    transcript_resp = httpx.post(
        "https://api.assemblyai.com/v2/transcript",
        headers={"authorization": settings.assemblyai_api_key},
        json={"audio_url": audio_url, "speaker_labels": True},
        timeout=60,
    )
    transcript_resp.raise_for_status()
    transcript_id = transcript_resp.json()["id"]

    # Poll until done -- in production this belongs in its own Celery
    # task with retries/backoff rather than a blocking loop.
    import time
    while True:
        poll = httpx.get(
            f"https://api.assemblyai.com/v2/transcript/{transcript_id}",
            headers={"authorization": settings.assemblyai_api_key},
        ).json()
        if poll["status"] == "completed":
            break
        if poll["status"] == "error":
            raise RuntimeError(f"AssemblyAI error: {poll.get('error')}")
        time.sleep(3)

    segments = [
        {
            "speaker": f"Speaker {u['speaker']}",
            "start": u["start"] / 1000,
            "end": u["end"] / 1000,
            "text": u["text"],
        }
        for u in poll.get("utterances", [])
    ]

    return {
        "raw_text": poll["text"],
        "segments": segments,
        "provider": "assemblyai",
    }


def transcribe(audio_path: str) -> dict:
    if settings.transcription_provider == "assemblyai":
        return transcribe_assemblyai(audio_path)
    return transcribe_deepgram(audio_path)
