# Grimoire AI | A local assistant for my home lab

I built Grimoire to make it easier to troubleshoot the servers and services I run at home. I can search my setup notes, ask questions about them and check logs without sending those files to a cloud AI service.

[Release v0.10.0](https://github.com/writchcraft/grimoire-ai/releases/tag/v0.10.0) · [Try the demo](docs/demo.md) · [Run locally](#quick-start) · [Read the tests](docs/validation.md)

## From an error message to a source

When a website stops responding, I start by checking which connection failed and how often. In this sample, Grimoire found **four refused connections to `api:8080`** in six lines of sample logs. I can go straight to lines 2–5 and check the error myself.

![Grimoire showing four connection errors, one warning and the original lines from a fictional proxy log](docs/screenshots/log-analysis.png)

*I used Python to count errors and group repeated messages. This part works with the AI model switched off. The log tells me the connection failed, but I'd still need to check why.*

I can save the investigation as a [Markdown report](docs/screenshots/incident.png). If I need to check which port a service should use, I can ask the assistant to look it up in my setup notes.

## How the AI finds an answer

Say I ask **“What port does Grafana use?”** My [example setup notes](data/examples/monitoring.md) list Grafana on port 3000 and Prometheus on 9090. Both numbers appear together, so I want to see which line supports the answer.

![Grimoire answering the Grafana question with the supporting lines from monitoring.md](docs/screenshots/assistant.png)

1. **Python** splits the uploaded notes into shorter sections and keeps track of the filename and line numbers. I used **SQLite** to store those sections and search for exact terms such as `3000`.
2. **MiniLM** converts each section and the question into lists of numbers called embeddings. **Qdrant** compares them to [find passages with similar meaning](backend/app/rag/retrieval.py), even when I phrase the question differently.
3. **Qwen** runs on my machine through **llama.cpp**. In knowledge mode, Grimoire uses the retrieved passages to answer and shows the sources. If nothing meets the search threshold, it says it couldn't find enough information.

This approach is called **retrieval-augmented generation (RAG)**. I can update a setup guide and index the new version without training a model. I still check the citations because even a correct quote can come from outdated notes.

## What happens when a setup guide changes?

I tried changing Grafana's port in my sample notes from 3000 to 3100. I wanted the assistant to find the new port without losing the original instructions.

![Two versions of monitoring.md, with one current and one available to restore](docs/screenshots/versions.png)

Under **Knowledge**, upload an edited file with the same source path and service label. Browser uploads use the filename as the path. The new revision becomes **Current**. Choose **Make current** on an archived copy to roll back. Uploading identical content again keeps your selection. Deleting the current revision promotes the newest remaining one.

I used [SQLite](backend/app/services/storage.py) to keep the selection across restarts. I filter both keyword searches and Qdrant's similarity search before ranking results so older versions can't take up the available places. When opening an older database, Grimoire uses the most recent upload in each group by default.

Changing the service label starts a separate group. Saved chats keep their original quotes. Start a fresh chat after changing a guide if you want to exclude earlier conversation context. Archived uploads still take up disk space and remain on the server until deleted.

## Picking up an investigation later

I added **Saved chats** so I could close the browser and come back to an answer with the source material still attached. In this example I renamed the Grafana conversation, searched for it and reopened the original answer about port 3000.

![Saved conversations with search, rename and delete controls for three example questions](docs/screenshots/history.png)

Tick **Save locally** before sending a question. Open **Saved chats** to search titles, rename a conversation, continue it or delete it. Reopening a saved conversation turns saving on for follow-up questions. Untick the box to stop saving new replies.

I used [FastAPI and SQLite](backend/app/api/conversations.py) to store completed questions and answers, timestamps, the model selection and quoted sources. The browser skips live observations and interrupted replies. Only the most recent 12 messages go back into the chat request, and switching modes resets that context.

Saving is off by default. Saved conversations live on the server in `conversations.sqlite3` under the data directory. Anyone with access to this single-user app can read them. Quoted excerpts remain in saved chats even after you delete the source file. Delete the chat separately to remove its saved copy.

## What else I can check

I used **FastAPI** to connect the Python backend to a browser interface written in JavaScript. From there I can do three things that help during an investigation.

- [Analyse logs](backend/app/services/log_analysis.py), add my own notes and download a Markdown incident report.
- Check whether a service name resolves to an address, a port accepts connections, an HTTPS certificate is valid or a web page responds. These [manual checks](docs/service-monitoring.md) stay separate from what my notes say.
- Inspect [Windows system information](docs/host-inspection.md) and [recent events](docs/windows-events.md) with read-only access. Grimoire can't restart services or run shell commands for me.

[Service inventory](docs/screenshots/services.png) · [Document uploads](docs/screenshots/knowledge.png) · [Incident report](docs/screenshots/incident.png) · [Assistant](docs/screenshots/assistant.png)

## What I tested

I tested local generation and document search on Windows with Qwen2.5 1.5B and MiniLM, including restart and [backup and restore](docs/deployment-report.md). The [model tests](docs/real-model-acceptance.md) caught mistakes in log summaries. That's why the original log lines remain visible alongside any optional AI explanation.

**Version 0.10.0 is for one trusted user.** It has no login screen. Keep it on localhost and avoid uploading secrets. Linux and Docker deployment still need end-to-end testing.

## Quick start

For the Windows setup I tested, follow the [native Python instructions](docs/setup.md). You can try **Logs & incidents** without downloading a model. For chat and document search, use the [tested model files and checksums](docs/acceptance-models.json).

### Docker Compose

The [Linux guide](docs/deployment.md) covers Docker Engine and Compose v2. The image uses the CPU, so CUDA is optional. Supply both GGUF model files before starting.

```bash
git clone https://github.com/writchcraft/grimoire-ai.git
cd grimoire-ai
cp .env.example .env
mkdir -p models
# Explicitly place your generation model at models/chat.gguf
# and your embedding model at models/embed.gguf before starting.
docker compose up -d --build
```

Open [Grimoire](http://localhost:7864). Refresh status during loading. Missing or broken weights leave the application available in a degraded state. General chat only needs generation; uploads and knowledge retrieval need embeddings too. Startup never downloads weights. Model files/directories are ignored by Git and mounted read-only into Docker.

On PowerShell use `Copy-Item .env.example .env` and `New-Item -ItemType Directory -Force models`. Set `GRIMOIRE_MODELS_DIR` for another host directory. Compose model paths refer to `/models/...` inside the container. See [setup](docs/setup.md) for shell-based development, optional Ollama, CPU/GPU builds and reindexing existing documents.

### Try the fictional infrastructure

1. In **Knowledge**, upload `data/examples/monitoring.md`, `reverse-proxy.yaml` and `database.json`.
2. Ask “What port does Grafana use?”, “How is PostgreSQL configured?” or “How do I restart my reverse proxy?” in **Indexed knowledge** mode. Inspect the source excerpts.
3. Search for `3000` or `reverse-proxy.yaml`. Lexical search does not call a model. See the [demo checks](docs/demo.md) for negative questions and restart verification.
4. In **Logs & incidents**, load `data/examples/proxy-incident.log` and choose **Analyse logs**, initially without model explanation.
5. Add notes from `data/examples/incident-notes.txt`, create an incident, and download Markdown.
6. Add a fictional service in **Services**. Inventory is searchable; upload a runbook for inventory facts you want in knowledge chat.

Examples contain only documentation addresses and no real infrastructure details. The [full demo](docs/demo.md) lists expected evidence, duplicate/version behavior and explicit acceptance checks.

## Command-line companion

Install the backend into your activated Python 3.12+ environment with `pip install -e './backend'` (add `[native]` for local inference; see [setup](docs/setup.md)). The CLI shares application services and shell-based `GRIMOIRE_` configuration with the web app:

```bash
grimoire doctor
grimoire serve
grimoire status
grimoire knowledge ingest ./data/examples/
grimoire evaluate
grimoire evaluate --json --output .cache/evaluation.json
```

`serve` runs the UI/API on loopback port 7864. Other commands include `models list`, `models inspect`, explicit `models verify`, `knowledge search "grafana port"`, `logs analyse example.log`, `demo`, and `validate`. `backup create <directory>` snapshots persistent state; `backup restore <backup> <new-data-directory>` validates and restores it. Diagnostics support `--json` and never download weights or install dependencies. See [CLI behavior](docs/setup.md#command-line-interface) and [backup/restore](docs/deployment.md#backup-and-restore).

## Architecture

```mermaid
flowchart TD
    Browser[Browser · loopback port 7864] --> Web[Nginx · static HTML/CSS/JS]
    Web --> API[FastAPI · REST + NDJSON streams]
    API --> Chat[Chat / evidence assembly]
    API --> Ingest[Validate → parse → chunk]
    API --> Logs[Log heuristics / incident Markdown]
    API --> Search[Full-text search / inventory]
    Chat --> Vector[Embedded Qdrant · cosine index]
    Ingest --> Embed[Embedding provider]
    Embed --> EmbeddingGGUF[Separate local embedding GGUF]
    Embed -. optional .-> Ollama[Optional Ollama]
    Chat --> Provider[ModelProvider interface]
    Logs -. optional explanation .-> Provider
    Provider --> Native[llama-cpp-python → local generation GGUF]
    Provider -. optional .-> Ollama
    Ingest --> DB[(SQLite · chunks / vectors / metadata / FTS5 / services)]
    Search --> DB
    DB -->|rebuild on startup| Vector
```

SQLite keeps the documents and embeddings on disk. Grimoire rebuilds the Qdrant search index in memory when it starts. [Architecture decisions](docs/architecture.md)

<details>
<summary>Configuration, API endpoints and model selection</summary>

## Configuration

Compose reads `.env`; native development reads environment variables. All names below use the common `GRIMOIRE_` prefix, omitted in the table.

| Variable | Default | Purpose |
| --- | --- | --- |
| `PORT` | `7864` | Loopback host port for Compose and native development |
| `AI_PROVIDER` | `native` | Generation backend: `native` or `ollama` |
| `EMBEDDING_PROVIDER` | `native` | Independent embedding backend: `native` or `ollama` |
| `MODELS_DIR` | `./models` | Compose host directory mounted read-only at `/models` |
| `NATIVE_MODEL_PATH` | unset; Compose `/models/chat.gguf` | Generation GGUF |
| `NATIVE_EMBEDDING_MODEL_PATH` | unset; Compose `/models/embed.gguf` | Separate pooled embedding GGUF |
| `NATIVE_CONTEXT_SIZE` | `8192` | Generation context tokens (also Ollama `num_ctx`) |
| `NATIVE_EMBEDDING_CONTEXT_SIZE` | `2048` | Embedding context tokens; truncation disabled |
| `NATIVE_GPU_LAYERS` | `0` | CPU default; `-1` requests GPU offload with a compatible build |
| `NATIVE_THREADS` | unset | Binding chooses threads; optional positive integer |
| `NATIVE_CHAT_FORMAT` | unset | GGUF chat template; optional binding format override |
| `MAX_OUTPUT_TOKENS` | `2048` | Output limit; leave room in model context |
| `OLLAMA_URL` | `http://ollama:11434` in Compose | Model endpoint; native default `http://127.0.0.1:11434` |
| `MODEL` | `qwen2.5:3b` | Optional Ollama chat model |
| `EMBEDDING_MODEL` | `nomic-embed-text` | Embedding identifier; changes require deleting/re-ingesting documents |
| `DATA_DIR` | `/app/data` in Compose | SQLite directory; native default `data/runtime` |
| `MAX_UPLOAD_BYTES` | `2097152` | Per-file 2 MiB limit; configuration ceiling 10 MiB |
| `RETRIEVAL_THRESHOLD` | `0.45` | Minimum cosine similarity; tune against your corpus |
| `LOG_LEVEL` | `INFO` | Application log level |
| `CONTEXT_CHARS` | `12000` | Retrieved-context/general-history character budget |
| `REQUEST_TIMEOUT` | `120` | Ollama HTTP timeout; native calls cannot be force-interrupted |
| `ALLOWED_HOSTS` | `["localhost","127.0.0.1","[::1]"]` | JSON host allowlist |

Knowledge selection uses a task-specific 512-token limit; structured log interpretation uses 384. `MAX_OUTPUT_TOKENS` controls general chat. Incomplete native/Ollama outputs are detected and rejected; an oversized prompt can still exceed the context.

The last three settings need shell variables for native mode or explicit Compose environment overrides. Compose always mounts data at `/app/data`.

## API

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/health` | Liveness |
| GET | `/api/status` | Model availability and index counts |
| POST | `/api/chat` | General/knowledge chat, optional NDJSON stream |
| POST | `/api/documents/upload` | Multipart file and optional service label |
| POST | `/api/documents/ingest` | Supplied text, filename, source label and service |
| GET / DELETE | `/api/documents`, `/api/documents/{id}` | List metadata / remove document, chunks and vectors |
| POST | `/api/documents/{id}/activate` | Make an archived revision current for search and chat |
| GET / POST | `/api/conversations` | List saved chats or save a completed turn |
| GET / POST / DELETE | `/api/conversations/{id}` | Reopen, rename or delete a saved chat |
| GET | `/api/search?q=...` | Text/inventory search; optional `service`, `document_type`, `source`, `limit` |
| POST | `/api/logs/analyse` | Patterns and optional explanation |
| POST | `/api/incidents/summarise` | Markdown incident from logs/notes |
| GET / POST / DELETE | `/api/services`, `/api/services/{id}` | List/create inventory / delete by ID |

Backend schema: `/openapi.json`. Interactive API docs are disabled to avoid CDN dependencies. `source_path` is a metadata label, never a server filesystem read.

```bash
curl http://localhost:7864/api/documents/upload \
  -F 'file=@data/examples/monitoring.md' -F 'service=grafana'
curl http://localhost:7864/api/chat \
  -H 'Content-Type: application/json' \
  -d '{"message":"What port does Grafana use?","mode":"knowledge","stream":true}'
curl 'http://localhost:7864/api/search?q=3000&document_type=md'
```

Streams emit `sources`, `token`, then `done`. Knowledge responses are buffered until validation completes; general chat streams tokens. Failures emit `error` without `done`, potentially after HTTP 200. In knowledge mode, `grounded` means selected complete evidence lines passed source/excerpt checks, not that the evidence is true or relevant. `claims` maps excerpts to retrieved labels. `quality` distinguishes validated selections, insufficient evidence and rejected model output. General chat remains unvalidated.

## Generation registry and routing

I can [register several local models](docs/models.md) and choose one in the browser or CLI. Auto uses the 1.5B model. Only one generation model loads at a time. The separate embedding model stays the same so the search index remains usable. [Model comparison results](docs/routing/report.md)

</details>

## Repository structure

```text
backend/
  app/ai/           protocols, registry, native and Ollama adapters
  app/api/          REST handlers
  app/core/         configuration, logging, guards, errors
  app/ingestion/    validation, parsers, line-aware chunks, pipeline
  app/rag/          retrieval and evidence prompt assembly
  app/services/     storage.py (SQLite/Qdrant/FTS/inventory), log_analysis.py
  app/models.py     request and source schemas
  app/main.py       application factory and lifecycle
  tests/            API, parsing, retrieval, persistence, provider tests
frontend/
  src/              DOM interface, streaming decoder, styles
  public/           local branding
  tests/            stream decoding / errors
data/examples/      fictional runbooks, configs, logs and notes
docs/               architecture, setup, demo, security, validation
scripts/dev.py      same-origin native development server
docker-compose.yml local deployment and persistent volumes
```

## Development and tests

See [contribution guidelines](CONTRIBUTING.md) and the [Git workflow](docs/git-workflow.md)
for focused branches, commits and integration. Run `python scripts/check.py` with
the development environment activated for the local publication gate, including
tracked-file hygiene, Python checks and frontend checks. Docker and real-model
acceptance remain separate checks in the [release checklist](docs/release-checklist.md).

```bash
python -m venv .venv
source .venv/bin/activate   # PowerShell: .venv\Scripts\Activate.ps1
pip install -r backend/requirements.lock -e './backend[dev]'
python scripts/dev.py      # http://127.0.0.1:7864; run from repository root
```

For native inference install `pip install -r backend/requirements-native.lock -e './backend[native,dev]'`, then set GGUF paths in your shell. The development script does not load Compose's `.env`. The base install and tests need no native binding or model weights. See [setup](docs/setup.md).

```bash
python -m pytest backend/tests -q
python -m ruff check backend scripts
python -m ruff format --check backend scripts
npm run check --prefix frontend
npm test --prefix frontend
docker compose config --quiet
docker compose build
```

Tests use provider fakes, fake native bindings and HTTPX mock transports. They require no model weights, Docker daemon or internet. CI defines Python 3.12/3.13 checks, JavaScript checks and container builds. See [validation notes](docs/validation.md) for what has actually run.

## Security and privacy

Only the frontend is host-published, on loopback. The app has no built-in authentication, so do not expose it to a LAN or internet without an authenticated TLS gateway. Trusted Host validation and same-origin write checks reduce browser-origin attacks. Backend and Ollama ports stay private.

Uploads have byte limits, sanitized filenames, UTF-8/binary validation and safe parsing. There is no dynamic evaluation, shell or infrastructure execution. The UI renders untrusted content as text. No cloud AI or telemetry exporter is enabled by default.

Prompt injection remains a risk: source text is untrusted, models may ignore instructions, and similarity does not establish truth. Do not upload secrets. Embeddings and excerpts are sensitive too. See [the threat model](docs/security.md).

## Current limitations

- Run one backend worker per data directory. The in-memory search index is intended for a small collection of documents.
- Upload UTF-8 text files. PDFs, images and compressed logs aren't supported. Unsaved chats disappear when the tab closes.
- The log analyser uses patterns and counts. It shows up to 80 events and sends at most 12 highlighted events to the optional local model. Time ranges follow the order of the input.
- The [follow-up tests](docs/heldout/after-general-fixes-report.md) passed 22 question sets and five cases where the assistant should decline to answer. I used these examples while improving Grimoire, so they can't predict accuracy on unfamiliar documents.

## Roadmap

Next I want to test Linux deployment and recovery, check answers against a fresh set of questions and compare revisions side by side before switching between them.

[DNS checks](docs/dns-inspection.md) · [TCP connections](docs/tcp-diagnostics.md) · [TLS certificates](docs/tls-inspection.md) · [Security](docs/security.md) · [MIT licence](LICENSE)
