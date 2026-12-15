"use client";

import { useEffect, useState } from "react";
import { Loader2 } from "lucide-react";

import type { RunRecord } from "@cosmos-transfer-synthetic-robot-data/shared";
import { runProgressText } from "@/lib/run-status";

/**
 * Live progress for an active run: stage, clip i of N and elapsed times.
 * The run itself is re-read by `useRun` polling; this only ticks the clock.
 * `role="status"` announces stage and clip changes to screen readers.
 */
export function RunProgress({ run }: { run: RunRecord }) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, []);
  const total = run.clips_total ?? 0;
  const done = Math.min(run.clips_started, total);
  return (
    <div className="space-y-2 rounded-md border border-border p-4 text-sm">
      <p role="status" aria-live="polite" className="flex items-center gap-2">
        <Loader2 aria-hidden className="h-3.5 w-3.5 animate-spin" />
        {runProgressText(run, now)}
      </p>
      {run.status === "generating" && total > 0 && (
        <progress className="h-1.5 w-full accent-primary" max={total} value={done} aria-label="Clips started" />
      )}
    </div>
  );
}
