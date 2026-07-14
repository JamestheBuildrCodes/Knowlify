"""
Turns a raw transcript into structured knowledge: executive summary,
chapters, key quotes, glossary, action items, FAQ.

This is the step that differentiates Cognivault from a plain transcription
tool -- everything downstream (exports, chat context, eventually the
knowledge graph in Phase 3) is built on this structured output rather
than the raw transcript alone.
"""

import json

import anthropic

from app.config import settings

client = anthropic.Anthropic(api_key=settings.anthropic_api_key)

ANALYSIS_SYSTEM_PROMPT = """You turn raw video transcripts into structured knowledge.
You will be given a transcript (possibly with speaker labels and timestamps).
Return ONLY valid JSON matching this exact schema, with no preamble, no
markdown code fences, and no commentary outside the JSON object:

{
  "executive_summary": "2-4 sentence summary of the whole video",
  "chapters": [
    {"title": "string", "start_approx": "e.g. 00:00 or null if unknown", "bullets": ["string", "string"]}
  ],
  "key_quotes": ["short, exact, attributable quotes worth pulling out"],
  "glossary": [{"term": "string", "definition": "string"}],
  "action_items": ["concrete next steps a viewer could take"],
  "faq": [{"question": "string", "answer": "string"}]
}

Rules:
- Break the video into 4-8 logical chapters based on topic shifts.
- Glossary and action_items can be empty arrays if genuinely not applicable.
- Do not invent facts not present in the transcript.
- Keep bullets concise -- this will be rendered as a scannable document."""


def analyze_transcript(raw_text: str, segments: list[dict] | None = None) -> dict:
    # For an MVP-length video (~30-45 min), the transcript comfortably fits
    # in a single call. Very long transcripts (multi-hour lectures) should
    # be chunked and map-reduced -- that's a Phase 2 optimization once
    # real usage data shows what video lengths people actually upload.
    transcript_for_prompt = raw_text
    if segments:
        # Prefer timestamped segments when available -- lets the model
        # anchor chapters to real timestamps instead of guessing.
        lines = [f"[{s['start']:.0f}s] {s.get('speaker', '')}: {s['text']}" for s in segments]
        transcript_for_prompt = "\n".join(lines)

    response = client.messages.create(
        model=settings.analysis_model,
        max_tokens=4000,
        system=ANALYSIS_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": transcript_for_prompt}],
    )

    raw = response.content[0].text
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        # Model occasionally wraps output in fences despite instructions --
        # strip and retry once rather than failing the whole job.
        cleaned = raw.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        return json.loads(cleaned)
