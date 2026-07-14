"""
The main pipeline task: resolve -> transcribe -> analyze -> persist -> ready.

Deliberately one task for MVP simplicity. Once volume grows, split into
separate tasks per stage (resolve_task, transcribe_task, analyze_task)
chained with Celery's `chain()` so a failure in analysis doesn't force
re-transcribing, and so stages can scale/retry independently. The `jobs`
table already models this per-stage tracking (job_type: ingest/transcribe/
analyze/embed/export) for when that split happens.
"""

from app.pipeline.celery_app import celery_app
from app.pipeline.resolve import resolve_url_to_audio
from app.pipeline.transcribe import transcribe
from app.pipeline.analyze import analyze_transcript

from app.db import SessionLocal
from app.models.schema import (
    Video, Transcript, TranscriptSegment, Analysis,
    VideoStatus, AnalysisType,
)


def _set_status(video_id: str, status: VideoStatus, error_message: str | None = None):
    with SessionLocal() as db:
        video = db.get(Video, video_id)
        if video is None:
            return
        video.status = status
        if error_message:
            video.error_message = error_message  # note: add this column to schema if not present
        db.commit()


@celery_app.task(bind=True, max_retries=2)
def process_job(self, video_id: str, source_type: str, source_url: str = None, file_key: str = None):
    try:
        # 1. Resolve to a local audio file
        _set_status(video_id, VideoStatus.ingesting)
        if source_type == "url":
            audio_path = resolve_url_to_audio(source_url)
        else:
            audio_path = download_from_storage(file_key)

        # 2. Transcribe
        _set_status(video_id, VideoStatus.transcribing)
        transcript_result = transcribe(audio_path)

        # 3. Analyze into structured knowledge
        _set_status(video_id, VideoStatus.analyzing)
        analysis_result = analyze_transcript(
            transcript_result["raw_text"],
            transcript_result.get("segments"),
        )

        # 4. Persist everything
        with SessionLocal() as db:
            transcript = Transcript(
                video_id=video_id,
                raw_text=transcript_result["raw_text"],
                language=transcript_result.get("language"),
            )
            db.add(transcript)
            db.flush()  # get transcript.id before adding segments

            for seg in transcript_result.get("segments", []):
                db.add(TranscriptSegment(
                    transcript_id=transcript.id,
                    speaker_label=seg.get("speaker"),
                    start_time=seg["start"],
                    end_time=seg["end"],
                    text=seg["text"],
                ))

            # One Analysis row per artifact type -- matches the PRD schema
            # (§9) where `analyses.type` is an enum, not a single blob.
            # Splitting like this also means each section is independently
            # regenerable later (per the Insight Viewer spec in §8).
            artifact_map = {
                AnalysisType.summary: analysis_result.get("executive_summary"),
                AnalysisType.chapters: analysis_result.get("chapters"),
                AnalysisType.quotes: analysis_result.get("key_quotes"),
                AnalysisType.glossary: analysis_result.get("glossary"),
                AnalysisType.faq: analysis_result.get("faq"),
            }
            for artifact_type, content in artifact_map.items():
                if content:
                    db.add(Analysis(
                        video_id=video_id,
                        type=artifact_type,
                        content=content if isinstance(content, (list, dict)) else {"text": content},
                        model_used="claude-sonnet-5",
                    ))

            video = db.get(Video, video_id)
            video.status = VideoStatus.ready
            video.duration_seconds = video.duration_seconds  # set during resolve step if available

            db.commit()

        return {"status": "ready", "video_id": video_id}

    except Exception as exc:
        _set_status(video_id, VideoStatus.failed, error_message=str(exc))
        raise self.retry(exc=exc, countdown=30)


def download_from_storage(file_key: str) -> str:
    """Stub -- pull the object from S3/R2 to a local temp path."""
    raise NotImplementedError("Wire up boto3 S3 client here.")
