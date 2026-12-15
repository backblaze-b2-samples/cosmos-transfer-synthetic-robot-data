<!-- last_verified: 2026-12-15 -->
# Feature: Settings

## Purpose
Keep the two per-browser preferences of the app: the color theme and the dataset name the Publish dialog starts with.

## Used By
- UI: `/settings` page (`SettingsForm`); the Publish dialog on `/run` reads the default dataset name
- API: none. There is no account system
- Storage: `next-themes`' own key for Theme; `localStorage` (`<app slug>-dataset-preferences`) for the default dataset name. There is no server-side preferences store

## Core Functions
- `apps/web/src/lib/theme-preference.ts`: `THEME_OPTIONS`, `DEFAULT_THEME`, `isThemeOption()`, `normalizeTheme()`
- `apps/web/src/lib/dataset-preferences.ts`: `loadDatasetPreferences()`, `saveDatasetPreferences()`; tolerant of missing, corrupt or invalid values, SSR-safe
- `apps/web/src/lib/settings-schema.ts`: the form's validation (zod); the dataset name must be empty or match the API's slug rule `^[a-z0-9][a-z0-9-]{0,62}$`
- `apps/web/src/components/settings/settings-form.tsx`: the form, pre-filled on open from the active theme and stored preferences
- `apps/web/src/components/layout/theme-provider.tsx`: `next-themes` provider (the single owner of the theme)

## Canonical Files
- Edit-form pattern: `apps/web/src/components/settings/settings-form.tsx`

## Inputs
- theme: `"light" | "dark" | "system"`
- defaultDataset: string, empty or a slug

## Outputs
- Theme applied immediately and persisted by `next-themes`
- Default dataset name persisted to `localStorage`; nothing is sent to the API until a publish

## Flow
- The form opens pre-filled once `next-themes` has resolved the theme on the client.
- Save applies the theme and stores the dataset name. If storage is blocked, the toast says the theme changed but the name did not persist.
- Opening the Publish dialog on a run reads the stored name as its starting value; with none stored it starts from `<robot>-<session>-synthetic`. The user can still change it.

## Edge Cases
- Stored dataset name that is not a valid slug -> treated as empty
- Private mode or blocked storage -> warning toast, theme still applied

## UX States (if applicable)
- Loaded: pre-filled form; Reset returns to defaults (system theme, empty dataset name)

## Verification
- Test files: `apps/web/src/lib/settings-schema.test.ts`, `apps/web/src/lib/dataset-preferences.test.ts`, `apps/web/src/lib/theme-preference.test.ts`
- Required cases: valid and invalid dataset names, unknown theme, storage round trip, corrupt storage, SSR
- Focused verify command: `pnpm test:web`
- Default pre-PR verify command: `pnpm verify`
- Pass criteria: unit tests green

## Related Docs
- [docs/features/releases.md](releases.md)
- [docs/frontend-conventions.md](../frontend-conventions.md)
