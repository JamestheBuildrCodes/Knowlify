# Knowlify — MVP Scaffold

Canonical reference: `knowlify-prd-final.md` (the full 27-section PRD).
This scaffold implements the **Phase 1 (§23) slice**: paste a link or
upload a video → transcribe → structured analysis → export as
.docx/.md → chat with that one video.

## Status: end-to-end loop is wired (needs API keys + a live Postgres to run)

Everything the README previously called "stubbed" is now connected:

- `POST /api/ingest/url` creates a real `Video` row (+ implicit personal
  `Workspace` on first use) and enqueues the Celery pipeline.
- `app/pipeline/tasks.py` resolves → transcribes → analyzes → **persists**
  `Transcript`, `TranscriptSegment`, and per-type `Analysis` rows, updating
  `Video.status` at each stage.
- `GET /api/jobs/{video_id}` returns real status for the frontend to poll.
- `GET /api/export/{video_id}/{md|docx}` reads real `Analysis` rows and
  returns a downloadable file.
- `POST /api/chat` reads the real `Transcript`, persists `ChatSession` /
  `ChatMessage` rows, and supports multi-turn context.
- `frontend/app/video/[id]/page.tsx` polls status, then shows export
  buttons + a working chat UI once the video is ready.

## Still open (in priority order)

1. **`app/routers/ingest.py`** assumes a `User` row already exists
   (`get_or_create_default_workspace` 404s otherwise) — there's no auth
   yet. Wire up Clerk/Auth.js and create the `User` row on signup.
2. **Insight Viewer content** — the video page exports files and chats,
   but doesn't render the summary/chapters/quotes/glossary inline yet.
   Add `GET /api/analysis/{video_id}` and the tabbed viewer from PRD §8.
3. **PDF export** — `app/routers/export.py` has a clear TODO: pipe
   `analysis_to_markdown()` output through WeasyPrint.
4. **S3/R2 upload flow** — `ingest_upload()` builds a file_key but doesn't
   actually stream the file to storage yet; `download_from_storage()` in
   `tasks.py` is still a stub.
5. **Video duration** — not yet captured from yt-dlp/ffmpeg during resolve.

## To run this

1. `cp backend/.env.example backend/.env` and fill in `ANTHROPIC_API_KEY`,
   `DEEPGRAM_API_KEY` (or AssemblyAI), S3/R2 creds (upload flow only).
2. `docker-compose up --build` — `init_db()` runs on backend startup and
   creates all tables (including `CREATE EXTENSION vector`) directly from
   `app/models/schema.py`. Fine for local/MVP; switch to Alembic before
   staging so schema changes don't require a fresh DB.
3. Manually insert a `User` row (or build the signup flow) before testing
   ingest — see open item #1 above.
4. Visit `http://localhost:3000`, paste a public YouTube URL, watch it
   redirect to `/video/{id}` and poll through to "Ready."

## Schema note

`app/models/schema.py` matches the full PRD ERD (§9) — `embeddings`,
`chat_sessions` (in use), `generated_assets`, `subscriptions`,
`audit_logs` all included. Phase 1 code only touches `users`,
`workspaces`, `videos`, `transcripts`, `transcript_segments`,
`analyses`, `chat_sessions`/`chat_messages`. The rest sit ready, unused,
for Phase 2/3 — no breaking migration needed later.

## Do not start yet

Per the PRD's risk section (§26): don't build Phase 2/3 features
(embeddings/semantic search, knowledge graph, mentor mode, domain
templates) until the open items above are closed and a real user has
completed the loop end-to-end.
