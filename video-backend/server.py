import os, secrets, subprocess, threading, uuid, json, time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from fastapi import FastAPI, Header, HTTPException, Request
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
jobs = {}
JOB_TTL_SECONDS = int(os.environ.get("VIDEO_JOB_TTL_SECONDS", "86400"))
MAX_JOBS = int(os.environ.get("VIDEO_MAX_JOBS", "100"))

def cleanup_jobs_locked():
    cutoff = time.time() - JOB_TTL_SECONDS
    for job, item in list(jobs.items()):
        if item.get("status") in ("completed", "failed", "cancelled") and item.get("finished_at", 0) < cutoff:
            output = ROOT / (job + ".mp4")
            try:
                output.unlink(missing_ok=True)
            except OSError:
                pass
            del jobs[job]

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
        raise HTTPException(401)

def run(job, data):
    with lock:
        jobs[job]["status"] = "running"
    try:
        output = ROOT / (job + ".mp4")
        subprocess.run([RUNNER, str(output)], input=data.model_dump_json(),
                       text=True, check=True, timeout=1800)
        if not output.is_file() or output.stat().st_size == 0:
            raise RuntimeError("Runner did not produce MP4")
        with lock:
            jobs[job].update(status="completed", progress=100, finished_at=time.time(),
                             video_url=PUBLIC + "/video/" + job)
    except Exception:
        with lock:
            jobs[job].update(status="failed", finished_at=time.time())

@app.post("/generate")
def generate(data: VideoRequest, authorization: str | None = Header(None)):
    auth(authorization)
    if data.model not in ("Default", "Wan 2.2", "LTX-Video") or data.aspect_ratio not in ("9:16","16:9","1:1"):
        raise HTTPException(400, "Unsupported model or aspect ratio")
    unsupported = data.quality != "720p" or data.image_base64 is not None or data.narration or data.background_music or data.subtitles
    if unsupported:
        raise HTTPException(400, "Current backend supports text-to-video at 720p only; image, voice, music and subtitles are not deployed")
    with lock:
        cleanup_jobs_locked()
        if len(jobs) >= MAX_JOBS or sum(j["status"] in ("queued","running") for j in jobs.values()) >= 3:
            raise HTTPException(429, "Job capacity reached")
        job = uuid.uuid4().hex
        jobs[job] = {"status":"queued", "progress":0}
    pool.submit(run, job, data)
    return {"status":"queued","status_url":PUBLIC+"/status/"+job}

@app.get("/status/{job}")
def status(job: str, authorization: str | None = Header(None)):
    auth(authorization)
    with lock:
        if job not in jobs:
            raise HTTPException(404)
        return dict(jobs[job])

@app.get("/video/{job}")
def video(job: str):
    with lock:
        if job not in jobs or jobs[job]["status"] != "completed":
            raise HTTPException(404)
    return FileResponse(ROOT / (job + ".mp4"), media_type="video/mp4")
