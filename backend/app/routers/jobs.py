from fastapi import APIRouter, HTTPException

from app.db import SessionLocal
from app.models.schema import Video

router = APIRouter()


@router.get("/{video_id}")
def get_job(video_id: str):
    """
    Frontend polls this while a video is processing. Returns the Video's
    current status directly -- for MVP this is enough; if processing
    times get long enough to need finer-grained progress (e.g. "42% through
    transcription"), read from the `jobs` table instead, which tracks
    per-stage (ingest/transcribe/analyze) status independently.
    """
    with SessionLocal() as db:
        video = db.get(Video, video_id)
        if video is None:
            raise HTTPException(404, "Video not found.")

        return {
            "video_id": video.id,
            "status": video.status.value,
            "title": video.title,
            "duration_seconds": video.duration_seconds,
        }
