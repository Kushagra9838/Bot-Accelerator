import type { Metadata } from "next";
import { Suspense } from "react";

import { PageHeader } from "@/components/admin/page-header";
import { ProviderKeysCard } from "@/components/console/provider-keys-card";
import { Skeleton } from "@/components/ui/skeleton";
import { requireTenantUser } from "@/lib/auth/dal";
import { listProviderKeys } from "@/lib/data/provider-keys";
import { formatDateTime } from "@/lib/format";

export const metadata: Metadata = { title: "Provider keys · BOT" };

export default function KeysPage() {
  return (
    <>
      <PageHeader
        title="Provider keys"
        description="Your bots use your own AI provider accounts. Add a key for each provider your bots use."
      />
      <Suspense fallback={<Skeleton className="h-64 rounded-xl" />}>
        <Keys />
      </Suspense>
    </>
  );
}

async function Keys() {
  const viewer = await requireTenantUser();
  const keys = (await listProviderKeys(viewer.tenant_id)).map((key) => ({
    ...key,
    updatedLabel: key.updated_at ? formatDateTime(key.updated_at) : null,
  }));
  return (
    <ProviderKeysCard
      tenantId={viewer.tenant_id}
      keys={keys}
      canEdit={viewer.role === "owner"}
      readOnlyNote="Only owners can add or change keys. Ask an owner on your team."
    />
  );
}
