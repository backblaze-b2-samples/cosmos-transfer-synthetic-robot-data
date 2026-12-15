import { z } from "zod";

import type { CreateRunRequest } from "@cosmos-transfer-synthetic-robot-data/shared";
import { SLUG_RE } from "@/lib/run-status";

/** Validation for the New run form; mirrors the API's CreateRunRequest limits. */
export const variationSchema = z.object({
  prompt: z.string().trim().min(1, "Describe the variation").max(4000),
  negativePrompt: z.string().max(4000),
  seed: z
    .string()
    .regex(/^\d+$/, "Seed must be a whole number")
    .refine((v) => Number(v) <= 2 ** 31 - 1, "Seed must be below 2147483648"),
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

export const EMPTY_VARIATION = { prompt: "", negativePrompt: "", seed: "" };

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
