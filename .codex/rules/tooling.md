# Tooling & Conventions

- **Imports**: Type-annotation imports MUST be top-of-file. No `noqa: E402` workarounds.
- **Goldens**: `schemas/` and `examples/` are committed. Drift breaks CI. `make gen` to regenerate.
- **Lockfile**: `uv.lock` is absolute. `make ci` assumes one-command sync.
- **Demo Safety**: Never run `examples/task.json` directly (placeholder digest). Use real busybox digest for live tests.
