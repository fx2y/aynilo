import { describe, it, expect } from "vitest";
import { parseEnv } from "@/lib/config";

describe("parseEnv", () => {
  const valid = {
    RUNS_API: "http://localhost:8000",
    RUNS_API_TOKEN: "secret",
  };

  it("parses valid env", () => {
    const cfg = parseEnv(valid);
    expect(cfg.RUNS_API).toBe("http://localhost:8000");
    expect(cfg.RUNS_API_TOKEN).toBe("secret");
  });

  it("applies OTLP defaults", () => {
    const cfg = parseEnv(valid);
    expect(cfg.OTEL_EXPORTER_OTLP_ENDPOINT).toBe("http://localhost:4318");
  });

  it("throws on missing RUNS_API", () => {
    expect(() => parseEnv({ ...valid, RUNS_API: undefined })).toThrow(/RUNS_API/);
  });

  it("throws on invalid RUNS_API URL", () => {
    expect(() => parseEnv({ ...valid, RUNS_API: "not-a-url" })).toThrow(/RUNS_API/);
  });

  it("throws on empty RUNS_API_TOKEN", () => {
    expect(() => parseEnv({ ...valid, RUNS_API_TOKEN: "" })).toThrow(/RUNS_API_TOKEN/);
  });

  it("throws on missing RUNS_API_TOKEN", () => {
    expect(() => parseEnv({ ...valid, RUNS_API_TOKEN: undefined })).toThrow(/RUNS_API_TOKEN/);
  });
});
