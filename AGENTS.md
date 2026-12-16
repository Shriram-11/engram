# Repository instructions

## Working on a milestone

- Read the README, the active milestone in `docs/roadmap.md`, and the dependency rules in `docs/phase-0.md` before changing code.
- Keep changes within the milestone being worked on. If a new dependency or shared abstraction is needed, describe the concrete use case and how to verify it.
- By default, support the maintainer by explaining tradeoffs, reviewing designs and code, suggesting test cases, and debugging. Let the maintainer lead the first implementation of business rules, validation, and unfamiliar AI mechanisms unless they ask you to implement them.
- When finishing a milestone, report the observed verification results and any open items.

## Architecture

- Keep feature-specific schemas, business rules, storage queries, and tool handlers with their owning feature. The application entry point wires together HTTP routes, storage, and tool registration.
- Share infrastructure and contracts only where their consumers need the same behavior. Keep service APIs independent of HTTP and model providers.
- Run model-supplied suggestions through named, validated application operations. Tool handlers call feature services. Services enforce invariants, control writes, and compute financial results deterministically.
- Keep the default runtime local. Use synthetic fixtures for tests and evaluation, and keep personal records and generated data out of version control.

## Verification

- Use the existing test command once it is documented in the README. Add targeted tests for new business rules, data migrations, and user-visible failure cases.
- For model or prompt changes, run the relevant versioned evaluation cases and record the model configuration. Verify database state for any test that exercises a write.
- Check diff scope and ignored files before committing. Explain any skipped or unavailable checks.
