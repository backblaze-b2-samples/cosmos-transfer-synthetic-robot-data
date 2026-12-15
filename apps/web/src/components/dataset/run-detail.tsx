"use client";

import Link from "next/link";
import { FileText } from "lucide-react";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { ErrorState } from "@/components/ui/error-state";
import { Skeleton } from "@/components/ui/skeleton";
import { EntryCard } from "@/components/dataset/entry-card";
import { RunActions } from "@/components/dataset/run-actions";
import { RunProgress } from "@/components/dataset/run-progress";
import { StatusBadge } from "@/components/dataset/status-badge";
import { useModelInfo, usePreviewUrl, useRun } from "@/lib/queries";
import { isActiveStatus } from "@/lib/run-status";

export function RunDetail({ runId }: { runId: string }) {
  const { data: run, isLoading, error, refetch } = useRun(runId);
  const { data: model } = useModelInfo();
  const log = usePreviewUrl(run?.log_key, !!run && !isActiveStatus(run.status));

  if (isLoading) return <Skeleton className="h-64 w-full" />;
  if (error || !run) return <ErrorState error={error} onRetry={() => refetch()} />;
  const replayable = model?.generator === run.generator;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-border pb-5">
        <div className="space-y-1.5">
          <h1 className="page-title">{run.name}</h1>
          <div className="flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
            <StatusBadge status={run.status} />
            <span className="font-mono text-xs">{run.run_id}</span>
            <span>
              {run.robot} / {run.session} · {run.generator}
            </span>
            {run.released_as && (
              <Link
                className="underline underline-offset-4"
                href={`/release?dataset=${run.released_as.split("/v")[0]}&version=${run.released_as.split("/v")[1]}`}
              >
                released as {run.released_as}
              </Link>
            )}
          </div>
        </div>
        <RunActions run={run} />
      </div>

      {isActiveStatus(run.status) && <RunProgress run={run} />}
      {run.status === "failed" && (
        <Alert variant="destructive">
          <AlertTitle>Run failed</AlertTitle>
          <AlertDescription>
            <span>{run.error}</span>
          </AlertDescription>
        </Alert>
      )}
      {run.replay_of && (
        <Alert>
          <AlertTitle>Replay of {run.replay_of}</AlertTitle>
          <AlertDescription>
            <span>
              {run.replay_comparison
                ? `Video stream identical: ${run.replay_comparison.output_sha256_matches ? "yes" : "no"}. ` +
                  `Mean absolute pixel difference: ${run.replay_comparison.mean_abs_pixel_diff} (0 to 255).`
                : "The comparison appears when the replay completes."}
            </span>
          </AlertDescription>
        </Alert>
      )}

      <Card>
        <CardContent className="p-4 flex flex-wrap items-center gap-3 text-sm">
          <span className="text-muted-foreground">
            {run.sources.length} source clip(s) × {run.variations.length} variation(s)
          </span>
          {log.data && (
            <Button asChild size="sm" variant="ghost">
              <a href={log.data.url} target="_blank" rel="noopener noreferrer">
                <FileText className="h-3.5 w-3.5" aria-hidden /> Generation log
              </a>
            </Button>
          )}
        </CardContent>
      </Card>

      {run.entries.map((entry) => (
        <EntryCard key={entry.clip_id} entry={entry} allowReplay={replayable && run.status === "complete"} />
      ))}
    </div>
  );
}
