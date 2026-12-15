"use client";

import Link from "next/link";
import { Boxes, Film, PackageCheck } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorState } from "@/components/ui/error-state";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { StatusBadge } from "@/components/dataset/status-badge";
import { useCaptures, useReleases, useRuns } from "@/lib/queries";
import { formatDate, humanizeBytes } from "@/lib/utils";

function Loading({ what }: { what: string }) {
  return (
    <div className="space-y-2" aria-busy="true">
      <p role="status" className="text-sm text-muted-foreground">
        Loading {what} from B2...
      </p>
      <Skeleton className="h-9 w-full" />
      <Skeleton className="h-9 w-full" />
      <Skeleton className="h-9 w-full" />
    </div>
  );
}

function shortHash(value: string | null | undefined) {
  return value ? `${value.slice(0, 12)}…` : "missing";
}

function when(iso: string | null | undefined) {
  return iso ? formatDate(iso) : "";
}

export function CapturesTable() {
  const { data, isLoading, error, refetch } = useCaptures();
  if (isLoading) return <Loading what="captures" />;
  if (error) return <ErrorState error={error} onRetry={() => refetch()} />;
  if (!data?.length) {
    return (
      <EmptyState
        icon={Film}
        title="No robot captures yet"
        description="Seed the fixture clip with `pnpm fixtures:fetch`, or your own clips with `pnpm data seed-capture`."
      />
    );
  }
  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead>Robot / session</TableHead>
          <TableHead>Clip</TableHead>
          <TableHead className="text-right">Size</TableHead>
          <TableHead>SHA-256</TableHead>
          <TableHead>License</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {data.map((c) => (
          <TableRow key={c.key}>
            <TableCell className="font-mono text-xs">
              {c.robot} / {c.session}
            </TableCell>
            <TableCell>{c.name}</TableCell>
            <TableCell className="text-right tabular-nums">{humanizeBytes(c.size_bytes)}</TableCell>
            <TableCell className="font-mono text-xs" title={c.sha256 ?? undefined}>
              {c.sha256 ? shortHash(c.sha256) : <Badge variant="destructive">missing</Badge>}
            </TableCell>
            <TableCell>{c.license ?? "unknown"}</TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}

export function RunsTable() {
  const { data, isLoading, error, refetch } = useRuns();
  if (isLoading) return <Loading what="runs" />;
  if (error) return <ErrorState error={error} onRetry={() => refetch()} />;
  if (!data?.length) {
    return (
      <EmptyState
        icon={Boxes}
        title="No runs yet"
        description="Start a run to generate synthetic variations of a capture."
      />
    );
  }
  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead>Run</TableHead>
          <TableHead>Status</TableHead>
          <TableHead>Generator</TableHead>
          <TableHead className="text-right">Clips</TableHead>
          <TableHead>Created</TableHead>
          <TableHead>Release</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {data.map((r) => (
          <TableRow key={r.run_id}>
            <TableCell>
              <Link className="font-medium underline-offset-4 hover:underline" href={`/run?id=${r.run_id}`}>
                {r.name}
              </Link>
              <div className="font-mono text-[11px] text-muted-foreground">{r.run_id}</div>
            </TableCell>
            <TableCell>
              <StatusBadge status={r.status} />
            </TableCell>
            <TableCell>{r.generator}</TableCell>
            <TableCell className="text-right tabular-nums">{r.clip_count}</TableCell>
            <TableCell className="text-xs">{when(r.created_at)}</TableCell>
            <TableCell className="font-mono text-xs">{r.released_as ?? ""}</TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}

export function ReleasesTable() {
  const { data, isLoading, error, refetch } = useReleases();
  if (isLoading) return <Loading what="releases" />;
  if (error) return <ErrorState error={error} onRetry={() => refetch()} />;
  if (!data?.length) {
    return (
      <EmptyState
        icon={PackageCheck}
        title="No releases yet"
        description="Publish a complete run from its run page to create v1 of a dataset."
      />
    );
  }
  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead>Release</TableHead>
          <TableHead>State</TableHead>
          <TableHead className="text-right">Objects</TableHead>
          <TableHead>Run</TableHead>
          <TableHead>Published</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {data.map((r) => (
          <TableRow key={r.prefix}>
            <TableCell>
              {r.complete ? (
                <Link
                  className="font-medium underline-offset-4 hover:underline"
                  href={`/release?dataset=${r.dataset}&version=${r.version}`}
                >
                  {r.dataset} v{r.version}
                </Link>
              ) : (
                <span>
                  {r.dataset} v{r.version}
                </span>
              )}
            </TableCell>
            <TableCell>
              {r.complete ? (
                <Badge>Published</Badge>
              ) : (
                <Badge variant="destructive" title="No _SUCCESS.json: the release never finished">
                  Incomplete
                </Badge>
              )}
            </TableCell>
            <TableCell className="text-right tabular-nums">{r.object_count}</TableCell>
            <TableCell className="font-mono text-xs">{r.run_id ?? ""}</TableCell>
            <TableCell className="text-xs">{when(r.created_at)}</TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}
