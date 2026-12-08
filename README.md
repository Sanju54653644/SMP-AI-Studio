# SMP AI Studio

Native Android Java AI workspace for Android 8.0+ (`minSdk 26`), package `com.smp.aistudio`. Owner: Sanjoy TechX.

## Build

The repository includes a pinned Gradle 8.9 wrapper. Use JDK 17 and Android SDK platform/build-tools 35:

```bash
./gradlew :app:assembleDebug
```

GitHub Actions remains **manual only** (`workflow_dispatch`). It builds and uploads a debug APK; it does not run on push or pull requests and no release signing key is stored in the repository.

## Current app features

The app includes configurable HTTPS AI providers, encrypted API-key storage, OpenAI-compatible chat with optional SSE streaming, Anthropic Messages requests, retries and an explicitly configured backup provider, Markdown rendering, image/PDF/text attachments, speech recognition input, text-to-speech, encrypted local chat history/archives/memory, safe prompt-plugin ZIP import, direct public GitHub plugin download/search/update/remove, Google Sign-In/Firebase account namespaces, password-encrypted export/import, and encrypted Google Drive app-data synchronization.

Video tools support prompt authoring and an external HTTPS video backend contract. The checked-in backend currently supports **text-to-video at 720p** using Wan/LTX pipelines on a CUDA host. Wan image-to-video is opt-in via `VIDEO_ENABLE_I2V=1` and requires GPU validation. Narration, music, subtitles and 1080p/4K remain unsupported; they are not faked or silently accepted.

## Google/Firebase setup

Register `com.smp.aistudio` and every debug/release signing SHA-1/SHA-256 fingerprint in Firebase Authentication and the Google OAuth configuration. Enable the Google provider and use the generated web client ID in `google-services.json`. Error 10 almost always means a package/signing-fingerprint/OAuth-client mismatch. The repository configuration is not proof that the Firebase Console is correctly configured.

### Stable CI signing

Set GitHub Actions secrets `KEYSTORE_B64` (base64 keystore, alias `smp`) and `KEYSTORE_PASSWORD`. Register printed SHA-1 and SHA-256 in Firebase and replace `app/google-services.json`. Never commit the keystore. Export local data before changing signing keys.

## GitHub accounts

Open Studio tools > GitHub accounts. Create a GitHub OAuth app, enable Device Flow and enter its Client ID. No client secret is needed. Select public_repo or repo scope; the latter grants broad private repository access. Tokens are encrypted per app account. Supports 50 recent repositories, 100 branches and UTF-8 files up to 100 KB; workflow editing is disabled. Commits require confirmation and the current file SHA. Disconnect removes local credentials; revoke authorization in GitHub Settings > Applications. Live OAuth and Android tests remain required.

## Video backend requirements

`video-backend/` is a separate FastAPI service. Deployment requires Linux, Python dependencies, a compatible NVIDIA CUDA GPU, Wan/LTX model weights and licenses, FFmpeg/imageio support, `VIDEO_API_KEY`, `VIDEO_PUBLIC_URL` (HTTPS), and `VIDEO_RUNNER`. Job metadata is persisted in `VIDEO_OUTPUT_DIR/jobs.json`; active jobs are marked failed after a backend restart rather than falsely reported as running. Completed media is served through a 24-hour HMAC-signed URL and output retention is controlled by `VIDEO_JOB_TTL_SECONDS`. A production deployment still needs a durable worker queue and HTTPS reverse proxy.

Run the backend syntax check with:

```bash
python3 -m py_compile video-backend/server.py video-backend/runner.py
```

## Plugin safety

GitHub installation downloads a public default-branch ZIP, enforces archive/manifest size limits, accepts only a prompt `plugin.json`, records source/version/SHA-256 metadata, and never executes plugin code. Search uses the unauthenticated public GitHub API and is subject to GitHub rate limits. ZIP path traversal and duplicate manifests are rejected.

## Privacy and limitations

Chat history, archives, memory, API keys, attachments and video history are encrypted at rest with Android Keystore-backed AES-GCM. Password exports use PBKDF2-HMAC-SHA256 plus AES-GCM. Cleartext HTTP is disabled. Screenshots and system screen sharing are intentionally permitted by the current window policy; the app does not implement its own MediaProjection recording service. Copy/share actions can intentionally send selected content outside the app.

No provider credentials, Firebase Console access, CUDA GPU, model weights, Android emulator/device, or release signing key are included. Therefore live provider calls, Google OAuth/Drive flows, GPU inference, Android 8–16 runtime behavior and release APK signing must be verified in the owner's environment before production claims.
