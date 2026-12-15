import { afterEach, describe, expect, it } from "vitest";

import {
  DATASET_PREFERENCES_STORAGE_KEY,
  loadDatasetPreferences,
  saveDatasetPreferences,
} from "@/lib/dataset-preferences";

function stubStorage() {
  const data = new Map<string, string>();
  (globalThis as { window?: unknown }).window = {
    localStorage: {
      getItem: (k: string) => data.get(k) ?? null,
      setItem: (k: string, v: string) => void data.set(k, v),
    },
  };
  return data;
}

afterEach(() => {
  delete (globalThis as { window?: unknown }).window;
});

describe("dataset preferences", () => {
  it("round-trips a valid default dataset", () => {
    stubStorage();
    expect(saveDatasetPreferences({ defaultDataset: "robot-fabric-synthetic" })).toBe(true);
    expect(loadDatasetPreferences()).toEqual({ defaultDataset: "robot-fabric-synthetic" });
  });

  it("falls back to empty on corrupt or invalid values", () => {
    const data = stubStorage();
    data.set(DATASET_PREFERENCES_STORAGE_KEY, "{not json");
    expect(loadDatasetPreferences()).toEqual({ defaultDataset: "" });
    data.set(DATASET_PREFERENCES_STORAGE_KEY, JSON.stringify({ defaultDataset: "Bad Name" }));
    expect(loadDatasetPreferences()).toEqual({ defaultDataset: "" });
  });

  it("is SSR-safe", () => {
    expect(loadDatasetPreferences()).toEqual({ defaultDataset: "" });
    expect(saveDatasetPreferences({ defaultDataset: "x" })).toBe(false);
  });
});
