"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export default function HomePage() {
  const router = useRouter();
  const [url, setUrl] = useState("");
  const [status, setStatus] = useState<"idle" | "submitting" | "error">("idle");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  async function handleSubmitUrl(e: React.FormEvent) {
    e.preventDefault();
    setStatus("submitting");
    setErrorMsg(null);

    try {
      const res = await fetch(`${API_URL}/api/ingest/url`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        // TODO: replace hardcoded user_id with real auth once Clerk/Auth.js is wired up
        body: JSON.stringify({ url, user_id: "demo-user" }),
      });

      if (!res.ok) throw new Error(await res.text());

      const data = await res.json();
      router.push(`/video/${data.video_id}`);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Something went wrong.");
      setStatus("error");
    }
  }

  return (
    <main className="min-h-screen flex flex-col items-center justify-center px-6">
      <div className="max-w-xl w-full text-center">
        <h1 className="text-4xl font-semibold tracking-tight mb-3">Knowlify</h1>
        <p className="text-neutral-600 mb-10">
          Paste a video link. Get a document, a summary, and a place to ask questions —
          in minutes.
        </p>

        <form onSubmit={handleSubmitUrl} className="flex gap-2">
          <input
            type="url"
            required
            placeholder="https://youtube.com/watch?v=..."
            value={url}
            onChange={(e) => setUrl(e.target.value)}
            className="flex-1 rounded-lg border border-neutral-300 px-4 py-3 text-sm
                       focus:outline-none focus:ring-2 focus:ring-neutral-900"
          />
          <button
            type="submit"
            disabled={status === "submitting"}
            className="rounded-lg bg-neutral-900 px-5 py-3 text-sm font-medium text-white
                       disabled:opacity-50"
          >
            {status === "submitting" ? "Submitting…" : "Process"}
          </button>
        </form>

        <p className="text-xs text-neutral-400 mt-3">
          or{" "}
          <a href="/upload" className="underline">
            upload a video/audio file
          </a>{" "}
          instead
        </p>

        {status === "error" && (
          <div className="mt-8 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">
            {errorMsg}
          </div>
        )}
      </div>
    </main>
  );
}
