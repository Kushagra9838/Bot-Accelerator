import type { Metadata } from "next";

import { PUBLIC_API_URL } from "@/lib/env";
import { Suspense } from "react";

import { listApiKeys } from "@/lib/data/api-keys";
import { getBot } from "@/lib/data/bots";
import { listDocuments } from "@/lib/data/documents";
import { listKnowledgeProfiles } from "@/lib/data/knowledge-profiles";
import { configuredProviders } from "@/lib/data/provider-keys";
import { getTenant } from "@/lib/data/tenants";
import { listTools } from "@/lib/data/tools";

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
  const [tenant, bot, providers, documents, profiles, apiKeys, tools] = await Promise.all([
    getTenant(tenantId),
    getBot(tenantId, botId),
    configuredProviders(tenantId),
    listDocuments(tenantId, botId),
    listKnowledgeProfiles(),
    listApiKeys(tenantId, botId),
    listTools(tenantId, botId),
  ]);
  return (
    <BotEditor key={bot.id} tenant={tenant} bot={bot} configuredProviders={providers} documents={documents}
      profiles={profiles}
      apiKeys={apiKeys}
      tools={tools}
      apiUrl={PUBLIC_API_URL}
    />
  );
}
