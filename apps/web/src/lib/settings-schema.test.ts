import { describe, expect, it } from "vitest";

import { settingsSchema } from "@/lib/settings-schema";

describe("settingsSchema", () => {
  it("accepts a theme with or without a default dataset", () => {
    expect(settingsSchema.safeParse({ theme: "dark", defaultDataset: "" }).success).toBe(true);
    expect(
      settingsSchema.safeParse({ theme: "system", defaultDataset: "robot-fabric-synthetic" }).success,
    ).toBe(true);
  });

  it("rejects a dataset name the API would refuse", () => {
    for (const name of ["Robot", "-x", "has space", "a".repeat(64)]) {
      const result = settingsSchema.safeParse({ theme: "light", defaultDataset: name });
      expect(result.success).toBe(false);
    }
  });

  it("rejects an unknown theme", () => {
    expect(settingsSchema.safeParse({ theme: "sepia", defaultDataset: "" }).success).toBe(false);
  });
});
