"use client";

import { useEffect, useMemo, useRef } from "react";
import { useRouter } from "next/navigation";
import { useFieldArray, useForm, useWatch } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { Info, Plus, Trash2 } from "lucide-react";
import { toast } from "sonner";

import type { RunRecord } from "@cosmos-transfer-synthetic-robot-data/shared";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Form,
  FormControl,
  FormDescription,
  FormField,
  FormItem,
  FormLabel,
  FormMessage,
} from "@/components/ui/form";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { PresetSummary } from "@/components/dataset/preset-summary";
import {
  fromRun,
  newRunDefaults,
  newRunSchema,
  newVariation,
  PROMPT_PLACEHOLDER,
  seedPlaceholder,
  selectionChange,
  toCreateRunRequest,
  type NewRunValues,
} from "@/lib/new-run-schema";
import { useCaptures, useCreateRun, useModelInfo } from "@/lib/queries";

export function NewRunForm({ template, defaultSeed }: { template?: RunRecord; defaultSeed?: number }) {
  const router = useRouter();
  const createRun = useCreateRun();
  const { data: model } = useModelInfo();
  const { data: captures = [] } = useCaptures();
  const form = useForm<NewRunValues>({ resolver: zodResolver(newRunSchema), defaultValues: newRunDefaults() });
  const variations = useFieldArray({ control: form.control, name: "variations" });
  const prefilled = useRef(false);
  const applySelection = (field: "robot" | "session", value: string) => {
    const patch = selectionChange(field, value, captures, form.getValues("robot"));
    if (!patch) return;
    for (const [key, v] of Object.entries(patch)) form.setValue(key as keyof NewRunValues, v as never);
  };

  useEffect(() => {
    if (template && !prefilled.current) {
      prefilled.current = true;
      form.reset(fromRun(template));
    }
  }, [form, template]);

  const robot = useWatch({ control: form.control, name: "robot" });
  const session = useWatch({ control: form.control, name: "session" });
  const robots = useMemo(() => [...new Set(captures.map((c) => c.robot))].sort(), [captures]);
  const sessions = useMemo(
    () => [...new Set(captures.filter((c) => c.robot === robot).map((c) => c.session))].sort(),
    [captures, robot],
  );
  const clips = captures.filter((c) => c.robot === robot && c.session === session);
  const isStub = model?.generator === "stub";

  const onSubmit = (values: NewRunValues) =>
    createRun.mutate(toCreateRunRequest(values), {
      onSuccess: (run) => {
        toast.success("Run queued", { description: `${run.name}: one GPU job runs at a time.` });
        router.push(`/run?id=${run.run_id}`);
      },
      onError: (error) => toast.error("Could not start the run", { description: error.message }),
    });

  return (
    <Form {...form}>
      <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-6">
        {isStub && (
          <Alert>
            <Info />
            <AlertTitle>Stub generator active</AlertTitle>
            <AlertDescription>
              {model?.generator_reason}. A run takes seconds and produces placeholder clips (a
              seeded color transform of the source), labeled and traced exactly like model output.
            </AlertDescription>
          </Alert>
        )}

        <Card>
          <CardHeader className="border-b border-border py-4 px-5">
            <CardTitle className="card-title">Source captures</CardTitle>
          </CardHeader>
          <CardContent className="p-5 space-y-4">
            <FormField control={form.control} name="name" render={({ field }) => (
              <FormItem>
                <FormLabel>Run name</FormLabel>
                <FormControl><Input placeholder="first-run" {...field} /></FormControl>
                <FormDescription>Optional. Defaults to the run id.</FormDescription>
                <FormMessage />
              </FormItem>
            )} />
            <div className="grid gap-4 sm:grid-cols-2">
              <FormField control={form.control} name="robot" render={({ field }) => (
                <FormItem>
                  <FormLabel>Robot</FormLabel>
                  <Select value={field.value} onValueChange={(v) => applySelection("robot", v)}>
                    <FormControl><SelectTrigger className="w-full"><SelectValue placeholder="Choose a robot" /></SelectTrigger></FormControl>
                    <SelectContent>
                      {robots.map((r) => <SelectItem key={r} value={r}>{r}</SelectItem>)}
                    </SelectContent>
                  </Select>
                  <FormMessage />
                </FormItem>
              )} />
              <FormField control={form.control} name="session" render={({ field }) => (
                <FormItem>
                  <FormLabel>Session</FormLabel>
                  <Select value={field.value} disabled={!robot} onValueChange={(v) => applySelection("session", v)}>
                    <FormControl><SelectTrigger className="w-full"><SelectValue placeholder="Choose a session" /></SelectTrigger></FormControl>
                    <SelectContent>
                      {sessions.map((s) => <SelectItem key={s} value={s}>{s}</SelectItem>)}
                    </SelectContent>
                  </Select>
                  <FormMessage />
                </FormItem>
              )} />
            </div>
            <FormField control={form.control} name="sourceKeys" render={({ field }) => (
              <FormItem>
                <FormLabel>Source clips</FormLabel>
                <FormDescription>
                  1 to 8 clips. Start with one clip and one variation: about 20 minutes on one A100 for a 4 s 640x480 clip, mostly one-time model and guardrail load; denoising was about 8.6 minutes per clip, so extra clips in the same run cost far less.
                </FormDescription>
                <div className="space-y-2">
                  {clips.length === 0 && (
                    <p className="text-sm text-muted-foreground">Choose a robot and session first.</p>
                  )}
                  {clips.map((c) => (
                    <label key={c.key} className="flex items-center gap-2 text-sm">
                      <Checkbox
                        checked={field.value.includes(c.key)}
                        disabled={!c.sha256}
                        onCheckedChange={(on) =>
                          field.onChange(on ? [...field.value, c.key] : field.value.filter((k) => k !== c.key))
                        }
                      />
                      <span>{c.name}</span>
                      {!c.sha256 && <span className="text-xs text-destructive">no recorded checksum</span>}
                    </label>
                  ))}
                </div>
                <FormMessage />
              </FormItem>
            )} />
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="border-b border-border py-4 px-5">
            <CardTitle className="card-title">Variations</CardTitle>
          </CardHeader>
          <CardContent className="p-5 space-y-5">
            {variations.fields.map((row, index) => (
              <div key={row.id} className="space-y-3 rounded-md border border-border p-4">
                <div className="flex items-center justify-between">
                  <span className="text-sm font-medium">Variation {index + 1}</span>
                  {variations.fields.length > 1 && (
                    <Button type="button" variant="ghost" size="sm" onClick={() => variations.remove(index)}>
                      <Trash2 className="h-3.5 w-3.5" aria-hidden /> Remove
                    </Button>
                  )}
                </div>
                <FormField control={form.control} name={`variations.${index}.prompt`} render={({ field }) => (
                  <FormItem>
                    <FormLabel>Prompt</FormLabel>
                    <FormControl>
                      <Textarea rows={3} placeholder={PROMPT_PLACEHOLDER} {...field} />
                    </FormControl>
                    <FormMessage />
                  </FormItem>
                )} />
                <FormField control={form.control} name={`variations.${index}.negativePrompt`} render={({ field }) => (
                  <FormItem>
                    <FormLabel>Negative prompt</FormLabel>
                    <FormControl><Textarea rows={2} placeholder="Leave empty to use the upstream default" {...field} /></FormControl>
                    <FormMessage />
                  </FormItem>
                )} />
                <FormField control={form.control} name={`variations.${index}.seed`} render={({ field }) => (
                  <FormItem>
                    <FormLabel>Seed</FormLabel>
                    <FormControl><Input inputMode="numeric" className="w-40 font-mono" placeholder={seedPlaceholder(defaultSeed)} {...field} /></FormControl>
                    <FormDescription>A whole number from 0 to 2147483647. Fixed seeds make every clip reproducible from its manifest entry.</FormDescription>
                    <FormMessage />
                  </FormItem>
                )} />
              </div>
            ))}
            {variations.fields.length < 4 && (
              <Button type="button" variant="outline" size="sm" onClick={() => variations.append(newVariation())}>
                <Plus className="h-3.5 w-3.5" aria-hidden /> Add variation
              </Button>
            )}
          </CardContent>
        </Card>

        {model && <PresetSummary model={model} />}

        {/* Sticky so the primary action stays in view on a long form. */}
        <div className="sticky bottom-0 z-10 -mx-1 flex items-center justify-end gap-3 border-t border-border bg-background/95 px-1 py-3 backdrop-blur">
          <span className="text-xs text-muted-foreground">One GPU job runs at a time.</span>
          <Button type="submit" disabled={createRun.isPending}>
            {createRun.isPending ? "Queuing..." : "Start run"}
          </Button>
        </div>
      </form>
    </Form>
  );
}
