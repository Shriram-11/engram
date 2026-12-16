# Engram

Build a local-first assistant that captures and retrieves personal information through conversation. Start with deterministic expense tracking, then add local language models, ideas and notes, semantic retrieval, memory, and bounded workflows.

- [Phase 0 and architecture](docs/phase-0.md) describes the repository layout, dependency rules, and setup checkpoints.
- [Development roadmap](docs/roadmap.md) breaks the product into independently verifiable milestones.
- [AGENTS.md](AGENTS.md) defines how coding assistants should work in this repository.

Engram keeps the browser application in `frontend/` and the FastAPI application in `backend/`. The frontend uses the backend's HTTP API. Phase 1 provides manual expense tracking through the local API and browser interface.

The backend is organized by layer, with features assembled in `module/`. All records live in one local SQLite database; later search uses FTS5 and, when needed, a SQLite vector extension. AI tools will call the same services through an in-process registry. MCP is optional for external hosts.

- [Phase 1 plan and evidence](docs/phase-1.md)
- [Changelog](CHANGELOG.md) records milestone outcomes.

## Local development (Windows PowerShell)

```powershell
uv sync --project backend
uv run --project backend uvicorn engram.main:app --host 127.0.0.1 --port 8000
uv run --project backend pytest backend/tests -q
```

Open the [local Engram app](http://127.0.0.1:8000/) after starting the server. Data defaults to the ignored `data/engram.db`; set `ENGRAM_DB_PATH` to choose another SQLite file. Expenses use INR and integer paise.
