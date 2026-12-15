"use client";

import { Suspense } from "react";
import { useSearchParams } from "next/navigation";

import { EmptyState } from "@/components/ui/empty-state";
import { RunDetail } from "@/components/dataset/run-detail";

function RunFromQuery() {
  const id = useSearchParams().get("id");
  if (!id) return <EmptyState title="No run selected" description="Open a run from the Dataset library." />;
  return <RunDetail runId={id} />;
}

export default function RunPage() {
  return (
    <Suspense>
      <RunFromQuery />
    </Suspense>
  );
}
