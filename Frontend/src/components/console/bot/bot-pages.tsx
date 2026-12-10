import type { Crumb } from "@/components/admin/page-header";
import { getViewer } from "@/lib/auth/dal";
import { listApiKeys } from "@/lib/data/api-keys";
import { getBot } from "@/lib/data/bots";
import { listDocuments } from "@/lib/data/documents";
import { listKnowledgeProfiles } from "@/lib/data/knowledge-profiles";
import { configuredProviders } from "@/lib/data/provider-keys";
import { getTenant } from "@/lib/data/tenants";
import { listTools } from "@/lib/data/tools";
import { PUBLIC_API_URL } from "@/lib/env";

import { BotEditor } from "./bot-editor";

/** Where a console keeps a tenant's pages; see BotEditor's `paths`. */
export type ConsolePaths = { base: string; bots: string; keys: string };

async function canEditKeys() {
  const viewer = await getViewer();
  return viewer.kind === "tenant_user" && viewer.role === "owner";
}

/** The bot editor for an existing bot, in either console. */
export async function EditBot({
  tenantId,
  botId,
  paths,
  crumbs,
}: {
  tenantId: string;
  botId: string;
  paths: ConsolePaths;
  crumbs: Crumb[];
}) {
  const [tenant, bot, providers, documents, profiles, apiKeys, tools, editKeys] = await Promise.all([
    getTenant(tenantId),
    getBot(tenantId, botId),
    configuredProviders(tenantId),
    listDocuments(tenantId, botId),
    listKnowledgeProfiles(),
    listApiKeys(tenantId, botId),
    listTools(tenantId, botId),
    canEditKeys(),
  ]);
  return (
    <BotEditor
      key={bot.id}
      tenant={tenant}
      bot={bot}
      configuredProviders={providers}
      documents={documents}
      profiles={profiles}
      apiKeys={apiKeys}
      tools={tools}
      apiUrl={PUBLIC_API_URL}
      paths={paths}
      crumbs={crumbs}
      canEditKeys={editKeys}
    />
  );
}

/** The bot editor for a new bot, in either console. */
export async function NewBot({ tenantId, paths, crumbs }: { tenantId: string; paths: ConsolePaths; crumbs: Crumb[] }) {
  const [tenant, providers, profiles, editKeys] = await Promise.all([
    getTenant(tenantId),
    configuredProviders(tenantId),
    listKnowledgeProfiles(),
    canEditKeys(),
  ]);
  return (
    <BotEditor
      tenant={tenant}
      configuredProviders={providers}
      profiles={profiles}
      paths={paths}
      crumbs={crumbs}
      canEditKeys={editKeys}
    />
  );
}
