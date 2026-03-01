#!/usr/bin/env node
/**
 * gen-schema.mjs — Generate TypeScript types from JSON Schema goldens.
 * Deterministic: same inputs → same outputs. Run via `pnpm gen:schema`.
 * Each schema gets its own namespace to avoid identifier conflicts.
 */
import { compile } from "json-schema-to-typescript";
import { readFileSync, writeFileSync, mkdirSync } from "fs";
import { join, dirname } from "path";
import { fileURLToPath } from "url";

const __dirname = dirname(fileURLToPath(import.meta.url));
const SCHEMAS_DIR = join(__dirname, "../../../schemas");
const OUT_DIR = join(__dirname, "../src/generated");

const SCHEMAS = [
  { file: "EvalReport.json", name: "EvalReport" },
  { file: "RunSpec.json", name: "RunSpec" },
  { file: "TraceSpec.json", name: "TraceSpec" },
  { file: "TaskSetSpec.json", name: "TaskSetSpec" },
  { file: "TaskSpec.json", name: "TaskSpec" },
  { file: "ResultSpec.json", name: "ResultSpec" },
  { file: "JudgeSpec.json", name: "JudgeSpec" },
  { file: "RolloutEpisode.json", name: "RolloutEpisode" },
];

mkdirSync(OUT_DIR, { recursive: true });

const BANNER = `/**
 * AUTO-GENERATED — do not edit. Re-run \`pnpm gen:schema\` to regenerate.
 * Source: schemas/*.json
 */
/* eslint-disable */
`;

const parts = [BANNER];

for (const { file, name } of SCHEMAS) {
  const schemaPath = join(SCHEMAS_DIR, file);
  const schema = JSON.parse(readFileSync(schemaPath, "utf-8"));
  schema.title = name;
  const ts = await compile(schema, name, {
    bannerComment: "",
    additionalProperties: false,
    enableConstEnums: true,
    strictIndexSignatures: false,
    ignoreMinAndMaxItems: true,
    unknownAny: false,
    // Wrap in namespace to avoid cross-schema identifier collisions
    style: { singleQuote: false },
  });
  // Wrap each compiled type in a namespace
  const namespaced = `export namespace ${name}NS {\n${ts.split("\n").map((l) => (l ? "  " + l : l)).join("\n")}\n}\n`;
  parts.push(namespaced);
}

// Re-export top-level interfaces for convenience
const reexports = SCHEMAS.map(({ name }) =>
  `export type { ${name} } from "./${name}";`
);

const outPath = join(OUT_DIR, "schemas.ts");
writeFileSync(outPath, parts.join("\n"));
console.log(`Generated ${outPath} (${SCHEMAS.length} schemas)`);
