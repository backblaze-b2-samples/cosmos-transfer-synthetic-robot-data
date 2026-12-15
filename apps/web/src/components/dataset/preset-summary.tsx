import { ShieldCheck } from "lucide-react";

import type { ModelInfo } from "@cosmos-transfer-synthetic-robot-data/shared";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { presetHeading } from "@/lib/run-status";

/** The fixed generation preset and the active generator's code pin, read-only. */
export function PresetSummary({ model }: { model: ModelInfo }) {
  const p = model.preset;
  const rows: [string, string][] = [
    ["Generator", `${model.generator} (${model.generator_reason})`],
    ["Control", `Canny edge, threshold "${p.edge.preset_edge_threshold}" (${p.edge.t_lower}/${p.edge.t_upper}), weight ${p.edge.control_weight}`],
    ["Guidance / steps", `${p.guidance} / ${p.num_steps}`],
    ["Resolution", p.keep_input_resolution ? "input resolution kept" : `${p.resolution}p`],
    ["Code", `${model.code_repo.replace("https://github.com/", "")} @ ${model.code_commit.slice(0, 12)}`],
  ];
  return (
    <Card>
      <CardHeader className="border-b border-border py-4 px-5">
        <CardTitle className="card-title flex items-center gap-2">
          <ShieldCheck className="h-4 w-4" aria-hidden /> {presetHeading(model.generator)}
        </CardTitle>
      </CardHeader>
      <CardContent className="p-5">
        <dl className="grid gap-x-6 gap-y-2 text-sm sm:grid-cols-[max-content_1fr]">
          {rows.map(([k, v]) => (
            <div key={k} className="contents">
              <dt className="text-muted-foreground">{k}</dt>
              <dd className="font-mono text-xs leading-5 break-all">{v}</dd>
            </div>
          ))}
        </dl>
      </CardContent>
    </Card>
  );
}
