# Docs Index

Read **only** the doc needed for the current task (progressive disclosure — do not load every doc into context upfront).

| Need | Read | Contents |
|---|---|---|
| Locate files, routes, UI components, or gotchas | [codebase-map.md](codebase-map.md) | What lives where, request flow, feature map, learned invariants |
| Write or review code | [coding-standards.md](coding-standards.md) | Layer boundaries, FastAPI/SQLAlchemy/SQLite/JS standards, verification gates |
| Check active milestone & acceptance criteria | [roadmap.md](roadmap.md) | Phase-by-phase outcomes and completion checks |
| Plan the expense dashboard overhaul | [dashboard-overhaul.md](dashboard-overhaul.md) | Endpoint milestones, UI direction, component structure and implementation phases |
| Check phase architecture / history | [phase-0.md](phase-0.md), [phase-1.md](phase-1.md) | Dependency rules, Phase 1 decisions and evidence |

## Doc Hygiene Rules

1. **Store only two things in agent docs:** *what is where* and *durable facts/gotchas learned about it*.
2. **Keep context lean:** Prefer tables, exact paths, and one-line invariants over prose. Do not create new markdown files unless a genuinely distinct domain outgrows existing docs.
3. **Turn repeated mistakes into checks:** When a bug or review correction repeats, encode it as a test in `backend/tests/` or a Ruff rule in `backend/pyproject.toml` rather than adding prose warnings.
4. **Update on structural changes:** When adding files, modules, endpoints, migrations, or discovering a non-obvious trap, update [codebase-map.md](codebase-map.md) in the same change.
