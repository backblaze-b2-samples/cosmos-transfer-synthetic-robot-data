import Link from "next/link";
import { Plus } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { CapturesTable, ReleasesTable, RunsTable } from "@/components/dataset/library-tables";

export default function DatasetLibraryPage() {
  return (
    <div className="space-y-8">
      <div className="animate-fade-in border-b border-border pb-5 flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="page-title">Dataset library</h1>
          <p className="text-sm text-muted-foreground mt-1.5 max-w-prose">
            Real robot captures, the synthetic runs generated from them, and the immutable
            releases published to Backblaze B2. Every clip traces back to its capture.
          </p>
        </div>
        <Button asChild size="sm" className="h-8">
          <Link href="/runs/new">
            <Plus className="h-3.5 w-3.5" aria-hidden />
            New run
          </Link>
        </Button>
      </div>
      <Tabs defaultValue="runs" className="animate-fade-in-up stagger-2">
        <TabsList>
          <TabsTrigger value="captures">Captures</TabsTrigger>
          <TabsTrigger value="runs">Runs</TabsTrigger>
          <TabsTrigger value="releases">Releases</TabsTrigger>
        </TabsList>
        <Card className="mt-3">
          <CardContent className="p-4">
            <TabsContent value="captures">
              <CapturesTable />
            </TabsContent>
            <TabsContent value="runs">
              <RunsTable />
            </TabsContent>
            <TabsContent value="releases">
              <ReleasesTable />
            </TabsContent>
          </CardContent>
        </Card>
      </Tabs>
    </div>
  );
}
