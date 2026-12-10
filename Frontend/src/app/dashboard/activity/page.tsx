import type { Metadata } from "next";
import { Suspense } from "react";

import { PageHeader } from "@/components/admin/page-header";
import { ActivityPanel } from "@/components/console/activity-panel";
import { Skeleton } from "@/components/ui/skeleton";
import { requireTenantUser } from "@/lib/auth/dal";

export const metadata: Metadata = { title: "Activity · BOT" };

export default function ActivityPage() {
  return (
    <>
      <PageHeader title="Activity" description="Every change to your bots, keys and team, and who made it." />
      <Suspense fallback={<Skeleton className="h-64 rounded-xl" />}>
        <Activity />
      </Suspense>
    </>
  );
}

async function Activity() {
  const viewer = await requireTenantUser();
  return <ActivityPanel tenantId={viewer.tenant_id} basePath="/dashboard" />;
}
