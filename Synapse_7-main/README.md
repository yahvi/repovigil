# SYNAPSE — Repo Health Checker (PS-07) & Full-Stack Coding Assistant

SYNAPSE combines the **PS-07 Repo Health Checker** with an integrated, repository-aware **Full-Stack AI Coding Assistant**.
Developers, reviewers, and faculty can scan local folders or public GitHub repositories for documentation, licensing, ignore configuration, oversized files, test availability, and Git-tracked `.env` risks — and interactively generate code, design REST/GraphQL/WebSocket/gRPC APIs, architect databases, debug/review uploaded code, and inspect scanned repository findings inside one workspace.

---

## Key Capabilities

### 1. PS-07 Repository Scanner & Dashboard
- **Dual Scan Modes**: Local project directory scanning and public GitHub REST API scanning (`https://github.com/owner/repo`).
- **Core Repository Checks**:
  - **Documentation**: Detects root `README` variants (`README.md`, `README.rst`, `README.txt`, `README`) and checks content/section presence locally.
  - **Licence**: Detects `LICENSE` / `LICENCE` variants at the repository root.
  - **Ignore Configuration**: Checks root `.gitignore` and inspects common ignore patterns (`.env`, `__pycache__/`, `venv/`, `node_modules/`, `*.log`).
  - **Large File Detection**: Flags files exceeding the configurable MiB threshold (default `1 MiB`) and excludes cache/VCS folders transparently.
  - **`.env` Path & Git Tracking Checks**: Identifies `.env` / `.env.*` paths (excluding `.env.example` templates) without ever reading `.env` file contents, and compares against `git ls-files` / `HEAD`.
  - **Test Availability**: Detects `tests/` directories, Python/JS test files, and test configs (presence check only; does not execute tests).
- **Prioritization, Repo X-Ray, Cleanup Advice & Deployment Demo**: Severity-ranked findings (`Critical`, `High`, `Medium`, `Low`, `Info`), file category breakdown & interactive tree, non-destructive cleanup suggestions, live `demo_before` vs `demo_after` comparison, and JSON/CSV/HTML/text exports.

### 2. SYNAPSE AI Coding Assistant (`ai_assistant/`)
- **12 Selectable Development Modes**:
  1. General AI Assistant
  2. Python Developer
  3. Java Developer
  4. C/C++ Developer
  5. Frontend Developer
  6. Backend Developer
  7. Full-Stack Developer (architecture, directory tree, frontend, backend, DB schema, Dockerfile, `.env.example`)
  8. API Developer (REST `GET/POST/PUT/PATCH/DELETE`, GraphQL, WebSocket, gRPC, OpenAPI 3.1 YAML, JWT/OAuth2, pagination, rate limiting, Postman & pytest tests)
  9. Database Developer (schemas, ER relationships, SQL optimization, CRUD/ORM, migrations)
  10. Code Debugger (Python AST + pattern error detection with Before/After fixes and prevention tips)
  11. Code Reviewer (security, hardcoded secret redaction, code quality)
  12. Repository Health Assistant (grounded in `scanner/` + `reports/`)
- **Multi-Turn Conversation Context**: Remembers preferred language, active topic, recent code snippets, and attached repository scan results across follow-up prompts (`explain line by line`, `optimize`, `write tests`, etc.).

---

## Supported Languages & Frameworks

- **Programming Languages (19):** Python, Java, C, C++, C#, JavaScript, TypeScript, PHP, Go, Rust, Ruby, Kotlin, Swift, Dart, R, MATLAB, SQL, Bash, PowerShell.
- **Web Technologies:** HTML5, CSS3, JavaScript, TypeScript, React, Next.js, Angular, Vue.js, Tailwind CSS, Bootstrap.
- **Backend Frameworks:** Python Flask, Django, FastAPI, Node.js, Express.js, Java Spring Boot, ASP.NET Core, Laravel, Ruby on Rails.
- **Mobile Frameworks:** Flutter, React Native, Android Kotlin, iOS Swift.
- **Databases:** MySQL, PostgreSQL, SQLite, MongoDB, Firebase, Redis, SQL Server.

---

## Modular AI Architecture

`ai_assistant/` uses a pluggable provider pattern configured strictly on the server:
- **`LocalRuleEngineProvider` (`AI_PROVIDER=local`, default):** Deterministic local coding, AST debugging, full-stack blueprint, API/OpenAPI, database schema, and repository Q&A engine that runs 100% offline with zero external AI API calls or API keys.
- **`OpenAIProvider` (`AI_PROVIDER=openai`, optional):** Official OpenAI Python SDK integration reading `OPENAI_API_KEY` and `AI_MODEL` from server environment variables (lazy-imported only when configured; handles timeouts, rate limits, streaming, and token usage tracking cleanly without exposing keys to the browser).

---

## Project Structure

- `web_app.py` & `web/` — Main stdlib HTTP server + Rose Pink / Plum Blush glassmorphic 3D web dashboard & AI Assistant UI
- `ai_assistant/` — Modular conversational assistant (`chatbot.py`, `providers.py`, `prompts.py`, `context_builder.py`, `language_detector.py`, `code_generator.py`, `code_reviewer.py`, `api_assistant.py`, `conversation_manager.py`, `security.py`)
- `scanner/` — Modular PS-07 scanning, prioritization, X-Ray, and cleanup modules
- `reports/` — Automatic review note and JSON/CSV/HTML/text report generators
- `utils/` — Input validation, safe directory traversal, and GitHub REST API client
- `app.py` — Streamlit dashboard (alternative UI)
- `repocheck.py` — Command-line scanner (`text`, `json`, `csv`, `html`)
- `samples/` — `good`, `bad`, `messy`, `demo_before`, and `demo_after` sample projects
- `tests/` — Automated `unittest` suite
- `.env.example` — Placeholder environment template (no real keys)

---

## API Documentation

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/health` | Server liveness check |
| `GET` | `/api/samples` | Lists bundled sample paths |
| `POST` | `/api/scan` | Runs local or GitHub repository health scan |
| `GET` | `/api/assistant/capabilities` | Lists 12 modes, languages, frameworks, and active provider name |
| `POST` | `/api/chat` | Multi-turn conversational coding, full-stack, DB, or repo Q&A |
| `POST` | `/api/code/generate` | Generates structured language/framework code snippets |
| `POST` | `/api/code/explain` | Line-by-line explanation of pasted/uploaded source code |
| `POST` | `/api/code/debug` | Static AST & pattern debugging with Before/After fixes |
| `POST` | `/api/code/review` | Code review highlighting security risks and quality improvements |
| `POST` | `/api/api-assistant/generate` | Generates REST/GraphQL/WebSocket/gRPC specs, OpenAPI & tests |
| `POST` | `/api/project/analyze` | Scans a local folder or GitHub repo and attaches context to chat |
| `GET` | `/api/chat/history` | Retrieves session list and message history (`?conversation_id=...`) |
| `DELETE` | `/api/chat/history` | Clears a conversation or all stored chat history |

---

## Installation & Configuration

Python **3.10 or newer** is required.

```sh
pip install -r requirements.txt
```

Optional: to enable the external OpenAI provider instead of the default offline engine, install `openai>=1.0.0`, copy `.env.example` to `.env` (never commit `.env`), and set environment variables server-side:

```sh
# Offline local engine (default — no API key needed):
AI_PROVIDER=local

# Optional OpenAI SDK provider:
AI_PROVIDER=openai
AI_MODEL=gpt-4o-mini
OPENAI_API_KEY=<set on server environment only>
```

---

## Running the Application

### Web Dashboard + AI Coding Assistant (Recommended)

```sh
python web_app.py --open
```

Then open `http://127.0.0.1:8000` (use the **AI Assistant** tab at `?tab=assistant` for the chatbot, or **Demo & Future** at `?tab=demo` for the live deployment walkthrough).

### Running the Scanner via Streamlit or CLI

```sh
# Streamlit dashboard
streamlit run app.py

# CLI scanner
python repocheck.py samples/good
python repocheck.py samples/bad --full
python repocheck.py samples/messy --threshold 1.0 --format json
python repocheck.py --github https://github.com/AiNexus-Club/Synapse_7
```

Exit codes for CLI: `0` for completed scan, `1` for read/API problems, and `2` for invalid CLI arguments.

---

## Deploying Backend on Render & Frontend on Vercel

SYNAPSE supports split cloud deployment via [render.yaml](render.yaml) (Python backend) and [vercel.json](vercel.json) (static frontend):

### Step 1: Deploy Backend on Render
1. Push your repository to GitHub.
2. In **Render Dashboard -> New + -> Web Service** (or **Blueprints** using `render.yaml`), connect this repository:
   - **Runtime:** Python 3 (`PYTHON_VERSION=3.12.6`)
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `python web_app.py` (auto-binds `0.0.0.0:$PORT`)
   - **Health Check Path:** `/api/health`
3. Set Render environment variables:
   - `AI_PROVIDER=local` (or `openai` + `OPENAI_API_KEY` + `AI_MODEL=gpt-4o-mini`)
   - `SYNAPSE_ALLOW_VERCEL_PREVIEWS=true`
   - `SYNAPSE_CORS_ORIGIN=https://<your-vercel-domain>.vercel.app`
4. Copy your deployed Render URL (e.g., `https://synapse-repo-health-api.onrender.com`).

### Step 2: Deploy Frontend on Vercel
1. In **Vercel -> Add New Project**, import this repository (`vercel.json` sets `outputDirectory: "web"` and runs `node scripts/build_vercel.js`).
2. Add Environment Variable in Vercel:
   - `BACKEND_API_URL=https://synapse-repo-health-api.onrender.com`
3. Deploy! You can also change or reconnect the backend URL at any time from the **`API: ...`** button in the dashboard topbar (no redeploy needed).

_Note: When the backend runs on Render's remote container, bundled sample paths (`samples/good`, `samples/demo_before`, etc.), public GitHub URL scanning, and all AI Assistant features work directly; arbitrary paths from your personal hard drive require running `python web_app.py` locally._

---

## Chrome / Edge Browser Extension (`browser_extension/`)

1. Start the backend locally (`python web_app.py`) or deploy it on Render.
2. Open `chrome://extensions` (Chrome) or `edge://extensions` (Edge) and enable **Developer mode**.
3. Click **Load unpacked** and select the `browser_extension/` folder.
4. Click the **SYNAPSE** toolbar icon:
   - Automatically detects `https://github.com/owner/repo` from your active tab to scan repositories.
   - Connects to `http://127.0.0.1:8000` by default (click the `⚙` icon inside the popup to point it at your Render URL if desired).
   - Provides **Repo Scanner**, **AI Assistant (12 modes + page text selection grab)**, and **Quick Debug & API Generator** tabs.

---

## Running Tests

```sh
python -B -m unittest discover -s tests -v
```

Automated tests cover all PS-07 scanner modules, CLI/GitHub handling, all `ai_assistant` modes/languages/security/history, mocked OpenAI error states (zero paid API calls), and all HTTP `/api/*` endpoints.

---

## Security & Privacy Limitations

- **Untrusted Data Treatment**: Repository paths, source code, and chat inputs are never executed automatically.
- **`.env` Privacy**: The scanner inspects `.env` filenames and `git ls-files` metadata only — `.env` contents are never read or displayed, and file uploads to the chatbot block `.env` / `.env.*` files (except `.env.example`) as well as files exceeding `128 KiB`.
- **Credential Protection & Sanitization**: `OPENAI_API_KEY` stays strictly server-side, prompt-injection patterns are filtered, API endpoints enforce request size limits (`256 KiB`) and sliding-window rate limiting, outputs redact token/key patterns, and all frontend Markdown/code rendering HTML-escapes text before styling.
- **Static Checks vs. Security Audits**: SYNAPSE performs first-pass structural/AST/pattern inspection and does **not** claim to execute generated code or replace full SAST/DAST penetration testing or dependency CVE audits.
