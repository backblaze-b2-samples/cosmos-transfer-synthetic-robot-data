/**
 * Browser-side preferences for the Dataset library (Settings page).
 *
 * Only one value today: the dataset name the Publish dialog starts with. It
 * persists to `localStorage` under an app-namespaced key; the API never sees it
 * until the user publishes. Theme is owned by `next-themes` (see
 * `theme-preference.ts`), not stored here.
 */

import { APP_SLUG } from "@/lib/app-config";
import { SLUG_RE } from "@/lib/run-status";

export interface DatasetPreferences {
  defaultDataset: string;
}

export const DATASET_PREFERENCES_DEFAULTS: DatasetPreferences = {
  defaultDataset: "",
};

export const DATASET_PREFERENCES_STORAGE_KEY = `${APP_SLUG}-dataset-preferences`;

/** Stored preferences, tolerating a missing, corrupt or invalid blob. SSR-safe. */
export function loadDatasetPreferences(): DatasetPreferences {
  if (typeof window === "undefined") return { ...DATASET_PREFERENCES_DEFAULTS };
  try {
    const raw = window.localStorage.getItem(DATASET_PREFERENCES_STORAGE_KEY);
    const stored: unknown = raw ? JSON.parse(raw) : null;
    const name =
      stored && typeof stored === "object"
        ? (stored as Record<string, unknown>).defaultDataset
        : undefined;
    return {
      defaultDataset: typeof name === "string" && SLUG_RE.test(name) ? name : "",
    };
  } catch {
    return { ...DATASET_PREFERENCES_DEFAULTS };
  }
}

/** Persist; returns false when storage is unavailable so the caller can say so. */
export function saveDatasetPreferences(values: DatasetPreferences): boolean {
  if (typeof window === "undefined") return false;
  try {
    window.localStorage.setItem(DATASET_PREFERENCES_STORAGE_KEY, JSON.stringify(values));
    return true;
  } catch {
    return false;
  }
}
