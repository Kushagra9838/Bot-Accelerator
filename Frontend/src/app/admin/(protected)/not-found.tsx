import Link from "next/link";

import { Button } from "@/components/ui/button";

export default function NotFound() {
  return (
    <div className="flex flex-col items-start gap-3 py-12">
      <h1 className="text-2xl font-semibold tracking-tight">Not found</h1>
      <p className="text-sm text-muted-foreground">This tenant or bot doesn&apos;t exist, or it was deleted.</p>
      <Button variant="outline" render={<Link href="/admin/tenants" />}>
        Back to tenants
      </Button>
    </div>
  );
}
