import type { Metadata } from "next";
import { Suspense } from "react";

import { EditBot } from "@/components/console/bot/bot-pages";
import { EditorSkeleton } from "@/components/console/bot/editor-skeleton";
import { requireTenantUser } from "@/lib/auth/dal";

import { TENANT_PATHS } from "../paths";

export const metadata: Metadata = { title: "Bot · BOT" };

type Props = PageProps<"/dashboard/bots/[botId]">;

export default function BotPage({ params }: Props) {
  return (
    <Suspense fallback={<EditorSkeleton />}>
      <TenantEditBot params={params} />
    </Suspense>
  );
}

async function TenantEditBot({ params }: Pick<Props, "params">) {
  const [viewer, { botId }] = await Promise.all([requireTenantUser(), params]);
  return (
    <EditBot
      tenantId={viewer.tenant_id}
      botId={botId}
      paths={TENANT_PATHS}
      crumbs={[{ label: "Bots", href: "/dashboard/bots" }]}
    />
  );
}
