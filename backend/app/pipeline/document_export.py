"""
Renders an Analysis (+ optionally the raw transcript) into a shareable
document. Keeping this separate from the analysis step means we can add
new export formats later without touching the AI pipeline at all.
"""

from docx import Document
from docx.shared import Pt
import io


def analysis_to_markdown(title: str, analysis: dict, include_transcript: str | None = None) -> str:
    lines = [f"# {title}", "", "## Executive Summary", analysis["executive_summary"], ""]

    lines.append("## Chapters")
    for ch in analysis.get("chapters", []):
        lines.append(f"### {ch['title']}")
        for b in ch.get("bullets", []):
            lines.append(f"- {b}")
        lines.append("")

    if analysis.get("key_quotes"):
        lines.append("## Key Quotes")
        for q in analysis["key_quotes"]:
            lines.append(f"> {q}")
        lines.append("")

    if analysis.get("glossary"):
        lines.append("## Glossary")
        for g in analysis["glossary"]:
            lines.append(f"- **{g['term']}**: {g['definition']}")
        lines.append("")

    if analysis.get("action_items"):
        lines.append("## Action Items")
        for a in analysis["action_items"]:
            lines.append(f"- [ ] {a}")
        lines.append("")

    if analysis.get("faq"):
        lines.append("## FAQ")
        for item in analysis["faq"]:
            lines.append(f"**Q: {item['question']}**")
            lines.append(f"A: {item['answer']}")
            lines.append("")

    if include_transcript:
        lines.append("## Full Transcript")
        lines.append(include_transcript)

    return "\n".join(lines)


def analysis_to_docx(title: str, analysis: dict, include_transcript: str | None = None) -> bytes:
    doc = Document()
    doc.add_heading(title, level=0)

    doc.add_heading("Executive Summary", level=1)
    doc.add_paragraph(analysis["executive_summary"])

    doc.add_heading("Chapters", level=1)
    for ch in analysis.get("chapters", []):
        doc.add_heading(ch["title"], level=2)
        for b in ch.get("bullets", []):
            doc.add_paragraph(b, style="List Bullet")

    if analysis.get("key_quotes"):
        doc.add_heading("Key Quotes", level=1)
        for q in analysis["key_quotes"]:
            p = doc.add_paragraph()
            run = p.add_run(f"\u201c{q}\u201d")
            run.italic = True

    if analysis.get("glossary"):
        doc.add_heading("Glossary", level=1)
        for g in analysis["glossary"]:
            p = doc.add_paragraph()
            p.add_run(f"{g['term']}: ").bold = True
            p.add_run(g["definition"])

    if analysis.get("action_items"):
        doc.add_heading("Action Items", level=1)
        for a in analysis["action_items"]:
            doc.add_paragraph(a, style="List Bullet")

    if analysis.get("faq"):
        doc.add_heading("FAQ", level=1)
        for item in analysis["faq"]:
            p = doc.add_paragraph()
            p.add_run(item["question"]).bold = True
            doc.add_paragraph(item["answer"])

    if include_transcript:
        doc.add_heading("Full Transcript", level=1)
        doc.add_paragraph(include_transcript)

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
