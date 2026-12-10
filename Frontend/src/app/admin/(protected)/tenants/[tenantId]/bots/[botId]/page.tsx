import type { Metadata } from "next";
import { Suspense } from "react";

import { EditBot } from "@/components/console/bot/bot-pages";
import { EditorSkeleton } from "@/components/console/bot/editor-skeleton";
import { getTenant } from "@/lib/data/tenants";

export const metadata: Metadata = { title: "Bot · BOT Admin" };

type Props = PageProps<"/admin/tenants/[tenantId]/bots/[botId]">;

export default function BotPage({ params }: Props) {
  return (
    <Suspense fallback={<EditorSkeleton />}>
      <AdminEditBot params={params} />
    </Suspense>
  );
}

async function AdminEditBot({ params }: Pick<Props, "params">) {
  const { tenantId, botId } = await params;
  const tenant = await getTenant(tenantId);
  const base = `/admin/tenants/${tenantId}`;
  return (
    <EditBot
      tenantId={tenantId}
      botId={botId}
      paths={{ base, bots: base, keys: `${base}?tab=keys` }}
      crumbs={[
        { label: "Tenants", href: "/admin/tenants" },
        { label: tenant.name, href: base },
      ]}
    />
  );
}
