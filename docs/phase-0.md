# Phase 0 · Repository and module boundaries

Phase 0 defines where code will live, how layers will communicate, and how you will work with coding assistants. The files shown below are sufficient to review the structure and make the first commit.

## 0.1 · Establish the repository root

Use a new standalone repository for the Local Personal Intelligence Engine. Its first tracked files are:

```text
engram/
├── .gitignore
├── AGENTS.md
├── README.md
└── docs/
    ├── phase-0.md
    └── roadmap.md
```

**Done when** the root README links to the architecture, current roadmap, and agent instructions, and the scaffold has a first local Git commit.

## 0.2 · Define the module layout

Use one repository with a standalone web frontend and a modular Python backend. The frontend talks to the backend through the HTTP API. Introduce files as the milestones require them.

```text
engram/
|-- frontend/                       # Browser application and HTTP API client
|-- backend/
|   |-- pyproject.toml
|   |-- src/engram/
|   |   |-- domain_model/
|   |   |   |-- models/             # Database models
|   |   |   |-- dtos/               # Typed service inputs and outputs
|   |   |   `-- repositories/       # Queries and mapping
|   |   |-- services/               # Business rules and transactions
|   |   |-- clients/                # Outbound integrations, such as Ollama
|   |   |-- module/                 # Feature assembly and registration
|   |   |-- controllers/            # HTTP endpoints
|   |   |-- storage/                # SQLite connections, sessions, migrations
|   |   |-- config.py
|   |   `-- main.py                 # Application startup
|   `-- tests/
|-- docs/
|-- evals/                          # Later: synthetic evaluation cases
`-- data/                           # Ignored local runtime data
```

### Dependency rules

- Repositories return database models; services map them to DTOs before returning them to callers. Keep imports at the top of each file, grouped as standard library, third-party dependencies, then project imports.
- Controllers handle HTTP and call services. Services enforce business rules and own transaction boundaries. DTOs define typed service inputs and outputs; repositories own queries and mapping, and models hold database models. Avoid generic `models.py` and `domain_model.py` files.
- The singular `module/` assembles and registers features. `main.py` starts the application; `storage/` manages SQLite connections, sessions, and migrations. Configure the database path so tests can use a temporary database.
- `clients/` handles outbound integrations such as Ollama. The standalone browser frontend calls the backend through its HTTP client.
- AI tools later invoke the same services through an in-process registry. MCP is an optional adapter for serving selected tools to an external host; Engram itself does not require MCP.
- All records use one local SQLite database. Phase 5 uses FTS5 for keyword search. Add semantic search only when needed through a SQLite vector extension, evaluating Vec1 at that time; embeddings and indexes remain in the same database, without a separate vector service.

For example, a browser expense submission enters the expense controller, which calls the service. The service applies the rules and coordinates the repository write. AI-assisted expense capture enters that same use case through a tool handler. Test the domain rules directly and verify HTTP and persistence behavior with a temporary database.

Keep primary records local and treat search indexes as rebuildable. Define the first supported currency and timezone behavior in the expense milestone.

**Done when** you can trace a web expense submission through the controller, service, domain validation, and SQLite, and show where the same operation will be called by an AI tool.

## 0.3 · Agree on the development workflow

Review `AGENTS.md` before starting application code. Decide which part of each milestone you want to implement yourself and where you want review or debugging help. Keep a short milestone record with the goal, dependency or design decisions, acceptance checks, and results. Record model settings and resource usage once model work begins.

**Done when** the first milestone can be picked up from the repo alone, with a defined behavior, a check for it, and clear ownership of the code involved.
