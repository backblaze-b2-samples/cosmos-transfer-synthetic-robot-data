import { describe, expect, it } from "vitest";

import type { RunRecord } from "@cosmos-transfer-synthetic-robot-data/shared";
import { formatElapsed, runProgressText } from "@/lib/run-status";

const base = {
  status: "generating",
  started_at: "2026-12-15T10:00:00Z",
  stage_started_at: "2026-12-15T10:02:00Z",
  clips_total: 4,
  clips_started: 2,
} as unknown as RunRecord;
const now = Date.parse("2026-12-15T10:13:05Z");

describe("run progress", () => {
  it("formats elapsed time", () => {
    expect(formatElapsed(5_000)).toBe("0:05");
    expect(formatElapsed(11 * 60_000 + 5_000)).toBe("11:05");
    expect(formatElapsed(3_725_000)).toBe("1:02:05");
  });

  it("names the stage, the clip being generated, stage and total elapsed time", () => {
    expect(runProgressText(base, now)).toBe(
      "Generating, clip 2 of 4. Stage 11:05, total 13:05.",
    );
  });

  it("advances with the clip counter and before the first clip starts", () => {
    expect(runProgressText({ ...base, clips_started: 3 }, now)).toContain("clip 3 of 4");
    expect(runProgressText({ ...base, clips_started: 0 }, now)).toContain("starting clip 1 of 4");
  });

  it("omits the clip counter outside generation and reports queue wait", () => {
    const staging = { ...base, status: "staging", clips_total: null, clips_started: 0 } as RunRecord;
    expect(runProgressText(staging, now)).toBe("Staging captures. Stage 11:05, total 13:05.");
    const queued = { ...base, status: "queued", started_at: null, stage_started_at: null } as RunRecord;
    expect(runProgressText(queued, now)).toBe("Queued: waiting for the GPU.");
  });
});
