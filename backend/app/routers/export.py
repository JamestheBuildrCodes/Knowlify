from fastapi import APIRouter, HTTPException
from fastapi.responses import Response

from app.db import SessionLocal
from app.models.schema import Video, Analysis, AnalysisType
from app.pipeline.document_export import analysis_to_markdown, analysis_to_docx

router = APIRouter()


def _assemble_analysis_dict(db, video_id: str) -> dict:
    """
    The DB stores one Analysis row per artifact type (summary, chapters,
    quotes, glossary, faq); document_export.py expects a single merged
    dict shaped like the old single-call analysis output. This bridges
    the two -- fine for MVP; if artifact types diverge further (e.g. once
    mind_map/quiz/flashcards are added per §5.1), extend the map here.
    """
    rows = db.query(Analysis).filter(Analysis.video_id == video_id).all()
    if not rows:
        return {}

    merged = {"chapters": [], "key_quotes": [], "glossary": [], "faq": [], "action_items": []}
    for row in rows:
        if row.type == AnalysisType.summary:
            merged["executive_summary"] = row.content.get("text", "") if isinstance(row.content, dict) else row.content
        elif row.type == AnalysisType.chapters:
            merged["chapters"] = row.content
        elif row.type == AnalysisType.quotes:
            merged["key_quotes"] = row.content
        elif row.type == AnalysisType.glossary:
            merged["glossary"] = row.content
        elif row.type == AnalysisType.faq:
            merged["faq"] = row.content
    return merged


@router.get("/{video_id}/{fmt}")
def export_job(video_id: str, fmt: str):
    """fmt: "md" | "docx" | "pdf" (pdf not yet wired -- see note below)"""
    if fmt not in ("md", "docx", "pdf"):
        raise HTTPException(400, "fmt must be one of: md, docx, pdf")

    with SessionLocal() as db:
        video = db.get(Video, video_id)
        if video is None:
            raise HTTPException(404, "Video not found.")

        analysis = _assemble_analysis_dict(db, video_id)
        if not analysis:
            raise HTTPException(409, "Analysis not ready yet -- video is still processing.")

        title = video.title or "Untitled Video"

        if fmt == "md":
            content = analysis_to_markdown(title, analysis)
            return Response(content=content, media_type="text/markdown",
                             headers={"Content-Disposition": f'attachment; filename="{title}.md"'})

        if fmt == "docx":
            content = analysis_to_docx(title, analysis)
            return Response(content=content,
                             media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                             headers={"Content-Disposition": f'attachment; filename="{title}.docx"'})

        # PDF: not implemented in this scaffold -- add WeasyPrint(HTML from
        # analysis_to_markdown output) here, per the tech stack in PRD §17.
        raise HTTPException(501, "PDF export: pipe analysis_to_markdown() through "
                                  "a markdown->HTML->WeasyPrint conversion here.")
