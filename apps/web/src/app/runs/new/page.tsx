"use client";

import { Suspense } from "react";
import { useSearchParams } from "next/navigation";

import { NewRunForm } from "@/components/dataset/new-run-form";
import { useModelInfo, useRun } from "@/lib/queries";

function NewRun() {
  const from = useSearchParams().get("from") ?? undefined;
  const { data: template, isLoading } = useRun(from);
  // The form's default seed is the API preset's, so wait for it once.
  const { data: model, isLoading: modelLoading } = useModelInfo();
  if ((from && isLoading) || modelLoading) {
    return <p className="text-sm text-muted-foreground">Loading run settings...</p>;
  }
  return <NewRunForm template={template} defaultSeed={model?.preset.default_seed} />;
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
