# Repository instructions

## Working on a milestone

- Use progressive disclosure via [docs/README.md](docs/README.md): read [docs/codebase-map.md](docs/codebase-map.md) to locate files and learned gotchas instead of scanning the repo, [docs/coding-standards.md](docs/coding-standards.md) when writing or reviewing code, and the active milestone in [docs/roadmap.md](docs/roadmap.md) plus [docs/phase-0.md](docs/phase-0.md) before changing code.
- Keep `docs/` lean (only *what is where* and *what was learned*); update [docs/codebase-map.md](docs/codebase-map.md) when adding files, routes, or durable gotchas, and turn repeated mistakes into tests or Ruff rules rather than prose.
- Keep changes within the milestone being worked on. If a new dependency or shared abstraction is needed, describe the concrete use case and how to verify it.
- The primary chat and maintainer plan phases and coordinate; GPT Terra handles implementation and repository edits; GPT Luna or a similar smaller model runs tests and routine verification and reports evidence. Preserve the learning intent by explaining decisions and verification.
- When finishing a milestone, report the observed verification results and any open items.
- Create a focused local Git commit for each completed, verified milestone; push only when requested.

## Architecture

- Keep the browser application in `frontend/` and Python code and tests in `backend/`. The frontend uses the HTTP API through its own client.
- Organize the backend by layer: `domain_model/models/` for database models, `domain_model/dtos/` for typed service inputs and outputs, and `domain_model/repositories/` for queries and mapping. Do not use a generic `models.py` or `domain_model.py`.
- Services enforce business rules and own transaction boundaries; controllers handle HTTP. The singular `module/` assembles and registers features, while `main.py` starts the application.
- Put SQLite connections, sessions, and migrations in `storage/`, and outbound integrations such as Ollama in `clients/`. Keep all records in one local SQLite database.
- AI tools call the same application services through an in-process registry. MCP is an optional adapter for exposing selected tools to an external host; Engram itself does not require it.
- Use SQLite FTS5 for keyword search in phase 5. Add semantic search only when needed through a SQLite vector extension; evaluate Vec1 then. Keep embeddings and indexes in the same database.
- Keep the default runtime local. Use synthetic fixtures for tests and evaluation, and keep personal records and generated data out of version control.

## Verification

- Use the existing test command once it is documented in the README. Add targeted tests for new business rules, data migrations, and user-visible failure cases.
- For model or prompt changes, run the relevant versioned evaluation cases and record the model configuration. Verify database state for any test that exercises a write.
- Check diff scope and ignored files before committing. Explain any skipped or unavailable checks.

- Read and update [CHANGELOG.md](CHANGELOG.md) at milestone boundaries.
