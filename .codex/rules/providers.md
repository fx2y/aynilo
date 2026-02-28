# Providers & Infrastructure

- **Optional Deps**: `modal` is optional. Lazy import in `ModalProvider.create()` with `type:ignore[import-not-found]` ONLY if missing from `dev` lock.
- **Local PID1**: Local containers use `sleep infinity` as PID1. Exec commands via `engine exec`.
- **Shared Workdir**: `/work` is the shared default workdir across all providers.
- **Env Contravariance**: `exec()` environment parameters must be `Mapping[str, str]` (not `dict`) for Protocol contravariance.
- **Strict Policies**: Fail fast on unsupported mount/resource policies. Never silently ignore contract fields.
- **Modal Specifics**: Use ephemeral App lookup (`App.lookup.aio`). No tags support. Uses native `env=` and `workdir=`.
