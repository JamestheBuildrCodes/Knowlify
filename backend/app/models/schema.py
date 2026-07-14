"""
Full database schema matching the canonical PRD (§9).

This supersedes the earlier minimal MVP schema (which only had
users/jobs/transcripts/analyses). It's the real target schema --
workspaces, folders/tags, embeddings, chat, generated_assets, etc.

MVP implementation note: you do NOT need to build every table's
functionality on day one. Build the pipeline against `videos`,
`transcripts`, `transcript_segments`, and `analyses` first (Phase 1
scope per the roadmap). The rest (embeddings, chat_sessions,
generated_assets, subscriptions, audit_logs) exist here so the schema
doesn't need a breaking migration when Phase 2/3 features are built --
add the service logic for them incrementally.
"""

import uuid
import enum
from datetime import datetime, timezone

from sqlalchemy import (
    Column, String, DateTime, ForeignKey, Text, Enum, Integer,
    Float, Boolean, ARRAY
)
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import declarative_base, relationship

# pgvector's SQLAlchemy type -- requires the `pgvector` python package
# and the `CREATE EXTENSION vector;` migration on the Postgres side.
from pgvector.sqlalchemy import Vector

Base = declarative_base()


def gen_uuid():
    return str(uuid.uuid4())


def now_utc():
    return datetime.now(timezone.utc)


# ---- Enums ------------------------------------------------------------

class AuthProvider(str, enum.Enum):
    email = "email"
    google = "google"
    saml = "saml"


class UserRole(str, enum.Enum):
    user = "user"
    admin = "admin"


class PlanTier(str, enum.Enum):
    free = "free"
    pro = "pro"
    team = "team"
    enterprise = "enterprise"


class WorkspaceRole(str, enum.Enum):
    owner = "owner"
    admin = "admin"
    editor = "editor"
    viewer = "viewer"


class SourceType(str, enum.Enum):
    upload = "upload"
    youtube = "youtube"
    vimeo = "vimeo"
    loom = "loom"
    drive = "drive"
    dropbox = "dropbox"
    mega = "mega"
    zoom = "zoom"
    url = "url"


class DomainType(str, enum.Enum):
    meeting = "meeting"
    lecture = "lecture"
    podcast = "podcast"
    trading = "trading"
    sales_call = "sales_call"
    legal = "legal"
    general = "general"


class VideoStatus(str, enum.Enum):
    queued = "queued"
    ingesting = "ingesting"
    transcribing = "transcribing"
    analyzing = "analyzing"
    ready = "ready"
    failed = "failed"


class AnalysisType(str, enum.Enum):
    summary = "summary"
    chapters = "chapters"
    key_concepts = "key_concepts"
    quotes = "quotes"
    timeline = "timeline"
    glossary = "glossary"
    faq = "faq"
    mind_map = "mind_map"
    flashcards = "flashcards"
    quiz = "quiz"
    learning_roadmap = "learning_roadmap"
    domain_specific = "domain_specific"


class ChatScope(str, enum.Enum):
    single_video = "single_video"
    library = "library"


class ChatRole(str, enum.Enum):
    user = "user"
    assistant = "assistant"


class AssetType(str, enum.Enum):
    blog_post = "blog_post"
    newsletter = "newsletter"
    social_post = "social_post"
    sop = "sop"
    checklist = "checklist"
    email = "email"
    project_plan = "project_plan"
    slide_outline = "slide_outline"
    meeting_minutes = "meeting_minutes"
    other = "other"


class ExportFormat(str, enum.Enum):
    txt = "txt"
    md = "md"
    docx = "docx"
    doc = "doc"
    pdf = "pdf"
    html = "html"
    json = "json"
    notion = "notion"


class JobType(str, enum.Enum):
    ingest = "ingest"
    transcribe = "transcribe"
    analyze = "analyze"
    embed = "embed"
    export = "export"


class JobStatus(str, enum.Enum):
    pending = "pending"
    running = "running"
    completed = "completed"
    failed = "failed"
    retrying = "retrying"


# ---- Core tables --------------------------------------------------------

class User(Base):
    __tablename__ = "users"

    id = Column(UUID(as_uuid=False), primary_key=True, default=gen_uuid)
    email = Column(String, unique=True, nullable=False, index=True)
    name = Column(String, nullable=True)
    password_hash = Column(String, nullable=True)  # nullable if SSO-only
    auth_provider = Column(Enum(AuthProvider), default=AuthProvider.email)
    role = Column(Enum(UserRole), default=UserRole.user)
    created_at = Column(DateTime, default=now_utc)
    updated_at = Column(DateTime, default=now_utc, onupdate=now_utc)


class Workspace(Base):
    __tablename__ = "workspaces"

    id = Column(UUID(as_uuid=False), primary_key=True, default=gen_uuid)
    name = Column(String, nullable=False)
    owner_id = Column(UUID(as_uuid=False), ForeignKey("users.id"), nullable=False)
    plan_tier = Column(Enum(PlanTier), default=PlanTier.free)
    created_at = Column(DateTime, default=now_utc)

    members = relationship("WorkspaceMember", back_populates="workspace")
    videos = relationship("Video", back_populates="workspace")
    folders = relationship("Folder", back_populates="workspace")
    tags = relationship("Tag", back_populates="workspace")


class WorkspaceMember(Base):
    __tablename__ = "workspace_members"

    id = Column(UUID(as_uuid=False), primary_key=True, default=gen_uuid)
    workspace_id = Column(UUID(as_uuid=False), ForeignKey("workspaces.id"), nullable=False)
    user_id = Column(UUID(as_uuid=False), ForeignKey("users.id"), nullable=False)
    role = Column(Enum(WorkspaceRole), default=WorkspaceRole.viewer)
    invited_at = Column(DateTime, default=now_utc)
    joined_at = Column(DateTime, nullable=True)

    workspace = relationship("Workspace", back_populates="members")


class Folder(Base):
    __tablename__ = "folders"

    id = Column(UUID(as_uuid=False), primary_key=True, default=gen_uuid)
    workspace_id = Column(UUID(as_uuid=False), ForeignKey("workspaces.id"), nullable=False)
    parent_folder_id = Column(UUID(as_uuid=False), ForeignKey("folders.id"), nullable=True)
    name = Column(String, nullable=False)

    workspace = relationship("Workspace", back_populates="folders")


class Tag(Base):
    __tablename__ = "tags"

    id = Column(UUID(as_uuid=False), primary_key=True, default=gen_uuid)
    workspace_id = Column(UUID(as_uuid=False), ForeignKey("workspaces.id"), nullable=False)
    name = Column(String, nullable=False)

    workspace = relationship("Workspace", back_populates="tags")


class Video(Base):
    """Central entity -- one row per uploaded/linked video."""
    __tablename__ = "videos"

    id = Column(UUID(as_uuid=False), primary_key=True, default=gen_uuid)
    workspace_id = Column(UUID(as_uuid=False), ForeignKey("workspaces.id"), nullable=False)
    uploader_id = Column(UUID(as_uuid=False), ForeignKey("users.id"), nullable=False)
    title = Column(String, nullable=True)
    source_type = Column(Enum(SourceType), nullable=False)
    source_url = Column(String, nullable=True)
    storage_path = Column(String, nullable=True)  # S3/R2 key
    duration_seconds = Column(Integer, nullable=True)
    language = Column(String, nullable=True)
    domain_type = Column(Enum(DomainType), default=DomainType.general)
    status = Column(Enum(VideoStatus), default=VideoStatus.queued, nullable=False)
    error_message = Column(Text, nullable=True)  # populated on VideoStatus.failed
    folder_id = Column(UUID(as_uuid=False), ForeignKey("folders.id"), nullable=True)
    created_at = Column(DateTime, default=now_utc)
    updated_at = Column(DateTime, default=now_utc, onupdate=now_utc)

    workspace = relationship("Workspace", back_populates="videos")
    transcript = relationship("Transcript", back_populates="video", uselist=False)
    analyses = relationship("Analysis", back_populates="video")
    embeddings = relationship("Embedding", back_populates="video")
    jobs = relationship("Job", back_populates="video")
    exports = relationship("Export", back_populates="video")


class Transcript(Base):
    __tablename__ = "transcripts"

    id = Column(UUID(as_uuid=False), primary_key=True, default=gen_uuid)
    video_id = Column(UUID(as_uuid=False), ForeignKey("videos.id"), nullable=False, unique=True)
    raw_text = Column(Text, nullable=False)
    language = Column(String, nullable=True)
    version = Column(Integer, default=1)
    created_at = Column(DateTime, default=now_utc)

    video = relationship("Video", back_populates="transcript")
    segments = relationship("TranscriptSegment", back_populates="transcript")


class TranscriptSegment(Base):
    __tablename__ = "transcript_segments"

    id = Column(UUID(as_uuid=False), primary_key=True, default=gen_uuid)
    transcript_id = Column(UUID(as_uuid=False), ForeignKey("transcripts.id"), nullable=False)
    speaker_label = Column(String, nullable=True)
    start_time = Column(Float, nullable=False)
    end_time = Column(Float, nullable=False)
    text = Column(Text, nullable=False)
    edited = Column(Boolean, default=False)

    transcript = relationship("Transcript", back_populates="segments")


class Analysis(Base):
    """One row per analysis artifact type (summary, chapters, glossary, ...)."""
    __tablename__ = "analyses"

    id = Column(UUID(as_uuid=False), primary_key=True, default=gen_uuid)
    video_id = Column(UUID(as_uuid=False), ForeignKey("videos.id"), nullable=False)
    type = Column(Enum(AnalysisType), nullable=False)
    content = Column(JSONB, nullable=False)
    model_used = Column(String, nullable=True)
    created_at = Column(DateTime, default=now_utc)

    video = relationship("Video", back_populates="analyses")


class Embedding(Base):
    """
    Phase 2 feature. Not required for Phase 1 MVP -- included now so the
    schema doesn't need a breaking migration when semantic search is built.
    """
    __tablename__ = "embeddings"

    id = Column(UUID(as_uuid=False), primary_key=True, default=gen_uuid)
    video_id = Column(UUID(as_uuid=False), ForeignKey("videos.id"), nullable=False)
    segment_id = Column(UUID(as_uuid=False), ForeignKey("transcript_segments.id"), nullable=True)
    chunk_text = Column(Text, nullable=False)
    vector = Column(Vector(1536), nullable=False)  # dims depend on embedding provider
    created_at = Column(DateTime, default=now_utc)

    video = relationship("Video", back_populates="embeddings")


class ChatSession(Base):
    __tablename__ = "chat_sessions"

    id = Column(UUID(as_uuid=False), primary_key=True, default=gen_uuid)
    user_id = Column(UUID(as_uuid=False), ForeignKey("users.id"), nullable=False)
    scope = Column(Enum(ChatScope), default=ChatScope.single_video)
    video_id = Column(UUID(as_uuid=False), ForeignKey("videos.id"), nullable=True)
    created_at = Column(DateTime, default=now_utc)

    messages = relationship("ChatMessage", back_populates="session")


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id = Column(UUID(as_uuid=False), primary_key=True, default=gen_uuid)
    session_id = Column(UUID(as_uuid=False), ForeignKey("chat_sessions.id"), nullable=False)
    role = Column(Enum(ChatRole), nullable=False)
    content = Column(Text, nullable=False)
    citations = Column(JSONB, nullable=True)  # [{video_id, segment_id, timestamp}]
    created_at = Column(DateTime, default=now_utc)

    session = relationship("ChatSession", back_populates="messages")


class GeneratedAsset(Base):
    __tablename__ = "generated_assets"

    id = Column(UUID(as_uuid=False), primary_key=True, default=gen_uuid)
    video_id = Column(UUID(as_uuid=False), ForeignKey("videos.id"), nullable=True)
    source_video_ids = Column(ARRAY(UUID(as_uuid=False)), nullable=True)
    user_id = Column(UUID(as_uuid=False), ForeignKey("users.id"), nullable=False)
    asset_type = Column(Enum(AssetType), nullable=False)
    content = Column(Text, nullable=False)
    asset_metadata = Column(JSONB, nullable=True)  # tone/length/audience config
    created_at = Column(DateTime, default=now_utc)


class Export(Base):
    __tablename__ = "exports"

    id = Column(UUID(as_uuid=False), primary_key=True, default=gen_uuid)
    video_id = Column(UUID(as_uuid=False), ForeignKey("videos.id"), nullable=True)
    asset_id = Column(UUID(as_uuid=False), ForeignKey("generated_assets.id"), nullable=True)
    format = Column(Enum(ExportFormat), nullable=False)
    file_path = Column(String, nullable=False)
    created_at = Column(DateTime, default=now_utc)

    video = relationship("Video", back_populates="exports")


class Job(Base):
    __tablename__ = "jobs"

    id = Column(UUID(as_uuid=False), primary_key=True, default=gen_uuid)
    video_id = Column(UUID(as_uuid=False), ForeignKey("videos.id"), nullable=False)
    job_type = Column(Enum(JobType), nullable=False)
    status = Column(Enum(JobStatus), default=JobStatus.pending)
    attempts = Column(Integer, default=0)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=now_utc)
    updated_at = Column(DateTime, default=now_utc, onupdate=now_utc)

    video = relationship("Video", back_populates="jobs")


class Subscription(Base):
    __tablename__ = "subscriptions"

    id = Column(UUID(as_uuid=False), primary_key=True, default=gen_uuid)
    workspace_id = Column(UUID(as_uuid=False), ForeignKey("workspaces.id"), nullable=False)
    stripe_customer_id = Column(String, nullable=True)
    stripe_subscription_id = Column(String, nullable=True)
    plan_tier = Column(Enum(PlanTier), default=PlanTier.free)
    minutes_included = Column(Integer, default=0)
    minutes_used = Column(Integer, default=0)
    generation_credits_included = Column(Integer, default=0)
    generation_credits_used = Column(Integer, default=0)
    renews_at = Column(DateTime, nullable=True)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(UUID(as_uuid=False), primary_key=True, default=gen_uuid)
    workspace_id = Column(UUID(as_uuid=False), ForeignKey("workspaces.id"), nullable=False)
    actor_id = Column(UUID(as_uuid=False), ForeignKey("users.id"), nullable=False)
    action = Column(String, nullable=False)
    target_type = Column(String, nullable=True)
    target_id = Column(String, nullable=True)
    created_at = Column(DateTime, default=now_utc)
