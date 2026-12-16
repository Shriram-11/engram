# Changelog

## Phase 1 · typed expense aggregation

- Moved expense calculation helpers into the service as private methods and replaced fixed-field aggregation dictionaries with Pydantic statistics and monthly-total models. Currency, category and month totals retain keyed mappings for their dynamic values; API response shapes remain unchanged.
- The locked backend suite passed 7 tests, including checks for aggregation response fields, extrema and empty monthly groups.

## Phase 1 · layer boundaries

- Repositories return ORM models; services map them to Pydantic DTOs. Standardized imports into standard-library, third-party and project groups at the start of each file.
- The locked backend test suite passed 7 tests, including direct checks of repository and service return types.

## Phase 1 · expense architecture refactor

- Replaced expense SQL queries with an async SQLAlchemy ORM repository, added class-based async controllers and typed Pydantic responses, and kept service-owned transactions and existing SQLite migrations. The API and database format remain compatible.
- The locked backend test suite passed 6 tests, including version 1 migration and rollback after a flushed write. Starlette emitted the existing TestClient deprecation warning.

## Phase 1 Â· expense refinement

- Added fixed categories and currencies, names, UTC timestamps, inclusive filters and currency-separated monthly insights. Version 1 data migrates with original categories retained. Locked tests, independent synthetic migration and boundary checks, and Chrome CRUD, filters and insights verification passed.

## Phase 0 baseline

Established repository guidance, the layer-first architecture, and the milestone roadmap.

## Phase 1 Â· complete

- Milestones 1.1â€“1.4: local API, SQLite expense persistence, correction/deletion, filtered history and totals. Pytest passed, including reopening and failed-write checks. Milestone 1.5 adds the browser UI; Chrome verified invalid input, create, reload, edit, filter, and delete. Phase 1 complete.
