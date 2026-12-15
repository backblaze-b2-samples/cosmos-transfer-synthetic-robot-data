"use client";

import Link from "next/link";
import { ShieldCheck } from "lucide-react";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ErrorState } from "@/components/ui/error-state";
import { Skeleton } from "@/components/ui/skeleton";
import { StoredVideo } from "@/components/dataset/stored-video";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { useRelease, useVerifyRelease } from "@/lib/queries";
import { formatDate, humanizeBytes } from "@/lib/utils";

export function ReleaseDetail({ dataset, version }: { dataset: string; version: number }) {
  const { data: release, isLoading, error, refetch } = useRelease(dataset, version);
  const verify = useVerifyRelease();

  if (isLoading) return <Skeleton className="h-64 w-full" />;
  if (error || !release) return <ErrorState error={error} onRetry={() => refetch()} />;
  const s = release.success;
  const result = verify.data;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-border pb-5">
        <div className="space-y-1.5">
          <h1 className="page-title">
            {release.dataset} v{release.version}
          </h1>
          <p className="text-sm text-muted-foreground">
            Immutable release at <code>{release.prefix}</code>, published {formatDate(s.created_at)} from
            run{" "}
            <Link className="underline underline-offset-4" href={`/run?id=${s.run_id}`}>
              {s.run_id}
            </Link>
            . Generator <strong>{s.generator}</strong>, model <code>{s.model}</code> @{" "}
            <code>{s.model_revision.slice(0, 12)}</code>.
          </p>
        </div>
        <Button size="sm" disabled={verify.isPending} onClick={() => verify.mutate({ dataset, version })}>
          <ShieldCheck className="h-3.5 w-3.5" aria-hidden />
          {verify.isPending ? "Verifying..." : "Verify checksums"}
        </Button>
      </div>

      {verify.error && <ErrorState error={verify.error} />}
      {result && (
        <Alert variant={result.ok ? "default" : "destructive"}>
          <AlertTitle>{result.ok ? "Release verified" : "Release does not match _SUCCESS.json"}</AlertTitle>
          <AlertDescription>
            <span>
              Re-read {result.checked} object(s) from B2. Mismatches: {result.mismatches.length}, missing:{" "}
              {result.missing.length}, unexpected: {result.unexpected.length}.
            </span>
            {result.mismatches.map((m) => (
              <code key={m.key} className="block text-xs">
                {m.key}: expected {m.expected.slice(0, 12)}…, got {m.actual.slice(0, 12)}…
              </code>
            ))}
            {[...result.missing, ...result.unexpected].map((k) => (
              <code key={k} className="block text-xs">{k}</code>
            ))}
          </AlertDescription>
        </Alert>
      )}

      <Card>
        <CardHeader className="border-b border-border py-4 px-5">
          <CardTitle className="card-title">
            Objects in <code>_SUCCESS.json</code> ({s.object_count})
          </CardTitle>
        </CardHeader>
        <CardContent className="p-4">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Key</TableHead>
                <TableHead className="text-right">Size</TableHead>
                <TableHead>SHA-256</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {s.objects.map((o) => (
                <TableRow key={o.key}>
                  <TableCell className="font-mono text-xs break-all">{o.key.slice(release.prefix.length)}</TableCell>
                  <TableCell className="text-right tabular-nums">{humanizeBytes(o.size_bytes)}</TableCell>
                  <TableCell className="font-mono text-xs" title={o.sha256}>
                    {o.sha256.slice(0, 16)}…
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="border-b border-border py-4 px-5">
          <CardTitle className="card-title">Clips and lineage ({release.entries.length})</CardTitle>
        </CardHeader>
        <CardContent className="p-4 space-y-3">
          {release.entries.map((e) => (
            <div key={e.clip_id} className="rounded-md border border-border p-3 text-sm space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <code className="text-xs">{e.clip_id}</code>
                <Badge variant="outline">seed {e.seed}</Badge>
                <Badge variant="secondary">{e.guardrail}</Badge>
              </div>
              <p>{e.prompt}</p>
              <div className="max-w-md">
                <StoredVideo objectKey={e.output_key} label="Released clip (labeled synthetic)" />
              </div>
              <p className="text-xs text-muted-foreground">
                From <code>{e.source_key}</code> ({e.source_license}), {e.width}x{e.height}, {e.num_frames} frames.
                License of the output: {e.model_license}.
              </p>
            </div>
          ))}
        </CardContent>
      </Card>
    </div>
  );
}
