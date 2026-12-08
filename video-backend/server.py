import hashlib
import hmac
import json
import os
import secrets
import subprocess
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

app = FastAPI()
ROOT = Path(os.environ.get("VIDEO_OUTPUT_DIR", "./outputs")).resolve()
ROOT.mkdir(parents=True, exist_ok=True)
TOKEN = os.environ["VIDEO_API_KEY"]
PUBLIC = os.environ["VIDEO_PUBLIC_URL"].rstrip("/")
RUNNER = os.environ["VIDEO_RUNNER"]
if not TOKEN or not PUBLIC.startswith("https://"):
    raise RuntimeError("Set a nonempty API key and HTTPS public URL")

pool = ThreadPoolExecutor(max_workers=1)
lock = threading.Lock()
JOBS_FILE = ROOT / "jobs.json"
JOB_TTL_SECONDS = int(os.environ.get("VIDEO_JOB_TTL_SECONDS", "86400"))
MAX_JOBS = int(os.environ.get("VIDEO_MAX_JOBS", "100"))


def load_jobs():
    try:
        value = json.loads(JOBS_FILE.read_text())
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


jobs = load_jobs()
for _job, _item in jobs.items():
    if _item.get("status") in ("queued", "running", "cancelling"):
        _item.update(
            status="failed",
            error="Backend restarted while job was active",
            finished_at=time.time(),
        )


def save_jobs_locked():
    temporary = JOBS_FILE.with_suffix(".tmp")
    temporary.write_text(json.dumps(jobs, separators=(",", ":")))
    temporary.replace(JOBS_FILE)


def cleanup_jobs_locked():
    cutoff = time.time() - JOB_TTL_SECONDS
    for job, item in list(jobs.items()):
        if item.get("status") in ("completed", "failed", "cancelled") and item.get("finished_at", 0) < cutoff:
            try:
                (ROOT / (job + ".mp4")).unlink(missing_ok=True)
            except OSError:
                pass
            del jobs[job]
    save_jobs_locked()


def media_signature(job, expires):
    payload = f"{job}:{expires}".encode()
    return hmac.new(TOKEN.encode(), payload, hashlib.sha256).hexdigest()


def media_url(job):
    expires = int(time.time()) + 86400
    signature = media_signature(job, expires)
    return f"{PUBLIC}/video/{job}?exp={expires}&sig={signature}"


def valid_media_signature(job, expires, signature):
    try:
        expires_int = int(expires)
    except (TypeError, ValueError):
        return False
    if expires_int < int(time.time()):
        return False
    expected = media_signature(job, expires_int)
    return hmac.compare_digest(signature or "", expected)


class VideoRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=8000)
    model: str = "Default"
    aspect_ratio: str = "9:16"
    quality: str = "720p"
    image_base64: str | None = Field(default=None, max_length=7000000)
    image_mime: str | None = None
    narration: bool = False
    background_music: bool = False
    subtitles: bool = False


def auth(value):
    if not secrets.compare_digest(value or "", "Bearer " + TOKEN):
        raise HTTPException(401, "Invalid video API token")


processes = {}


def run(job, data):
    output = ROOT / (job + ".mp4")
    proc = None
    try:
        with lock:
            if jobs.get(job, {}).get("status") != "queued":
                return
            proc = subprocess.Popen([RUNNER, str(output)], stdin=subprocess.PIPE, text=True)
            processes[job] = proc
            jobs[job]["status"] = "running"
            save_jobs_locked()
        progress_file = Path(str(output) + ".progress")
        deadline = time.monotonic() + 1800
        payload = data.model_dump_json()
        while True:
            try:
                proc.communicate(input=payload, timeout=2)
                break
            except subprocess.TimeoutExpired:
                payload = None
                if time.monotonic() >= deadline:
                    raise
                try:
                    progress = max(0, min(95, int(progress_file.read_text())))
                except (OSError, ValueError):
                    continue
                with lock:
                    if jobs[job]["status"] == "running" and progress > jobs[job].get("progress", 0):
                        jobs[job]["progress"] = progress
                        save_jobs_locked()
        with lock:
            if jobs[job]["status"] == "cancelling":
                jobs[job].update(status="cancelled", finished_at=time.time())
                output.unlink(missing_ok=True)
            elif proc.returncode != 0 or not output.is_file() or output.stat().st_size == 0:
                raise RuntimeError("Video runner failed")
            else:
                jobs[job].update(status="completed", progress=100, finished_at=time.time(), video_url=media_url(job))
            save_jobs_locked()
    except Exception:
        if proc is not None and proc.poll() is None:
            proc.kill()
            proc.wait()
        with lock:
            cancelled = jobs[job].get("status") == "cancelling"
            jobs[job].update(status="cancelled" if cancelled else "failed", finished_at=time.time())
            if not cancelled:
                jobs[job]["error"] = "Video runner failed or timed out"
            output.unlink(missing_ok=True)
            save_jobs_locked()
    finally:
        with lock:
            processes.pop(job, None)
            Path(str(output) + ".progress").unlink(missing_ok=True)
            Path(str(output) + ".tmp").unlink(missing_ok=True)


@app.get("/capabilities")
def capabilities(authorization: str | None = Header(None)):
    auth(authorization)
    return {"text_to_video": True, "image_to_video": os.environ.get("VIDEO_ENABLE_I2V") == "1", "image_models": ["Default", "Wan 2.2"] if os.environ.get("VIDEO_ENABLE_I2V") == "1" else [], "qualities": ["720p"], "narration": False, "background_music": False, "subtitles": False}


@app.post("/generate")
def generate(data: VideoRequest, authorization: str | None = Header(None)):
    auth(authorization)
    if data.model not in ("Default", "Wan 2.2", "LTX-Video") or data.aspect_ratio not in ("9:16", "16:9", "1:1"):
        raise HTTPException(400, "Unsupported model or aspect ratio")
    unsupported = (
        data.quality != "720p"
        or (data.image_base64 is not None and (os.environ.get("VIDEO_ENABLE_I2V") != "1" or data.model == "LTX-Video" or data.image_mime not in ("image/jpeg", "image/png", "image/webp")))
        or data.narration
        or data.background_music
        or data.subtitles
    )
    if unsupported:
        raise HTTPException(
            400,
            "Unsupported request: image-to-video requires enabled Wan I2V and JPEG/PNG/WebP; only 720p without audio or subtitles is supported",
        )
    with lock:
        cleanup_jobs_locked()
        active = sum(item.get("status") in ("queued", "running", "cancelling") for item in jobs.values())
        if len(jobs) >= MAX_JOBS or active >= 3:
            raise HTTPException(429, "Job capacity reached")
        job = uuid.uuid4().hex
        jobs[job] = {"status": "queued", "progress": 0, "created_at": time.time()}
        save_jobs_locked()
    pool.submit(run, job, data)
    return {"status": "queued", "status_url": PUBLIC + "/status/" + job}


@app.get("/status/{job}")
def status(job: str, authorization: str | None = Header(None)):
    auth(authorization)
    with lock:
        if job not in jobs:
            raise HTTPException(404, "Unknown video job")
        result = dict(jobs[job])
        if result.get("status") == "completed":
            result["video_url"] = media_url(job)
        return result


@app.post("/cancel/{job}")
def cancel(job: str, authorization: str | None = Header(None)):
    auth(authorization)
    with lock:
        if job not in jobs:
            raise HTTPException(404, "Unknown video job")
        if jobs[job].get("status") == "running":
            proc = processes.get(job)
            if proc is None:
                raise HTTPException(409, "Worker unavailable")
            jobs[job]["status"] = "cancelling"
            proc.kill()
            save_jobs_locked()
            return {"status": "cancelling"}
        if jobs[job].get("status") != "queued":
            raise HTTPException(409, "Job is not cancellable")
        jobs[job].update(status="cancelled", finished_at=time.time())
        save_jobs_locked()
        return {"status": "cancelled"}


@app.get("/video/{job}")
def video(job: str, exp: str | None = None, sig: str | None = None):
    if not valid_media_signature(job, exp, sig):
        raise HTTPException(401, "Expired or invalid media URL")
    with lock:
        if job not in jobs or jobs[job].get("status") != "completed":
            raise HTTPException(404, "Video not available")
    return FileResponse(ROOT / (job + ".mp4"), media_type="video/mp4")
