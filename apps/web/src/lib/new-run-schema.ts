import { z } from "zod";

import type { CaptureClip, CreateRunRequest, RunRecord } from "@cosmos-transfer-synthetic-robot-data/shared";
import { SLUG_RE } from "@/lib/run-status";

const MAX_SEED = 2 ** 31 - 1;
const SEED_RULE = `Seed must be a whole number from 0 to ${MAX_SEED}`;

/** Validation for the New run form; mirrors the API's CreateRunRequest limits. */
export const variationSchema = z.object({
  prompt: z.string().trim().min(1, "Describe the variation").max(4000),
  negativePrompt: z.string().max(4000),
  seed: z
    .string()
    .regex(/^\d+$/, SEED_RULE)
    .refine((v) => Number(v) <= MAX_SEED, SEED_RULE),
});

export const newRunSchema = z.object({
  name: z.string().max(80),
  robot: z.string().regex(SLUG_RE, "Pick a robot"),
  session: z.string().regex(SLUG_RE, "Pick a session"),
  sourceKeys: z
    .array(z.string())
    .min(1, "Pick at least one source clip")
    .max(8, "Pick at most 8 source clips"),
  variations: z.array(variationSchema).min(1).max(4, "At most 4 variations per run"),
});

export type NewRunValues = z.infer<typeof newRunSchema>;

/** Example shown as the prompt placeholder (matches the bundled fabric-folding captures); never a value. */
export const PROMPT_PLACEHOLDER = "The same two robot arms folding blue fabric, under warm evening light";

/** Seed placeholder: the API preset's `default_seed` when known. */
export function seedPlaceholder(defaultSeed?: number): string {
  return String(defaultSeed ?? 2025);
}

/** An empty variation: prompt and seed are typed by the user, guided by placeholders. */
export function newVariation() {
  return { prompt: "", negativePrompt: "", seed: "" };
}

/** Initial form values: everything empty, one variation row. */
export function newRunDefaults(): NewRunValues {
  return { name: "", robot: "", session: "", sourceKeys: [], variations: [newVariation()] };
}

/** "Use these settings" from an existing run: inputs only, never its outputs. */
export function fromRun(run: RunRecord): NewRunValues {
  return {
    name: "",
    robot: run.robot,
    session: run.session,
    sourceKeys: run.sources.map((s) => s.key),
    variations: run.variations.map((v) => ({
      prompt: v.prompt,
      negativePrompt: v.negative_prompt ?? "",
      seed: String(v.seed),
    })),
  };
}

type CaptureRef = Pick<CaptureClip, "key" | "robot" | "session" | "sha256">;

/** The only usable clip of a robot/session, ticked for the user; else none. */
function onlyClip(captures: readonly CaptureRef[], robot: string, session: string): string[] {
  const clips = captures.filter((c) => c.robot === robot && c.session === session);
  return clips.length === 1 && clips[0].sha256 ? [clips[0].key] : [];
}

/**
 * Form changes for a robot or session pick. Picking a robot clears the session
 * and sources, picking a session clears the sources; when there is only one
 * session or one usable clip it is picked too, so a single-clip capture is
 * ready to submit. Returns null for "": Radix Select's hidden native <select>
 * reports "" when its value has no <option> yet (captures still loading),
 * which is not a user pick and must not wipe values restored by "Use these
 * settings".
 */
export function selectionChange(
  field: "robot" | "session",
  value: string,
  captures: readonly CaptureRef[] = [],
  robot = "",
): Partial<NewRunValues> | null {
  if (!value) return null;
  if (field === "session") return { session: value, sourceKeys: onlyClip(captures, robot, value) };
  const sessions = [...new Set(captures.filter((c) => c.robot === value).map((c) => c.session))];
  const session = sessions.length === 1 ? sessions[0] : "";
  return { robot: value, session, sourceKeys: session ? onlyClip(captures, value, session) : [] };
}

/** Form values to the API request: blank optional fields are omitted. */
export function toCreateRunRequest(values: NewRunValues): CreateRunRequest {
  return {
    name: values.name.trim() || null,
    robot: values.robot,
    session: values.session,
    source_keys: values.sourceKeys,
    variations: values.variations.map((v) => ({
      prompt: v.prompt.trim(),
      negative_prompt: v.negativePrompt.trim() || null,
      seed: Number(v.seed),
    })),
  };
}
