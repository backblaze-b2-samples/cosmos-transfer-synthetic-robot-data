// GENERATED FILE: DO NOT EDIT.
//
// Written by `pnpm gen:api` from:
//   docs/api/openapi.json
//
// Hand edits are discarded by the next `pnpm gen:api`. `pnpm gen:check`
// (part of `pnpm verify:web`) fails while this file disagrees with the
// contract. To change what is here, change the FastAPI route or Pydantic
// model and re-run `pnpm contract:export && pnpm gen:api`.

/** A real robot capture stored under `<DATA_PREFIX>capture/`. */
export interface CaptureClip {
  key: string;
  license: string | null;
  name: string;
  robot: string;
  session: string;
  /**
   * SHA-256 recorded in object metadata at seed time; null when missing
   * (staging will refuse it).
   */
  sha256: string | null;
  size_bytes: number;
  source: string | null;
}

export interface ChecksumMismatch {
  actual: string;
  expected: string;
  key: string;
}

/** The control video the model was conditioned on. */
export interface ControlRef {
  control_weight: number;
  edge_threshold_preset: string;
  key: string;
  /** Original run key; set only in release manifests. */
  run_key?: string | null;
  sha256: string;
  type?: string;
}

export interface CreateRunRequest {
  name?: string | null;
  robot: string;
  session: string;
  source_keys: string[];
  variations: Variation[];
}

/** One day's upload count, for the dashboard activity chart. */
export interface DailyUploadCount {
  date: string;
  uploads: number;
}

/** Acknowledgement that one object was removed from the bucket. */
export interface DeleteFileResponse {
  deleted: boolean;
  key: string;
}

export interface DeleteRunResponse {
  deleted_keys: string[];
  run_id: string;
}

/** Canny edge control settings, fixed for every run. */
export interface EdgeControlPreset {
  control_weight?: number;
  preset_edge_threshold?: string;
  /** Canny lower threshold for the preset. */
  t_lower: number;
  /** Canny upper threshold for the preset. */
  t_upper: number;
}

/** One stored object as the file list and the by-key metadata route see it. */
export interface FileMetadata {
  content_type: string;
  filename: string;
  folder: string;
  key: string;
  size_bytes: number;
  size_human: string;
  uploaded_at: string;
  /**
   * Public object URL, set only when B2_PUBLIC_URL_BASE is configured and
   * the bucket is public. Null otherwise: the UI asks for a presigned URL
   * instead.
   */
  url: string | null;
}

/** Rich metadata recomputed on demand by re-reading the stored object. */
export interface FileMetadataDetail {
  /** Audio/video: bits per second. */
  bitrate: number | null;
  /** Audio/video: codec name. */
  codec: string | null;
  /** Audio/video: duration in seconds. */
  duration_seconds: number | null;
  /**
   * Image-specific: EXIF tags, values stringified. Null for non-images or
   * when no EXIF block was present.
   */
  exif: Record<string, string> | null;
  extension: string;
  filename: string;
  /** Image-specific: pixel height. Null for non-images. */
  image_height: number | null;
  /** Image-specific: pixel width. Null for non-images. */
  image_width: number | null;
  md5: string;
  /**
   * Set when a format-specific extractor was skipped or failed (e.g. an
   * image above Pillow's decompression-bomb limit). The core fields are
   * always exact, so the UI shows this instead of silently dropping the
   * Image / PDF section.
   */
  metadata_warning: string | null;
  mime_type: string;
  /** PDF-specific: author. */
  pdf_author: string | null;
  /** PDF-specific: page count. Null for non-PDFs. */
  pdf_pages: number | null;
  /** PDF-specific: title. */
  pdf_title: string | null;
  sha256: string;
  size_bytes: number;
  size_human: string;
  uploaded_at: string;
}

/** A short-lived presigned GET for downloading or previewing one object. */
export interface FileUrlResponse {
  /**
   * Presigned GET URL. Download URLs force an attachment disposition;
   * preview URLs are signed inline so a PDF renders in place.
   */
  url: string;
}

/** The trial generation settings every run uses (read-only in the UI). */
export interface GenerationPreset {
  default_negative_prompt: string;
  default_seed?: number;
  edge: EdgeControlPreset;
  guidance?: number;
  keep_input_resolution?: boolean;
  num_conditional_frames?: number;
  num_steps?: number;
  num_video_frames_per_chunk?: number;
  resolution?: string;
}

export interface HTTPValidationError {
  detail?: ValidationError[];
}

/**
 * Liveness plus B2 reachability. The route answers HTTP 200 even when B2
 * is unreachable, so a caller must read `b2_connected` rather than
 * trusting the status code.
 */
export interface HealthStatus {
  /** True when the bucket answered a cheap head request. */
  b2_connected: boolean;
  /** "healthy" when B2 answered, else "degraded". */
  status: string;
}

/** Lineage for one generated clip: everything needed to trace it back. */
export interface ManifestEntry {
  clip_id: string;
  code_commit: string;
  code_repo: string;
  /** Labels read back from the MP4 container after tagging. */
  container_tags?: Record<string, string>;
  controls: ControlRef[];
  created_at: string;
  duration_s: number;
  fps: number;
  generation_seconds: number;
  generator: string;
  guardrail: string;
  guidance: number;
  height: number;
  model: string;
  model_license: string;
  model_revision: string;
  negative_prompt: string;
  num_frames: number;
  num_steps: number;
  output_key: string;
  output_sha256: string;
  prompt: string;
  /** `<run_id>/<clip_id>` of the entry this one replays. */
  replay_of?: string | null;
  resolution: string;
  run_id: string;
  /** Original run key; set only in release manifests. */
  run_output_key?: string | null;
  schema_version?: number;
  seed: number;
  size_bytes: number;
  source_key: string;
  source_license: string;
  source_sha256: string;
  synthetic?: boolean;
  synthetic_label?: string;
  width: number;
}

/** Which generator this API process uses, and why. */
export interface ModelInfo {
  code_commit: string;
  code_repo: string;
  components: PinnedComponent[];
  cuda_available: boolean;
  generator: string;
  generator_reason: string;
  /** Always true: no code path disables guardrails. */
  guardrails_enabled: boolean;
  preset: GenerationPreset;
}

/** One upstream artifact the generator depends on, at an exact revision. */
export interface PinnedComponent {
  license: string;
  name: string;
  /** Hugging Face repo id or code repository URL. */
  repo: string;
  /** 40-hex commit SHA the component is pinned to. */
  revision: string;
  role: string;
}

export interface PublishReleaseRequest {
  dataset: string;
  run_id: string;
}

export interface ReleaseObject {
  key: string;
  sha256: string;
  size_bytes: number;
}

export interface ReleaseRecord {
  dataset: string;
  entries: ManifestEntry[];
  prefix: string;
  success: ReleaseSuccess;
  version: number;
}

/** Content of `_SUCCESS.json`, written last; covers every other object. */
export interface ReleaseSuccess {
  /**
   * License attribution the released data carries: "Built on NVIDIA
   * Cosmos" for Cosmos-generated releases, absent for stub releases.
   */
  attribution?: string | null;
  created_at: string;
  dataset: string;
  generator: string;
  model: string;
  model_revision: string;
  object_count: number;
  objects: ReleaseObject[];
  run_id: string;
  version: number;
}

export interface ReleaseSummary {
  /** False when `_SUCCESS.json` is missing: the release never finished. */
  complete: boolean;
  created_at: string | null;
  dataset: string;
  object_count: number;
  prefix: string;
  run_id: string | null;
  version: number;
}

export interface ReleaseVerification {
  checked: number;
  mismatches: ChecksumMismatch[];
  missing: string[];
  ok: boolean;
  unexpected: string[];
}

/** How a replayed clip compares with the entry it replays. */
export interface ReplayComparison {
  /** Mean absolute difference over all decoded pixels, 0 to 255. */
  mean_abs_pixel_diff: number;
  /** `<run_id>/<clip_id>` of the original entry. */
  original: string;
  /**
   * True when the video streams are byte-identical (container tags
   * excluded).
   */
  output_sha256_matches: boolean;
}

export interface RunRecord {
  /** Clips the generator has started so far: clip i of clips_total. */
  clips_started: number;
  /** Clips this run generates (sources x variations), once known. */
  clips_total: number | null;
  created_at: string;
  entries: ManifestEntry[];
  error: string | null;
  finished_at: string | null;
  generator: string;
  log_key: string;
  name: string;
  preset: GenerationPreset;
  /** `<dataset>/v<N>` once the run is published. */
  released_as: string | null;
  replay_comparison: ReplayComparison | null;
  replay_of: string | null;
  robot: string;
  run_id: string;
  session: string;
  sources: SourceClip[];
  /** When the current status began; set on every stage change. */
  stage_started_at: string | null;
  started_at: string | null;
  status: string;
  variations: Variation[];
}

export interface RunSummary {
  clip_count: number;
  created_at: string;
  finished_at: string | null;
  generator: string;
  name: string;
  released_as: string | null;
  run_id: string;
  status: string;
}

export interface SourceClip {
  key: string;
  license?: string | null;
  sha256?: string | null;
}

/** Aggregate bucket figures behind the dashboard stat cards. */
export interface UploadStats {
  total_downloads: number;
  total_files: number;
  total_size_bytes: number;
  total_size_human: string;
  uploads_today: number;
}

export interface ValidationError {
  ctx?: Record<string, unknown>;
  input?: unknown;
  loc: (string | number)[];
  msg: string;
  type: string;
}

/** One prompt and seed applied to every selected source clip. */
export interface Variation {
  /** Omit to use the upstream default negative prompt. */
  negative_prompt?: string | null;
  prompt: string;
  seed: number;
}
