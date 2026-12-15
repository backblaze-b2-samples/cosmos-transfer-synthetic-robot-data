import { describe, expect, it } from "vitest";

import { datasetNameError, defaultDatasetName } from "@/lib/dataset-name";

describe("publish dataset name", () => {
  it("uses the Settings default when one is saved", () => {
    expect(defaultDatasetName("robot-fabric-synthetic", { robot: "fixture-arms", session: "fabric-01" })).toBe(
      "robot-fabric-synthetic",
    );
  });

  it("otherwise derives a valid name from the run's robot and session", () => {
    const name = defaultDatasetName("", { robot: "fixture-arms", session: "fabric-01" });
    expect(name).toBe("fixture-arms-fabric-01-synthetic");
    expect(datasetNameError(name)).toBeNull();
  });

  it("keeps a derived name within the 63-character slug limit", () => {
    const long = "a".repeat(40);
    const name = defaultDatasetName("", { robot: long, session: long });
    expect(name.length).toBeLessThanOrEqual(63);
    expect(datasetNameError(name)).toBeNull();
  });

  it("explains why a name is refused", () => {
    expect(datasetNameError("")).toBe("Enter a dataset name.");
    expect(datasetNameError("Robot Fabric!")).toBe(
      "Use lowercase letters, digits and hyphens, starting with a letter or digit (at most 63 characters).",
    );
    expect(datasetNameError("robot-fabric")).toBeNull();
  });
});
