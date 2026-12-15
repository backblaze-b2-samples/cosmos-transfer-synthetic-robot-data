import { describe, expect, it } from "vitest";

import { SLUG_RE, isActiveStatus, statusLabel, statusVariant } from "@/lib/run-status";

describe("run status helpers", () => {
  it("treats only complete and failed as terminal", () => {
    expect(isActiveStatus("queued")).toBe(true);
    expect(isActiveStatus("generating")).toBe(true);
    expect(isActiveStatus("complete")).toBe(false);
    expect(isActiveStatus("failed")).toBe(false);
  });

  it("labels and colors statuses", () => {
    expect(statusLabel("controls")).toBe("Extracting edge controls");
    expect(statusVariant("failed")).toBe("destructive");
    expect(statusVariant("complete")).toBe("default");
  });

  it("matches the API slug rule", () => {
    expect(SLUG_RE.test("robot-fabric-synthetic")).toBe(true);
    expect(SLUG_RE.test("-bad")).toBe(false);
    expect(SLUG_RE.test("Bad")).toBe(false);
  });
});
