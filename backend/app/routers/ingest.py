from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from pydantic import BaseModel

from app.db import SessionLocal
from app.models.schema import User, Workspace, Video, SourceType, VideoStatus
from app.pipeline.tasks import process_job

router = APIRouter()


class IngestUrlRequest(BaseModel):
    url: str
    user_id: str


def get_or_create_default_workspace(db, user_id: str) -> Workspace:
    """
    Phase 1 simplification: every user gets one implicit personal workspace.
    Multi-workspace UX (create/switch/invite) is a Phase 3 feature (§23) --
    this keeps the data model correct now without building UI for it yet.
    """
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(404, "User not found. Create the user record via auth first.")

    workspace = db.query(Workspace).filter(Workspace.owner_id == user_id).first()
    if workspace is None:
        workspace = Workspace(name=f"{user.email}'s workspace", owner_id=user_id)
        db.add(workspace)
        db.commit()
        db.refresh(workspace)
    return workspace


@router.post("/url")
def ingest_url(payload: IngestUrlRequest):
    """Submit a video link (YouTube, Vimeo, Loom, direct URL, etc)."""
    if not payload.url.startswith(("http://", "https://")):
        raise HTTPException(400, "Please provide a valid video URL.")

    with SessionLocal() as db:
        workspace = get_or_create_default_workspace(db, payload.user_id)

        video = Video(
            workspace_id=workspace.id,
            uploader_id=payload.user_id,
            source_type=SourceType.url,
            source_url=payload.url,
            status=VideoStatus.queued,
        )
        db.add(video)
        db.commit()
        db.refresh(video)
        video_id = video.id

    process_job.delay(video_id=video_id, source_type="url", source_url=payload.url)

    return {"video_id": video_id, "status": "queued"}


@router.post("/upload")
async def ingest_upload(user_id: str = Form(...), file: UploadFile = File(...)):
    """
    Direct file upload. In production this should stream to S3/R2 via a
    pre-signed URL rather than proxying through the API server -- fine
    for MVP validation as-is.
    """
    allowed_ext = (".mp4", ".mov", ".mkv", ".avi", ".mp3", ".wav", ".m4a")
    if not file.filename.lower().endswith(allowed_ext):
        raise HTTPException(400, f"Unsupported file type. Allowed: {allowed_ext}")

    # TODO: stream `file` to S3/R2 and get back a real object key
    file_key = f"uploads/{user_id}/{file.filename}"

    with SessionLocal() as db:
        workspace = get_or_create_default_workspace(db, user_id)

        video = Video(
            workspace_id=workspace.id,
            uploader_id=user_id,
            source_type=SourceType.upload,
            storage_path=file_key,
            title=file.filename,
            status=VideoStatus.queued,
        )
        db.add(video)
        db.commit()
        db.refresh(video)
        video_id = video.id

    process_job.delay(video_id=video_id, source_type="upload", file_key=file_key)

    return {"video_id": video_id, "status": "queued"}
