import { describe, expect, it } from "vitest";

import { newRunSchema, toCreateRunRequest, type NewRunValues } from "@/lib/new-run-schema";

const valid: NewRunValues = {
  name: "",
  robot: "arm-1",
  session: "s1",
  sourceKeys: ["robot-data/capture/arm-1/s1/a.mp4"],
  variations: [{ prompt: " warm light ", negativePrompt: "", seed: "2025" }],
};

describe("newRunSchema", () => {
  it("accepts a first run and maps it to the API request", () => {
    expect(newRunSchema.safeParse(valid).success).toBe(true);
    expect(toCreateRunRequest(valid)).toEqual({
      name: null,
      robot: "arm-1",
      session: "s1",
      source_keys: ["robot-data/capture/arm-1/s1/a.mp4"],
      variations: [{ prompt: "warm light", negative_prompt: null, seed: 2025 }],
    });
  });

  it("rejects missing sources, too many variations and bad seeds", () => {
    expect(newRunSchema.safeParse({ ...valid, sourceKeys: [] }).success).toBe(false);
    expect(
      newRunSchema.safeParse({ ...valid, variations: Array(5).fill(valid.variations[0]) }).success,
    ).toBe(false);
    for (const seed of ["", "-1", "1.5", "4294967296"]) {
      const variations = [{ ...valid.variations[0], seed }];
      expect(newRunSchema.safeParse({ ...valid, variations }).success).toBe(false);
    }
  });
});
