"use client";

import { useEffect, useRef, useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { useTheme } from "next-themes";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import {
  Form,
  FormControl,
  FormDescription,
  FormField,
  FormItem,
  FormLabel,
  FormMessage,
} from "@/components/ui/form";
import {
  DEFAULT_THEME,
  THEME_OPTIONS,
  normalizeTheme,
} from "@/lib/theme-preference";
import { settingsSchema, type SettingsValues } from "@/lib/settings-schema";
import {
  DATASET_PREFERENCES_DEFAULTS,
  loadDatasetPreferences,
  saveDatasetPreferences,
} from "@/lib/dataset-preferences";

// Two preferences, both real. Theme is owned by next-themes (applied and
// persisted under its own key). The default dataset name pre-fills the
// Publish dialog on a run page; it lives in localStorage and the API only
// sees it when the user publishes. See docs/features/settings.md.
const defaultValues: SettingsValues = {
  ...DATASET_PREFERENCES_DEFAULTS,
  theme: DEFAULT_THEME,
};

export function SettingsForm() {
  const [submitting, setSubmitting] = useState(false);
  const { setTheme, theme } = useTheme();
  const hydratedRef = useRef(false);
  const form = useForm<SettingsValues>({
    resolver: zodResolver(settingsSchema),
    defaultValues,
  });

  // Hydrate once, after next-themes has resolved the active theme on the
  // client (it is undefined during the first paint), so the form opens
  // pre-filled with what is actually in effect.
  useEffect(() => {
    if (hydratedRef.current || theme === undefined) return;
    hydratedRef.current = true;
    form.reset({ ...loadDatasetPreferences(), theme: normalizeTheme(theme) });
  }, [form, theme]);

  const onSubmit = (values: SettingsValues) => {
    setSubmitting(true);
    setTheme(values.theme);
    const stored = saveDatasetPreferences({ defaultDataset: values.defaultDataset });
    setSubmitting(false);
    if (stored) {
      toast.success("Preferences saved in this browser");
    } else {
      toast.warning("Theme applied; dataset name not stored", {
        description: "Your browser blocked local storage, so the default dataset name won't persist.",
      });
    }
  };

  return (
    <Form {...form}>
      <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-6">
        <Card>
          <CardHeader className="border-b border-border py-4 px-5">
            <CardTitle className="card-title">Releases</CardTitle>
          </CardHeader>
          <CardContent className="p-5 space-y-4">
            <FormField
              control={form.control}
              name="defaultDataset"
              render={({ field }) => (
                <FormItem>
                  <FormLabel>Default dataset name</FormLabel>
                  <FormControl>
                    <Input className="max-w-sm font-mono" placeholder="robot-fabric-synthetic" {...field} />
                  </FormControl>
                  <FormDescription>
                    Pre-fills the Publish dialog. Each publish creates the next version of this
                    dataset; you can still change the name before publishing.
                  </FormDescription>
                  <FormMessage />
                </FormItem>
              )}
            />
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="border-b border-border py-4 px-5">
            <CardTitle className="card-title">Appearance</CardTitle>
          </CardHeader>
          <CardContent className="p-5 space-y-6">
            <FormField
              control={form.control}
              name="theme"
              render={({ field }) => (
                <FormItem>
                  <FormLabel>Theme</FormLabel>
                  <FormControl>
                    <RadioGroup
                      onValueChange={field.onChange}
                      value={field.value}
                      className="flex gap-6"
                    >
                      {THEME_OPTIONS.map((t) => (
                        <label
                          key={t}
                          className="flex items-center gap-2 text-sm capitalize cursor-pointer"
                        >
                          <RadioGroupItem value={t} />
                          {t}
                        </label>
                      ))}
                    </RadioGroup>
                  </FormControl>
                  <FormDescription>
                    Applied when you save. The header toggle changes it too.
                  </FormDescription>
                  <FormMessage />
                </FormItem>
              )}
            />
          </CardContent>
        </Card>

        <div className="flex items-center justify-end gap-2">
          <Button type="button" variant="outline" onClick={() => form.reset(defaultValues)}>
            Reset
          </Button>
          <Button type="submit" disabled={submitting}>
            {submitting ? "Saving..." : "Save changes"}
          </Button>
        </div>
      </form>
    </Form>
  );
}
