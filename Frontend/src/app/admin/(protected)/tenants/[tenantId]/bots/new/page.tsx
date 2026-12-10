import type { Metadata } from "next";
import { Suspense } from "react";

import { NewBot } from "@/components/console/bot/bot-pages";
import { EditorSkeleton } from "@/components/console/bot/editor-skeleton";
import { getTenant } from "@/lib/data/tenants";

export const metadata: Metadata = { title: "New bot · BOT Admin" };

type Props = PageProps<"/admin/tenants/[tenantId]/bots/new">;

export default function NewBotPage({ params }: Props) {
  return (
    <Suspense fallback={<EditorSkeleton />}>
      <AdminNewBot params={params} />
    </Suspense>
  );
}

async function AdminNewBot({ params }: Pick<Props, "params">) {
  const { tenantId } = await params;
  const tenant = await getTenant(tenantId);
  const base = `/admin/tenants/${tenantId}`;
  return (
    <NewBot
      tenantId={tenantId}
      paths={{ base, bots: base, keys: `${base}?tab=keys` }}
      crumbs={[
        { label: "Tenants", href: "/admin/tenants" },
        { label: tenant.name, href: base },
      ]}
    />
  );
}
