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
