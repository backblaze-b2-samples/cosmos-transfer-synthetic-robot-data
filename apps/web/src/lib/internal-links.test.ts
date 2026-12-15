import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

// Every internal link the app renders (nav items, empty-state actions,
// router.push targets) must land on a page under src/app. A link to a route
// that was trimmed from the starter kit 404s, and nothing else catches it.
const SRC = fileURLToPath(new URL("..", import.meta.url));
const APP = join(SRC, "app");
const LINK = /(?:href=|href:\s*|router\.(?:push|replace)\()\s*\{?\s*["'`](\/[^"'`?#$]*)/g;

function sourceFiles(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) return sourceFiles(path);
    return /\.(ts|tsx)$/.test(name) && !/\.test\.tsx?$/.test(name) ? [path] : [];
  });
}

function internalLinks(): { file: string; route: string }[] {
  return sourceFiles(SRC).flatMap((file) =>
    [...readFileSync(file, "utf8").matchAll(LINK)].map((m) => ({
      file: file.slice(SRC.length),
      route: m[1].replace(/\/$/, "") || "/",
    })),
  );
}

const routeExists = (route: string) => existsSync(join(APP, route, "page.tsx"));

describe("internal links", () => {
  const links = internalLinks();

  it("finds the nav and empty-state links it is meant to check", () => {
    const files = new Set(links.map((l) => l.file));
    expect(files).toContain("components/layout/app-sidebar.tsx");
    expect(files).toContain("components/files/file-browser.tsx");
  });

  it("every internal href resolves to a page under src/app", () => {
    const broken = links.filter((l) => !routeExists(l.route)).map((l) => `${l.file} -> ${l.route}`);
    expect(broken).toEqual([]);
  });
});
