import { FileBrowser } from "@/components/files/file-browser";

export default function FilesPage() {
  return (
    <div className="space-y-8">
      <div className="animate-fade-in flex flex-wrap items-start justify-between gap-4 border-b border-border pb-5">
        <div className="min-w-0">
          <h1 className="page-title">Bucket explorer</h1>
          <p className="mt-1.5 max-w-prose text-sm text-muted-foreground">
            Every object in the bucket, most recent first. Click a file to
            preview it. Objects under a run or a release are protected from
            deletion here: delete a run from the Dataset library, and releases
            never change.
          </p>
        </div>
      </div>
      <div className="animate-fade-in-up stagger-2">
        <FileBrowser />
      </div>
    </div>
  );
}
