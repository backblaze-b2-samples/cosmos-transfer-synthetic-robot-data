"use client";

import { Skeleton } from "@/components/ui/skeleton";
import { usePreviewUrl } from "@/lib/queries";

/**
 * Inline player for an object in B2. The API presigns a short-lived GET with an
 * inline disposition, so the bucket stays private and nothing is proxied.
 */
export function StoredVideo({ objectKey, label }: { objectKey: string; label: string }) {
  const { data, isLoading, isError } = usePreviewUrl(objectKey, true);
  return (
    <figure className="space-y-1.5">
      <figcaption className="text-xs font-medium text-muted-foreground">{label}</figcaption>
      {isLoading && <Skeleton className="aspect-video w-full rounded-md" />}
      {isError && (
        <p className="rounded-md border border-border p-3 text-xs text-muted-foreground">
          Could not sign a playback URL for <code>{objectKey}</code>.
        </p>
      )}
      {data && (
        <video
          key={data.url}
          src={data.url}
          controls
          loop
          muted
          playsInline
          preload="metadata"
          aria-label={label}
          className="aspect-video w-full rounded-md border border-border bg-black object-contain"
        />
      )}
    </figure>
  );
}
