"use client";

import { Suspense } from "react";
import { useSearchParams } from "next/navigation";

import { EmptyState } from "@/components/ui/empty-state";
import { ReleaseDetail } from "@/components/dataset/release-detail";

function ReleaseFromQuery() {
  const params = useSearchParams();
  const dataset = params.get("dataset");
  const version = Number(params.get("version"));
  if (!dataset || !Number.isInteger(version) || version < 1) {
    return <EmptyState title="No release selected" description="Open a release from the Dataset library." />;
  }
  return <ReleaseDetail dataset={dataset} version={version} />;
}

export default function ReleasePage() {
  return (
    <Suspense>
      <ReleaseFromQuery />
    </Suspense>
  );
}
