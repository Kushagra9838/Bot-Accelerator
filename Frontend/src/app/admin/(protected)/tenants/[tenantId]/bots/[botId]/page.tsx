import type { Metadata } from "next";
import { Suspense } from "react";

import { getBot } from "@/lib/data/bots";
import { configuredProviders } from "@/lib/data/provider-keys";
import { getTenant } from "@/lib/data/tenants";

import { BotEditor } from "../bot-editor";
import { EditorSkeleton } from "../editor-skeleton";

export const metadata: Metadata = { title: "Bot · BOT Admin" };

type Props = PageProps<"/admin/tenants/[tenantId]/bots/[botId]">;

export default function BotPage({ params }: Props) {
  return (
    <Suspense fallback={<EditorSkeleton />}>
      <EditBot params={params} />
    </Suspense>
  );
}

async function EditBot({ params }: Pick<Props, "params">) {
  const { tenantId, botId } = await params;
  const [tenant, bot, providers] = await Promise.all([
    getTenant(tenantId),
    getBot(tenantId, botId),
    configuredProviders(tenantId),
  ]);
  return <BotEditor key={bot.id} tenant={tenant} bot={bot} configuredProviders={providers} />;
}
