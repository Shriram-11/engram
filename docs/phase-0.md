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

Use a single Python application with feature packages. Add the directories and files as their milestones call for them.

```text
src/local_intelligence/
├── main.py                    # 1.1 · FastAPI entry point and dependency wiring
├── storage/                   # 1.2 · SQLite connections and migration runner
├── modules/
│   ├── expenses/              # 1.2 onward · First feature
│   │   ├── schemas.py         # Inputs and outputs
│   │   ├── service.py         # Business rules and operation boundaries
│   │   ├── repository.py      # Expense SQL and mapping
│   │   ├── migrations/        # Expense schema changes
│   │   ├── routes.py          # HTTP adapter
│   │   └── tools.py           # 3.1 · Natural-language tool adapters
│   ├── ideas/                 # 4.1
│   ├── notes/                 # 4.2
│   └── memory/                # 7.1
├── web/                       # 1.5 · Thin manual interface
├── intelligence/              # 2.1 onward · Model adapter and interpretation
└── retrieval/                 # 5.1 onward · Cross-module search
tests/                         # 1.1 onward · Automated tests by feature
evals/                         # 2.1 onward · Synthetic, versioned AI cases
data/                          # 1.2 onward · Ignored runtime data
```

`pyproject.toml` arrives in 1.1 alongside the first installable package. The future layout is a guide for ownership. Each feature can add or omit files according to its actual operations.

- **One feature owns each rule.** Expense services own amount, date, and category validation, alongside filters and totals. A feature's repository owns its SQL. Shared storage manages SQLite connections and migration execution.
- **HTTP and AI share the same operations.** A manual expense request flows from the HTTP adapter to the expense service. In Phase 3, a model-selected expense tool enters that same service through a tool handler.
- **The app wires the dependencies.** The entry point assembles routes, storage, and later the tool registry. The interpreter receives tool definitions and calls a dispatcher. It has no direct database path. Feature services stay independent of HTTP and model providers.
- **Keep records authoritative.** Store primary records locally and treat search indexes as rebuildable. Store money in integer minor units with an explicit currency, and keep date and amount parsing at the appropriate input boundary. Define the first supported currency and timezone behavior in the expense milestone.

**Done when** you can trace manual expense creation through HTTP, service validation, and SQLite, and describe how an ideas feature and its tools would be registered without a change to the interpreter.

## 0.3 · Agree on the development workflow

Review `AGENTS.md` before starting application code. Decide which part of each milestone you want to implement yourself and where you want review or debugging help. Keep a short milestone record with the goal, dependency or design decisions, acceptance checks, and results. Record model settings and resource usage once model work begins.

**Done when** the first milestone can be picked up from the repo alone, with a defined behavior, a check for it, and clear ownership of the code involved.
