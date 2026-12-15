import { z } from "zod";

import { SLUG_RE } from "@/lib/run-status";
import { THEME_OPTIONS } from "@/lib/theme-preference";

/**
 * Validation for the Settings form (`components/settings/settings-form.tsx`).
 *
 * Kept outside the component so the rules and their user-facing messages are
 * unit-tested without rendering the form. See `docs/features/settings.md`.
 */
export const settingsSchema = z.object({
  theme: z.enum(THEME_OPTIONS),
  defaultDataset: z
    .string()
    .refine(
      (v) => v === "" || SLUG_RE.test(v),
      "Use lowercase letters, digits and hyphens (max 63 characters)",
    ),
});

export type SettingsValues = z.infer<typeof settingsSchema>;
