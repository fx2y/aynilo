"""CLI entry point: python -m adapters._template.run_adapter --src <path> --out <path>."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from adapters._template.adapter import TemplateAdapter


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run template adapter: src -> TB task dirs.")
    parser.add_argument("--src", required=True, type=Path, help="Source benchmark root")
    parser.add_argument("--out", required=True, type=Path, help="Output directory for task dirs")
    args = parser.parse_args(argv)

    adapter = TemplateAdapter()
    result = adapter.build(src=args.src, out=args.out)
    print(json.dumps(result.model_dump(mode="json"), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
