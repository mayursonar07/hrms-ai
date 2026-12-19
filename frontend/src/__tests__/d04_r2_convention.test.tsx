import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";

const { decisions } = JSON.parse(
  readFileSync(join(__dirname, "../../../specs/INDEX.json"), "utf8"),
) as { decisions: { module: string; decision: string; rev: string }[] };
const active = decisions
  .filter((d) => d.module === "frontend-foundation")
  .map((d) => `d${d.decision.slice(2)}_${d.rev}`);

const names = (dir: string, ext: string) =>
  readdirSync(join(__dirname, "../..", dir)).filter((f) => /^d\d\d_r\d+/.test(f) && f.endsWith(ext));

it("test filenames map to active frontend-foundation revisions", () => {
  const files = [...names("src/__tests__", ".test.tsx"), ...names("e2e", ".spec.ts")];
  expect(files.length).toBeGreaterThan(0);
  for (const f of files) {
    expect(active).toContain(f.match(/^d\d\d_r\d+/)![0]);
  }
});

it.todo("TODO(post-dev): unmocked network calls are blocked in tests");
