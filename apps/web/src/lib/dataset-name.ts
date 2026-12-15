import { SLUG_RE } from "@/lib/run-status";

const SUFFIX = "-synthetic";
const MAX_SLUG = 63;

/**
 * The name the Publish dialog starts with: the Settings default when one is
 * saved, else `<robot>-<session>-synthetic`, cut to the 63-character slug limit.
 */
export function defaultDatasetName(stored: string, run: { robot: string; session: string }): string {
  if (stored) return stored;
  const base = `${run.robot}-${run.session}`.slice(0, MAX_SLUG - SUFFIX.length).replace(/-+$/, "");
  return `${base}${SUFFIX}`;
}

/** Why a dataset name is refused, or null when the API will accept it. */
export function datasetNameError(name: string): string | null {
  if (!name) return "Enter a dataset name.";
  if (!SLUG_RE.test(name)) {
    return "Use lowercase letters, digits and hyphens, starting with a letter or digit (at most 63 characters).";
  }
  return null;
}
