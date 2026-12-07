# SMP AI Studio
Native Android Java starter app. Android 8+. Owner: Sanjoy TechX.
## Build
Upload all files (including .github) to a GitHub repository. Actions > Build Android APK > Run workflow. Download the artifact and extract app-debug.apk. Alternatively use Android Studio with JDK 17, SDK 35 and Gradle 8.9.
## Usage
Open API Settings, select provider, enter your own API key, HTTPS base URL and exact model ID. Fetch models where supported. Cloudflare requires replacing ACCOUNT_ID. Custom supports OpenAI-compatible endpoints. Claude uses native Messages API. Provider compatibility and billing depend on your account. Keys are encrypted using Android Keystore; chat history is local and not encrypted. Messages are sent to the selected provider. New chat clears local history.
## Scope
Text chat, model fetch, provider switching, theme, local history, copy and error handling. No streaming, automatic fallback, image/PDF, voice or token dashboard yet. Not compiled or live API tested in the authoring environment.

## v2.0
Studio tools: choose image/PDF (5 MB maximum), speech recognition, read last reply, reported token usage, opt-in backup provider, and SSE streaming toggle. Configure backup credentials and model separately in API Settings before selecting backup. Backup sends text chat to the chosen second provider; attachments are not forwarded automatically. Image/PDF require a compatible model and endpoint; PDF uses file content blocks (OpenAI-style or Anthropic). Attachments are not retained in history. Streaming is OpenAI-compatible text only; Claude and attachments use non-streaming requests. Token counts include only usage returned by providers; streaming providers may omit usage. Speech recognition and TTS depend on installed Android services. No live API or Android build verification performed.
