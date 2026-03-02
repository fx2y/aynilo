"""Env id policy validator for C5 RL config and C7.W7 export config (C5.W1.T3, C7.W7.T4).

Valid env id: hub-style (contains '.') OR primeintellect/ prefix.
Raw path imports in prod mode are rejected with actionable error text.
Fails before launching any RL job or export; call from config load path.
"""

from __future__ import annotations

_HUB_PREFIX = "primeintellect/"
_ERR_MSG = (
    "Invalid env id {id!r}: must be a hub-style id (e.g. 'primeintellect/aynilo-bridge') "
    "or contain '.' (e.g. 'org/name'). Raw path imports are not allowed in prod mode."
)


def validate_env_id(env_id: str, *, prod: bool = True) -> str:
    """Validate env_id resolves to hub/installed module; reject raw path imports in prod.

    Args:
        env_id: The environment identifier string.
        prod: If True (default), raw path imports raise ValueError.

    Returns env_id unchanged if valid.
    Raises ValueError with actionable message if invalid.
    """
    if not env_id or not env_id.strip():
        raise ValueError(f"env id must be non-empty; got {env_id!r}")

    if not prod:
        return env_id

    # Hub-style: contains '.' OR starts with known prefix
    is_hub = env_id.startswith(_HUB_PREFIX) or "." in env_id
    # Path-like: starts with / or ./ or ../
    is_path = env_id.startswith("/") or env_id.startswith("./") or env_id.startswith("../")

    if is_path:
        raise ValueError(_ERR_MSG.format(id=env_id))
    if not is_hub:
        raise ValueError(_ERR_MSG.format(id=env_id))

    return env_id


def validate_rl_config(cfg: dict, *, prod: bool = True) -> None:
    """Validate top-level RL config dict; raise ValueError on policy violations.

    Checks orchestrator.env.id against env id policy.
    """
    try:
        env_id: str = cfg["orchestrator"]["env"]["id"]
    except (KeyError, TypeError) as exc:
        raise ValueError(f"orchestrator.env.id missing from config: {exc}") from exc
    validate_env_id(env_id, prod=prod)


def validate_export_config(cfg: dict, *, prod: bool = True) -> None:
    """Validate export/adapter config dict for env id policy (C7.W7.T4).

    Checks export.env_id and adapter.env_id if present.
    Reuses validate_env_id path; fail closed in prod mode.
    """
    checked: list[str] = []

    # Check export.env_id
    export_cfg = cfg.get("export") or {}
    if isinstance(export_cfg, dict):
        env_id = export_cfg.get("env_id")
        if env_id is not None:
            validate_env_id(str(env_id), prod=prod)
            checked.append(f"export.env_id={env_id!r}")

    # Check adapter.env_id
    adapter_cfg = cfg.get("adapter") or {}
    if isinstance(adapter_cfg, dict):
        env_id = adapter_cfg.get("env_id")
        if env_id is not None:
            validate_env_id(str(env_id), prod=prod)
            checked.append(f"adapter.env_id={env_id!r}")

    # If neither present in prod mode, reject (require explicit env id)
    if prod and not checked:
        raise ValueError(
            "export config missing env_id in both export.env_id and adapter.env_id; "
            "set at least one hub-style env id for prod export."
        )
