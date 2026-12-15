"use client";

import { RotateCcw } from "lucide-react";
import { useRouter } from "next/navigation";
import { toast } from "sonner";

import type { ManifestEntry } from "@cosmos-transfer-synthetic-robot-data/shared";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible";
import { StoredVideo } from "@/components/dataset/stored-video";
import { useReplayEntry } from "@/lib/queries";

/** One generated clip: the three videos side by side, its labels and its lineage. */
export function EntryCard({ entry, allowReplay }: { entry: ManifestEntry; allowReplay: boolean }) {
  const router = useRouter();
  const replay = useReplayEntry();
  const control = entry.controls[0];

  const onReplay = () =>
    replay.mutate(
      { runId: entry.run_id, clipId: entry.clip_id },
      {
        onSuccess: (run) => router.push(`/run?id=${run.run_id}`),
        onError: (error) => toast.error("Replay refused", { description: error.message }),
      },
    );

  return (
    <Card>
      <CardHeader className="border-b border-border py-3 px-5 flex flex-row flex-wrap items-center justify-between gap-2">
        <CardTitle className="card-title font-mono text-sm">{entry.clip_id}</CardTitle>
        <div className="flex items-center gap-2">
          <Badge variant="outline">seed {entry.seed}</Badge>
          <Badge variant={entry.guardrail === "passed" ? "default" : "secondary"}>
            guardrail: {entry.guardrail}
          </Badge>
          {allowReplay && (
            <Button size="sm" variant="outline" disabled={replay.isPending} onClick={onReplay}>
              <RotateCcw className="h-3.5 w-3.5" aria-hidden /> Replay
            </Button>
          )}
        </div>
      </CardHeader>
      <CardContent className="p-5 space-y-4">
        <p className="text-sm">{entry.prompt}</p>
        {/* Staging re-hashes every capture and fails the run on a mismatch. */}
        <p className="text-xs text-muted-foreground">
          Source SHA-256 verified{" "}
          <code className="font-mono" title={entry.source_sha256}>{entry.source_sha256.slice(0, 12)}</code>
          {" "}against the checksum recorded when the capture was seeded.
        </p>
        <div className="grid gap-4 md:grid-cols-3">
          <StoredVideo objectKey={entry.source_key} label="Source capture" />
          {control && <StoredVideo objectKey={control.key} label="Edge control (model input)" />}
          <StoredVideo objectKey={entry.output_key} label="Generated (labeled synthetic)" />
        </div>
        <div>
          <h3 className="text-xs font-medium text-muted-foreground mb-1.5">
            Labels read back from the MP4 container
          </h3>
          <div className="flex flex-wrap gap-1.5">
            {Object.entries(entry.container_tags ?? {}).map(([k, v]) => (
              <Badge key={k} variant="secondary" className="font-mono text-[11px] h-auto max-w-full whitespace-normal break-all text-left" title={v}>
                {k}={v}
              </Badge>
            ))}
          </div>
        </div>
        <Collapsible>
          <CollapsibleTrigger asChild>
            <Button variant="ghost" size="sm" className="px-0">Show full manifest entry</Button>
          </CollapsibleTrigger>
          <CollapsibleContent>
            <pre className="mt-2 max-h-96 max-w-full overflow-auto whitespace-pre-wrap break-all rounded-md bg-muted p-3 text-xs">
              {JSON.stringify(entry, null, 2)}
            </pre>
          </CollapsibleContent>
        </Collapsible>
      </CardContent>
    </Card>
  );
}
