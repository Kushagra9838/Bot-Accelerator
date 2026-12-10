import type { Metadata } from "next";
import { Suspense } from "react";

import { PageHeader } from "@/components/admin/page-header";
import { BotsSection } from "@/components/console/bots-section";
import { Skeleton } from "@/components/ui/skeleton";
import { requireTenantUser } from "@/lib/auth/dal";

export const metadata: Metadata = { title: "Bots · BOT" };

export default function BotsPage({ searchParams }: PageProps<"/dashboard/bots">) {
  return (
    <>
      <PageHeader title="Bots" description="Your chatbots: their model, knowledge, tools and website widget." />
      <Suspense fallback={<Skeleton className="h-72 rounded-xl" />}>
        <Bots searchParams={searchParams} />
      </Suspense>
    </>
  );
}

async function Bots({ searchParams }: Pick<PageProps<"/dashboard/bots">, "searchParams">) {
  const viewer = await requireTenantUser();
  return (
    <BotsSection
      tenantId={viewer.tenant_id}
      searchParams={await searchParams}
      paths={{ base: "/dashboard", listPath: "/dashboard/bots" }}
    />
  );
}
