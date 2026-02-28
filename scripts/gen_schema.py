"""Generate JSON Schema files from registered top-level specs."""

from __future__ import annotations

import json
from pathlib import Path

from contracts.registry import TOP_LEVEL_SCHEMAS

OUT = Path("schemas")


def main() -> None:
    OUT.mkdir(exist_ok=True)
    for cls in TOP_LEVEL_SCHEMAS:
        schema = cls.model_json_schema()  # type: ignore[attr-defined]
        out_path = OUT / f"{cls.__name__}.json"
        out_path.write_text(json.dumps(schema, indent=2, sort_keys=True) + "\n")
        print(f"  wrote {out_path}")


if __name__ == "__main__":
    main()
