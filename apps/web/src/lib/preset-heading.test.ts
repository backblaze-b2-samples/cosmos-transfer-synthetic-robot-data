import { describe, expect, it } from "vitest";

import { presetHeading } from "@/lib/run-status";

describe("presetHeading", () => {
  it("keeps the guardrail statement for the Cosmos generator", () => {
    expect(presetHeading("cosmos")).toBe("Fixed preset, guardrails always on");
  });

  it("does not claim guardrails for the stub, which runs no model", () => {
    const heading = presetHeading("stub");
    expect(heading).not.toMatch(/guardrails always on/);
    expect(heading).toMatch(/guardrails do not apply/);
  });
});
