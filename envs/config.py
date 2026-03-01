"""EnvArgs: validated TOML arg model for env/train knobs (C4.W1.T3, C4.K3).

Single source: env_args.toml [env.args] block.
Precedence: file < env_overrides < cli_overrides (all explicit; no os.environ sniffing here).
"""

from __future__ import annotations

from pydantic import Field, field_validator

from contracts.base import Model


class EnvArgs(Model):
    """Validated env/train knob set.  All fields have explicit defaults + bounds."""

    seed: int = Field(default=0, ge=0)
    max_turns: int = Field(default=10, ge=1, le=1024)
    timeout_s: int = Field(default=120, ge=1, le=86400)
    tool_budget: int = Field(default=64, ge=1, le=65536)

    @field_validator("seed", mode="before")
    @classmethod
    def _coerce_seed(cls, v: object) -> object:
        return int(v) if isinstance(v, float) else v
