"""Config loader: file < env_overrides < cli_overrides precedence (C4.W1.T3, C4.K3).

load_env_args(path, env_overrides, cli_overrides) -> (EnvArgs, digest)
digest = sha256[:16] of resolved canonical JSON — provenance proof.
Same inputs → byte-identical digest.
"""

from __future__ import annotations

import hashlib
import json
import tomllib
from pathlib import Path
from typing import Any

from envs.config import EnvArgs

_DEFAULT_PATH = Path(__file__).parent.parent / "env_args.toml"


def _load_toml_args(path: Path) -> dict[str, Any]:
    """Read [env.args] block from TOML file."""
    raw = tomllib.loads(path.read_text())
    return dict(raw.get("env", {}).get("args", {}))


def _args_digest(resolved: dict[str, Any]) -> str:
    """sha256[:16] of canonical JSON — deterministic across restarts."""
    canon = json.dumps(resolved, sort_keys=True, default=str)
    return hashlib.sha256(canon.encode()).hexdigest()[:16]


def load_env_args(
    path: Path | str | None = None,
    *,
    env_overrides: dict[str, Any] | None = None,
    cli_overrides: dict[str, Any] | None = None,
) -> tuple[EnvArgs, str]:
    """Resolve env args with explicit precedence: file < env_overrides < cli_overrides.

    Returns (EnvArgs, digest) where digest = sha256[:16] of resolved canonical JSON.
    """
    resolved: dict[str, Any] = _load_toml_args(Path(path) if path else _DEFAULT_PATH)
    if env_overrides:
        resolved.update({k: v for k, v in env_overrides.items() if v is not None})
    if cli_overrides:
        resolved.update({k: v for k, v in cli_overrides.items() if v is not None})
    args = EnvArgs.model_validate(resolved)
    digest = _args_digest(args.model_dump(mode="json"))
    return args, digest
