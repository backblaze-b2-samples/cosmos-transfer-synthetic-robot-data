"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Copy, PackagePlus, Trash2 } from "lucide-react";
import { toast } from "sonner";

import type { RunRecord } from "@cosmos-transfer-synthetic-robot-data/shared";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { datasetNameError, defaultDatasetName } from "@/lib/dataset-name";
import { loadDatasetPreferences } from "@/lib/dataset-preferences";
import { useDeleteRun, usePublishRelease } from "@/lib/queries";
import { isActiveStatus } from "@/lib/run-status";

function PublishDialog({ run }: { run: RunRecord }) {
  const router = useRouter();
  const publish = usePublishRelease();
  const [open, setOpen] = useState(false);
  const [dataset, setDataset] = useState("");
  const nameError = datasetNameError(dataset);

  const onOpenChange = (next: boolean) => {
    if (next) setDataset(defaultDatasetName(loadDatasetPreferences().defaultDataset, run));
    setOpen(next);
  };
  const onPublish = () =>
    publish.mutate(
      { dataset, runId: run.run_id },
      {
        onSuccess: (rel) => {
          toast.success(`Published ${rel.dataset} v${rel.version}`);
          router.push(`/release?dataset=${rel.dataset}&version=${rel.version}`);
        },
        onError: (error) => toast.error("Publish refused", { description: error.message }),
      },
    );

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogTrigger asChild>
        <Button size="sm">
          <PackagePlus className="h-3.5 w-3.5" aria-hidden /> Publish release
        </Button>
      </DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Publish as a dataset release</DialogTitle>
          <DialogDescription>
            The next version number is assigned automatically; a release cannot be changed later.
          </DialogDescription>
        </DialogHeader>
        <div className="space-y-2">
          <Label htmlFor="dataset">Dataset</Label>
          <Input
            id="dataset"
            value={dataset}
            placeholder="robot-fabric-synthetic"
            onChange={(e) => setDataset(e.target.value)}
            aria-invalid={!!nameError}
            aria-describedby={nameError ? "dataset-hint dataset-error" : "dataset-hint"}
          />
          <p id="dataset-hint" className="text-xs text-muted-foreground">
            Lowercase letters, digits and hyphens. Starts from the Settings default, else
            robot-session-synthetic.
          </p>
          {nameError && (
            <p id="dataset-error" role="alert" className="text-xs text-destructive">
              {nameError} Publish stays disabled until the name is valid.
            </p>
          )}
        </div>
        <DialogFooter>
          <Button disabled={!!nameError || publish.isPending} onClick={onPublish}>
            {publish.isPending ? "Publishing..." : "Publish"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

function DeleteRunButton({ run }: { run: RunRecord }) {
  const router = useRouter();
  const remove = useDeleteRun();
  const onConfirm = () =>
    remove.mutate(run.run_id, {
      onSuccess: () => {
        toast.success("Run deleted");
        router.push("/");
      },
      onError: (error) => toast.error("Delete refused", { description: error.message }),
    });
  return (
    <AlertDialog>
      <AlertDialogTrigger asChild>
        <Button size="sm" variant="outline">
          <Trash2 className="h-3.5 w-3.5" aria-hidden /> Delete
        </Button>
      </AlertDialogTrigger>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>Delete this run?</AlertDialogTitle>
          <AlertDialogDescription>
            Deletes every object under its <code>synthetic/{run.run_id}/</code> prefix: controls,
            clips, manifest and log. Captures are not touched.
          </AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel>Cancel</AlertDialogCancel>
          <AlertDialogAction onClick={onConfirm}>Delete run</AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}

/** Publish, delete and "use these settings"; each shown only when allowed. */
export function RunActions({ run }: { run: RunRecord }) {
  const finished = !isActiveStatus(run.status);
  return (
    <div className="flex flex-wrap gap-2">
      <Button asChild size="sm" variant="outline">
        <Link href={`/runs/new?from=${run.run_id}`}>
          <Copy className="h-3.5 w-3.5" aria-hidden /> Use these settings
        </Link>
      </Button>
      {run.status === "complete" && !run.released_as && <PublishDialog run={run} />}
      {finished && !run.released_as && <DeleteRunButton run={run} />}
    </div>
  );
}
