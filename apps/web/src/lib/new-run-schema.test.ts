import { describe, expect, it } from "vitest";

import type { CaptureClip, RunRecord } from "@cosmos-transfer-synthetic-robot-data/shared";
import {
  fromRun,
  newRunDefaults,
  newRunSchema,
  newVariation,
  PROMPT_PLACEHOLDER,
  seedPlaceholder,
  selectionChange,
  toCreateRunRequest,
  type NewRunValues,
} from "@/lib/new-run-schema";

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

describe("new run defaults", () => {
  const chosen = { robot: "arm-1", session: "s1", sourceKeys: ["robot-data/capture/arm-1/s1/a.mp4"] };

  it("starts with an empty prompt and seed, so nothing is submitted the user did not type", () => {
    const values = { ...newRunDefaults(), ...chosen };
    expect(values.variations).toEqual([{ prompt: "", negativePrompt: "", seed: "" }]);
    expect(newVariation()).toEqual({ prompt: "", negativePrompt: "", seed: "" });
    const result = newRunSchema.safeParse(values);
    expect(result.success).toBe(false);
    const messages = result.error?.issues.map((i) => i.message);
    expect(messages).toContain("Describe the variation");
    expect(messages).toContain("Seed must be a whole number from 0 to 2147483647");
  });

  it("guides with placeholders: an example prompt and the preset seed", () => {
    expect(PROMPT_PLACEHOLDER).toBe("The same two robot arms folding blue fabric, under warm evening light");
    expect(seedPlaceholder(2025)).toBe("2025");
    expect(seedPlaceholder(7)).toBe("7");
    expect(seedPlaceholder()).toBe("2025");
  });

  it("accepts the run once the user types a prompt and seed", () => {
    const variations = [{ prompt: PROMPT_PLACEHOLDER, negativePrompt: "", seed: seedPlaceholder(2025) }];
    expect(newRunSchema.safeParse({ ...newRunDefaults(), ...chosen, variations }).success).toBe(true);
  });

  it("states the seed rule, not just its type", () => {
    const variations = [{ ...valid.variations[0], seed: "-5" }];
    const result = newRunSchema.safeParse({ ...valid, variations });
    expect(result.success).toBe(false);
    expect(result.error?.issues[0].message).toBe("Seed must be a whole number from 0 to 2147483647");
  });
});

describe("Use these settings", () => {
  const run = {
    robot: "arm-1",
    session: "s1",
    sources: [{ key: "robot-data/capture/arm-1/s1/a.mp4" }],
    variations: [{ prompt: "p", negative_prompt: null, seed: 7 }],
  } as unknown as RunRecord;

  it("restores robot, session, sources and variations", () => {
    expect(fromRun(run)).toEqual({
      name: "",
      robot: "arm-1",
      session: "s1",
      sourceKeys: ["robot-data/capture/arm-1/s1/a.mp4"],
      variations: [{ prompt: "p", negativePrompt: "", seed: "7" }],
    });
  });

  it("ignores the empty value Radix Select emits before its options load", () => {
    // The hidden native <select> has no matching <option> yet, so it reports "".
    // Treating that as a pick wiped the restored robot, session and sources.
    expect(selectionChange("robot", "")).toBeNull();
    expect(selectionChange("session", "")).toBeNull();
  });

  it("a real robot pick resets session and sources; a session pick resets sources", () => {
    expect(selectionChange("robot", "arm-2")).toEqual({ robot: "arm-2", session: "", sourceKeys: [] });
    expect(selectionChange("session", "s2")).toEqual({ session: "s2", sourceKeys: [] });
  });
});

describe("source clip preselection", () => {
  const cap = (robot: string, session: string, name: string, sha: string | null = "a".repeat(64)) =>
    ({ key: `robot-data/capture/${robot}/${session}/${name}`, robot, session, name, sha256: sha }) as CaptureClip;
  const captures = [
    cap("fixture-arms", "fabric-01", "clip.mp4"),
    cap("arm-2", "s1", "a.mp4"),
    cap("arm-2", "s1", "b.mp4"),
    cap("arm-2", "s2", "c.mp4"),
  ];

  it("ticks the only clip of a session when the session is picked", () => {
    expect(selectionChange("session", "fabric-01", captures, "fixture-arms")).toEqual({
      session: "fabric-01",
      sourceKeys: ["robot-data/capture/fixture-arms/fabric-01/clip.mp4"],
    });
  });

  it("picks a robot's only session and its only clip when the robot is picked", () => {
    expect(selectionChange("robot", "fixture-arms", captures)).toEqual({
      robot: "fixture-arms",
      session: "fabric-01",
      sourceKeys: ["robot-data/capture/fixture-arms/fabric-01/clip.mp4"],
    });
  });

  it("leaves the choice to the user when there are several clips or sessions", () => {
    expect(selectionChange("session", "s1", captures, "arm-2")).toEqual({ session: "s1", sourceKeys: [] });
    expect(selectionChange("robot", "arm-2", captures)).toEqual({ robot: "arm-2", session: "", sourceKeys: [] });
  });

  it("never preselects a clip without a recorded checksum (staging would refuse it)", () => {
    const unsigned = [cap("r", "s", "x.mp4", null)];
    expect(selectionChange("session", "s", unsigned, "r")).toEqual({ session: "s", sourceKeys: [] });
  });
});
