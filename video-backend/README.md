# SMP AI Studio GPU backend

Requires Linux, Python 3.10+, compatible NVIDIA CUDA GPU, substantial RAM and model storage. Wan A14B is a large model; ordinary CPU VPS or Android phones are not suitable.

```sh
cd video-backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
chmod +x runner.py
export VIDEO_RUNNER="$PWD/runner.py"
export VIDEO_API_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
export VIDEO_PUBLIC_URL="https://YOUR-GPU-SERVER-DOMAIN"
uvicorn server:app --host 127.0.0.1 --port 8000
```

Configure an HTTPS reverse proxy to port 8000, with request size and rate limits. Keep the API key private. Use one server worker: job state is currently in memory. Output files remain on disk and require operator cleanup. Video links are bearer-like unguessable URLs; anyone with the link can view them.

In SMP AI Studio, open Plugins > AI Video Tools > Generate video via API. Enter the HTTPS domain followed by /generate and the API key. Select Default/Wan 2.2 or LTX-Video, 720p, and an aspect ratio. Leave image, narration, music and subtitles disabled: the current runner does not implement those options.

The open-source model weights may have separate license conditions. GPU hosting is not guaranteed free. Dependencies and model inference have not yet been tested on a GPU. LTX dimensions are rounded to multiples of 32. Server restart loses pending job status. The current server accepts at most 100 jobs per process.
