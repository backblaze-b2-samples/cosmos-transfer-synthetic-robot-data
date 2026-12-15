import type { RunRecord } from "@cosmos-transfer-synthetic-robot-data/shared";

export type RunStatus = RunRecord["status"];

/** Statuses that will still change: the UI keeps polling while a run is in one. */
export const ACTIVE_STATUSES: readonly RunStatus[] = [
  "queued",
  "staging",
  "controls",
  "generating",
  "labeling",
];

export function isActiveStatus(status: RunStatus): boolean {
  return ACTIVE_STATUSES.includes(status);
}

const LABELS: Record<RunStatus, string> = {
  queued: "Queued",
  staging: "Staging captures",
  controls: "Extracting edge controls",
  generating: "Generating",
  labeling: "Labeling clips",
  complete: "Complete",
  failed: "Failed",
};

/** Human label for a status, as the run page and tables show it. */
export function statusLabel(status: RunStatus): string {
  return LABELS[status] ?? status;
}

/** Badge variant: complete is the only "good" terminal state. */
export function statusVariant(status: RunStatus): "default" | "secondary" | "destructive" | "outline" {
  if (status === "complete") return "default";
  if (status === "failed") return "destructive";
  return "secondary";
}

/** Slug rule shared with the API (`^[a-z0-9][a-z0-9-]{0,62}$`). */
export const SLUG_RE = /^[a-z0-9][a-z0-9-]{0,62}$/;

/** Heading of the preset card: guardrails apply only to the Cosmos generator. */
export function presetHeading(generator: string): string {
  return generator === "stub"
    ? "Fixed preset, stub generator: no model runs, guardrails do not apply"
    : "Fixed preset, guardrails always on";
}

/** "m:ss" or "h:mm:ss" for an elapsed duration in milliseconds. */
export function formatElapsed(ms: number): string {
  const total = Math.max(0, Math.floor(ms / 1000));
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  const s = String(total % 60).padStart(2, "0");
  return h > 0 ? `${h}:${String(m).padStart(2, "0")}:${s}` : `${m}:${s}`;
}

type ProgressFields = Pick<
  RunRecord,
  "status" | "started_at" | "stage_started_at" | "clips_total" | "clips_started"
>;

/** One-line live progress for an active run: stage, clip i of N, elapsed times. */
export function runProgressText(run: ProgressFields, now: number): string {
  if (run.status === "queued" || !run.started_at) return "Queued: waiting for the GPU.";
  let stage = statusLabel(run.status);
  if (run.status === "generating" && run.clips_total) {
    stage +=
      run.clips_started > 0
        ? `, clip ${Math.min(run.clips_started, run.clips_total)} of ${run.clips_total}`
        : `, starting clip 1 of ${run.clips_total}`;
  }
  const since = (iso: string) => formatElapsed(now - Date.parse(iso));
  const stageElapsed = run.stage_started_at ? `Stage ${since(run.stage_started_at)}, total` : "Total";
  return `${stage}. ${stageElapsed} ${since(run.started_at)}.`;
}
