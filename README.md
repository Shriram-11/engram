# Engram

Build a local-first assistant that captures and retrieves personal information through conversation. Start with deterministic expense tracking, then add local language models, ideas and notes, semantic retrieval, memory, and bounded workflows.

- [Phase 0 and architecture](docs/phase-0.md) describes the repository layout, dependency rules, and setup checkpoints.
- [Development roadmap](docs/roadmap.md) breaks the product into independently verifiable milestones.
- [AGENTS.md](AGENTS.md) defines how coding assistants should work in this repository.

Engram keeps the browser application in `frontend/` and the FastAPI application in `backend/`. The frontend uses the backend's HTTP API. The first executable milestone is **1.1**, which starts a local FastAPI server and tests its health endpoint.

The backend is organized by layer, with features assembled in `module/`. All records live in one local SQLite database; later search uses FTS5 and, when needed, a SQLite vector extension. AI tools will call the same services through an in-process registry. MCP is optional for external hosts.
