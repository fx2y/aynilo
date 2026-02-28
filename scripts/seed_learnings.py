"""Populate learnings DB."""

import sqlite3

db = sqlite3.connect("spec-0/00-learnings.sqlite")
db.execute("""CREATE TABLE IF NOT EXISTS learning (
  id TEXT PRIMARY KEY, kind TEXT, summary TEXT, detail TEXT, implications TEXT, cycle TEXT
)""")
rows = [
    (
        "L01",
        "decision",
        "CID via mode=after + object.__setattr__ bypass frozen",
        "Pydantic frozen models: CID computed in model_validator(mode='after') via model_dump(mode='json') then object.__setattr__(self,field,value). Avoids coercion mismatch from mode=before (int vs float in dict[str,float]).",
        "model_copy() in mode=after ignored by __init__; object.__setattr__ works cleanly. Hash stable from post-coercion dump.",
        "C0",
    ),
    (
        "L02",
        "decision",
        "_Encoder for canonical_json handles Pydantic models+enums",
        "canonical_json() uses _Encoder (json.JSONEncoder subclass) calling model_dump(mode='json') for models, .value for Enum. Required because mode=before validators receive raw dicts with model instances.",
        "Without _Encoder, canonical_json fails on nested model instances.",
        "C0",
    ),
    (
        "L03",
        "decision",
        "pytest-anyio + anyio.create_task_group for concurrent drain",
        "Async tests use @pytest.mark.anyio. Orchestrator drains stdout+stderr concurrently via anyio.create_task_group to prevent pipe-fill deadlock.",
        "pytest-anyio in dev deps. anyio[trio] for backend compat. Drain pattern required for all process stream reads.",
        "C1",
    ),
    (
        "L04",
        "constraint",
        "Modal is optional dep; lazy import inside ModalProvider.create()",
        "modal not in pyproject deps. Import inside method body with type:ignore[import-not-found]. All Modal type annotations use Any.",
        "mypy passes without modal. Users install modal separately. ModalProvider tests skip if no creds.",
        "C1",
    ),
    (
        "L05",
        "decision",
        "PID1=sleep infinity; real cmds via engine exec",
        "Local containers: sleep infinity as PID1 avoids signal quirks. Task cmds run via engine exec. Matches Modal sandbox/exec separation.",
        "Container name = task_id[:16]+uuid. terminate()=engine kill+rm -f; non-fatal on dead containers.",
        "C1",
    ),
    (
        "L06",
        "constraint",
        "schemas/ + examples/ are committed goldens; drift gates CI",
        "schema goldens from gen_schema.py; example goldens from gen_examples.py. test_schema_snapshot + test_backcompat_v0_1 gate drift. Model changes require regen+commit.",
        "pre-commit gen-schema hook auto-regenerates. Breaking changes need schema version bump.",
        "C0",
    ),
    (
        "L07",
        "decision",
        "SandboxProvider as Protocol; factory via get_provider(name)",
        "runtime/abi.py: Protocol (not ABC) for ProcessHandle/SandboxHandle/SandboxProvider. get_provider(name) lazy-imports providers. No provider-specific imports in orchestrator.",
        "runtime_checkable=True for isinstance checks. Future adapters match Protocol shape.",
        "C1",
    ),
    (
        "L08",
        "constraint",
        "contracts/ must not import modal/docker (purity gate)",
        "test_purity.py blocks modal/docker in contracts import chain. subprocess is stdlib+allowed (pydantic pulls it).",
        "Pure contracts enable portable use without container infra.",
        "C0",
    ),
]
db.executemany("INSERT OR REPLACE INTO learning VALUES (?,?,?,?,?,?)", rows)
db.commit()
db.close()
print(f"Learnings DB updated: {len(rows)} entries")
