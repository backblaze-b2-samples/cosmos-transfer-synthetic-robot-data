"use client";

import {
  useMutation,
  useQuery,
  useQueryClient,
  type QueryClient,
} from "@tanstack/react-query";
import {
  ApiError,
  createRun,
  deleteFile,
  deleteRun,
  getCaptures,
  getDownloadUrl,
  getFileDetail,
  getFiles,
  getFileStats,
  getHealth,
  getModelInfo,
  getPreviewUrl,
  getRelease,
  getReleases,
  getRun,
  getRuns,
  publishRelease,
  replayEntry,
  verifyRelease,
} from "@/lib/api-client";
import type {
  CaptureClip,
  CreateRunRequest,
  FileMetadata,
  FileMetadataDetail,
  FileUrlResponse,
  ModelInfo,
  ReleaseRecord,
  ReleaseSummary,
  ReleaseVerification,
  RunRecord,
  RunSummary,
} from "@cosmos-transfer-synthetic-robot-data/shared";
import { qk } from "@/lib/generated/query-keys";
import { isActiveStatus } from "@/lib/run-status";

// Query keys are GENERATED from the API contract (`pnpm gen:api`) and their
// hierarchy is declared in `scripts/gen/api-gen.config.json`, so invalidating
// a parent key still reaches its children and no hook can invent a key the API
// cannot answer. Path parameters (a run id, a release version) are appended to
// the generated key here, so `qk.run()` still invalidates every run detail.
//
// The caching policy below (staleTime, refetchInterval, retry, `enabled`
// gating, polling while a run is active, the query-vs-mutation choice, and the
// cache surgery in `dropDeletedFileFromCache`) is hand-written on purpose and
// is never generated.
export { qk };

export type Health = Awaited<ReturnType<typeof getHealth>>;

/** How often an active run is re-read while the user watches it. */
export const ACTIVE_RUN_POLL_MS = 2_000;

/**
 * Gate a query on something being open/visible. Deliberately the only option we
 * expose, so callers can't drift the caching policy per call site: the ⌘K
 * palette reuses `useFiles`' key (and therefore its cache) instead of fetching
 * its own private, smaller list.
 */
export interface QueryGate {
  enabled?: boolean;
}

export function useFiles(prefix = "", limit = 100, { enabled = true }: QueryGate = {}) {
  return useQuery<FileMetadata[], ApiError>({
    queryKey: qk.files(prefix, limit),
    queryFn: () => getFiles(prefix, limit),
    enabled,
  });
}

export function useFileStats({ enabled = true }: QueryGate = {}) {
  return useQuery({
    queryKey: qk.stats(),
    queryFn: getFileStats,
    enabled,
  });
}

// Presigned preview URL: only fetched when `enabled` is true (e.g., when the
// dialog opens, or a video player scrolls into a run page). Kept short-lived
// (60s) because the URL itself has a presigned expiry and is cheap to regenerate.
export function usePreviewUrl(key: string | undefined, enabled: boolean) {
  return useQuery({
    queryKey: qk.preview(key ?? ""),
    queryFn: () => getPreviewUrl(key as string),
    enabled: enabled && !!key,
    staleTime: 60_000,
  });
}

// Rich metadata for an already-stored file. The server recomputes it on demand
// (a full object download), so it's only fetched when `enabled`.
export function useFileDetail(key: string | undefined, enabled: boolean) {
  return useQuery<FileMetadataDetail, ApiError>({
    queryKey: qk.detail(key ?? ""),
    queryFn: () => getFileDetail(key as string),
    enabled: enabled && !!key,
    staleTime: 60_000,
  });
}

// Health poll for the top-of-app B2 banner. `retry: false` keeps a down API
// silent (the per-component ErrorState covers that); the banner only reacts to
// an up API reporting b2_connected: false.
export function useHealth() {
  return useQuery<Health>({
    queryKey: qk.health(),
    queryFn: getHealth,
    refetchInterval: 60_000,
    staleTime: 30_000,
    retry: false,
  });
}

/**
 * Drop a deleted object from every cached file list, plus its own cached
 * preview/detail entries, so the row disappears with the success toast instead
 * of after a multi-second bucket re-list. Exported for tests.
 */
export function dropDeletedFileFromCache(qc: QueryClient, fileKey: string) {
  qc.setQueriesData<FileMetadata[]>(
    // Partial key: matches qk.files(prefix, limit) for every prefix/limit.
    { queryKey: [...qk.all, "files"] },
    (previous) =>
      previous ? previous.filter((file) => file.key !== fileKey) : previous,
  );
  qc.removeQueries({ queryKey: qk.preview(fileKey) });
  qc.removeQueries({ queryKey: qk.detail(fileKey) });
}

/**
 * Fetch a download URL for one file. A mutation, not a query: it bumps the
 * server's download counter and must never be cached or replayed.
 */
export function useDownloadUrl() {
  const qc = useQueryClient();
  return useMutation<FileUrlResponse, ApiError, FileMetadata>({
    mutationFn: (file) => getDownloadUrl(file.key),
    onSuccess: () => qc.invalidateQueries({ queryKey: qk.stats() }),
  });
}

export function useDeleteFile() {
  const qc = useQueryClient();
  return useMutation<unknown, ApiError, string>({
    mutationFn: (fileKey: string) => deleteFile(fileKey),
    onSuccess: (_data, fileKey) => {
      dropDeletedFileFromCache(qc, fileKey);
      qc.invalidateQueries({ queryKey: qk.all });
    },
  });
}

// --- Synthetic robot data pipeline ---------------------------------------

// The generator choice only changes when the API restarts.
export function useModelInfo() {
  return useQuery<ModelInfo, ApiError>({
    queryKey: qk.model(),
    queryFn: getModelInfo,
    staleTime: 5 * 60_000,
  });
}

export function useCaptures(robot?: string, session?: string, { enabled = true }: QueryGate = {}) {
  return useQuery<CaptureClip[], ApiError>({
    queryKey: qk.captures(robot, session),
    queryFn: () => getCaptures(robot, session),
    enabled,
  });
}

/** Run list; keeps polling while any run is still queued or running. */
export function useRuns() {
  return useQuery<RunSummary[], ApiError>({
    queryKey: qk.runs(),
    queryFn: getRuns,
    refetchInterval: (query) =>
      query.state.data?.some((run) => isActiveStatus(run.status)) ? ACTIVE_RUN_POLL_MS * 2 : false,
  });
}

/** One run; polls every 2s until it reaches `complete` or `failed`. */
export function useRun(runId: string | undefined) {
  return useQuery<RunRecord, ApiError>({
    queryKey: [...qk.run(), runId ?? ""],
    queryFn: () => getRun(runId as string),
    enabled: !!runId,
    refetchInterval: (query) =>
      query.state.data && isActiveStatus(query.state.data.status) ? ACTIVE_RUN_POLL_MS : false,
  });
}

export function useCreateRun() {
  const qc = useQueryClient();
  return useMutation<RunRecord, ApiError, CreateRunRequest>({
    mutationFn: createRun,
    onSuccess: () => qc.invalidateQueries({ queryKey: qk.runs() }),
  });
}

export function useDeleteRun() {
  const qc = useQueryClient();
  return useMutation<unknown, ApiError, string>({
    mutationFn: deleteRun,
    onSuccess: (_data, runId) => {
      qc.removeQueries({ queryKey: [...qk.run(), runId] });
      qc.invalidateQueries({ queryKey: qk.runs() });
    },
  });
}

export function useReplayEntry() {
  const qc = useQueryClient();
  return useMutation<RunRecord, ApiError, { runId: string; clipId: string }>({
    mutationFn: ({ runId, clipId }) => replayEntry(runId, clipId),
    onSuccess: () => qc.invalidateQueries({ queryKey: qk.runs() }),
  });
}

export function useReleases(dataset?: string) {
  return useQuery<ReleaseSummary[], ApiError>({
    queryKey: qk.releases(dataset),
    queryFn: () => getReleases(dataset),
  });
}

// A complete release never changes, so its detail is cached indefinitely.
export function useRelease(dataset: string | undefined, version: number | undefined) {
  return useQuery<ReleaseRecord, ApiError>({
    queryKey: [...qk.release(), dataset ?? "", version ?? 0],
    queryFn: () => getRelease(dataset as string, version as number),
    enabled: !!dataset && !!version,
    staleTime: Infinity,
  });
}

export function usePublishRelease() {
  const qc = useQueryClient();
  return useMutation<ReleaseRecord, ApiError, { dataset: string; runId: string }>({
    mutationFn: ({ dataset, runId }) => publishRelease(dataset, runId),
    onSuccess: (_data, { runId }) => {
      qc.invalidateQueries({ queryKey: [...qk.all, "releases"] });
      qc.invalidateQueries({ queryKey: [...qk.run(), runId] });
      qc.invalidateQueries({ queryKey: qk.runs() });
    },
  });
}

/** Verify re-reads every object in B2: an action with a result, not a cached read. */
export function useVerifyRelease() {
  return useMutation<ReleaseVerification, ApiError, { dataset: string; version: number }>({
    mutationFn: ({ dataset, version }) => verifyRelease(dataset, version),
  });
}
