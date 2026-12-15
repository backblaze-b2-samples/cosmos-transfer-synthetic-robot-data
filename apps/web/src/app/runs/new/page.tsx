"use client";

import { Suspense } from "react";
import { useSearchParams } from "next/navigation";

import { NewRunForm } from "@/components/dataset/new-run-form";
import { useRun } from "@/lib/queries";

function NewRun() {
  const from = useSearchParams().get("from") ?? undefined;
  const { data: template, isLoading } = useRun(from);
  if (from && isLoading) return <p className="text-sm text-muted-foreground">Loading run settings...</p>;
  return <NewRunForm template={template} />;
}

export default function NewRunPage() {
  return (
    <div className="space-y-8 max-w-3xl">
      <div className="animate-fade-in border-b border-border pb-5">
        <h1 className="page-title">New run</h1>
        <p className="text-sm text-muted-foreground mt-1.5 max-w-prose">
          Pick real captures and describe the variations. Each source clip gets a Canny edge control,
          and every variation becomes one synthetic clip with a full lineage entry.
        </p>
      </div>
      <Suspense>
        <NewRun />
      </Suspense>
    </div>
  );
}
