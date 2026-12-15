import { Loader2 } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { isActiveStatus, statusLabel, statusVariant, type RunStatus } from "@/lib/run-status";

export function StatusBadge({ status }: { status: RunStatus }) {
  return (
    <Badge variant={statusVariant(status)} className="gap-1">
      {isActiveStatus(status) && <Loader2 aria-hidden className="h-3 w-3 animate-spin" />}
      {statusLabel(status)}
    </Badge>
  );
}
