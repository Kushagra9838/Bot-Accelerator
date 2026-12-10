import type { Metadata } from "next";
import { Suspense } from "react";

import { PageHeader } from "@/components/admin/page-header";
import { TeamPanel } from "@/components/console/team-panel";
import { Skeleton } from "@/components/ui/skeleton";
import { requireTenantUser } from "@/lib/auth/dal";

export const metadata: Metadata = { title: "Team · BOT" };

export default function TeamPage() {
  return (
    <>
      <PageHeader title="Team" description="Who can sign in to manage your bots, and what they can change." />
      <Suspense fallback={<Skeleton className="h-64 rounded-xl" />}>
        <Team />
      </Suspense>
    </>
  );
}

async function Team() {
  const viewer = await requireTenantUser();
  return <TeamPanel tenantId={viewer.tenant_id} />;
}
