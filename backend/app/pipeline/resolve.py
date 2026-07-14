"""
Resolves a public video URL (YouTube, Vimeo, Loom, etc) to a local audio
file we can send to the transcription provider. For direct uploads, this
step is skipped -- we already have the file in object storage.
"""

import subprocess
import tempfile
import os


def resolve_url_to_audio(url: str) -> str:
    """
    Downloads best audio from `url` via yt-dlp, extracts to a normalized
    WAV/M4A via ffmpeg (yt-dlp can do this in one step with --extract-audio),
    and returns the local file path.

    Raises subprocess.CalledProcessError on failure -- caller (the Celery
    task) should catch this and mark the job as failed with a useful
    error_message rather than a raw traceback.
    """
    tmp_dir = tempfile.mkdtemp(prefix="cognivault_")
    output_template = os.path.join(tmp_dir, "%(id)s.%(ext)s")

    cmd = [
        "yt-dlp",
        "-x",  # extract audio only
        "--audio-format", "wav",
        "--audio-quality", "0",
        "-o", output_template,
        url,
    ]
    subprocess.run(cmd, check=True, capture_output=True, text=True)

    files = os.listdir(tmp_dir)
    if not files:
        raise RuntimeError(f"yt-dlp produced no output for {url}")

    return os.path.join(tmp_dir, files[0])
