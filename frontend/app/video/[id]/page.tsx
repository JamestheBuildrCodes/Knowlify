"use client";

import { useEffect, useState } from "react";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

type VideoStatus = "queued" | "ingesting" | "transcribing" | "analyzing" | "ready" | "failed";

interface JobStatusResponse {
  video_id: string;
  status: VideoStatus;
  title: string | null;
}

const STATUS_LABELS: Record<VideoStatus, string> = {
  queued: "Queued…",
  ingesting: "Fetching video…",
  transcribing: "Transcribing…",
  analyzing: "Analyzing content…",
  ready: "Ready",
  failed: "Something went wrong",
};

export default function VideoPage({ params }: { params: { id: string } }) {
  const [job, setJob] = useState<JobStatusResponse | null>(null);
  const [chatInput, setChatInput] = useState("");
  const [chatLog, setChatLog] = useState<{ role: "user" | "assistant"; content: string }[]>([]);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [sending, setSending] = useState(false);

  // Poll job status every 3s until ready/failed.
  useEffect(() => {
    let cancelled = false;

    async function poll() {
      const res = await fetch(`${API_URL}/api/jobs/${params.id}`);
      if (!res.ok || cancelled) return;
      const data: JobStatusResponse = await res.json();
      setJob(data);

      if (data.status !== "ready" && data.status !== "failed" && !cancelled) {
        setTimeout(poll, 3000);
      }
    }
    poll();

    return () => {
      cancelled = true;
    };
  }, [params.id]);

  async function sendChatMessage() {
    if (!chatInput.trim()) return;
    setSending(true);
    const userMessage = chatInput;
    setChatLog((log) => [...log, { role: "user", content: userMessage }]);
    setChatInput("");

    try {
      const res = await fetch(`${API_URL}/api/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          video_id: params.id,
          user_id: "demo-user", // TODO: real auth
          message: userMessage,
          session_id: sessionId,
        }),
      });
      const data = await res.json();
      setSessionId(data.session_id);
      setChatLog((log) => [...log, { role: "assistant", content: data.answer }]);
    } finally {
      setSending(false);
    }
  }

  if (!job) {
    return <main className="min-h-screen flex items-center justify-center">Loading…</main>;
  }

  if (job.status !== "ready") {
    return (
      <main className="min-h-screen flex flex-col items-center justify-center gap-3">
        <div className="text-lg font-medium">{STATUS_LABELS[job.status]}</div>
        {job.status !== "failed" && (
          <div className="h-1 w-48 overflow-hidden rounded bg-neutral-200">
            <div className="h-full w-1/2 animate-pulse bg-neutral-900" />
          </div>
        )}
      </main>
    );
  }

  return (
    <main className="min-h-screen max-w-3xl mx-auto px-6 py-10">
      <h1 className="text-2xl font-semibold mb-1">{job.title || "Untitled video"}</h1>
      <p className="text-sm text-neutral-500 mb-8">Ready</p>

      <div className="flex gap-2 mb-8">
        <a
          href={`${API_URL}/api/export/${params.id}/md`}
          className="rounded-md border border-neutral-300 px-3 py-1.5 text-sm"
        >
          Export .md
        </a>
        <a
          href={`${API_URL}/api/export/${params.id}/docx`}
          className="rounded-md border border-neutral-300 px-3 py-1.5 text-sm"
        >
          Export .docx
        </a>
      </div>

      {/* NOTE: this MVP page doesn't fetch/render the structured Analysis
          content (summary/chapters/quotes/glossary) yet -- add a
          GET /api/analysis/{video_id} endpoint + Insight Viewer tabs here,
          per PRD §8. Chat below already works against the real transcript. */}

      <div className="rounded-lg border border-neutral-200 p-4">
        <h2 className="font-medium mb-3">Chat with this video</h2>
        <div className="space-y-3 mb-4 max-h-80 overflow-y-auto">
          {chatLog.map((m, i) => (
            <div key={i} className={m.role === "user" ? "text-right" : "text-left"}>
              <span
                className={`inline-block rounded-lg px-3 py-2 text-sm ${
                  m.role === "user" ? "bg-neutral-900 text-white" : "bg-neutral-100"
                }`}
              >
                {m.content}
              </span>
            </div>
          ))}
        </div>
        <div className="flex gap-2">
          <input
            value={chatInput}
            onChange={(e) => setChatInput(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && sendChatMessage()}
            placeholder="Ask something about this video…"
            className="flex-1 rounded-md border border-neutral-300 px-3 py-2 text-sm"
          />
          <button
            onClick={sendChatMessage}
            disabled={sending}
            className="rounded-md bg-neutral-900 px-4 py-2 text-sm text-white disabled:opacity-50"
          >
            Send
          </button>
        </div>
      </div>
    </main>
  );
}
