import "server-only";

import { consoleFetch } from "@/lib/auth/dal";
import type { BotDocument } from "@/lib/types";

export const documentsPath = (tenantId: string, botId: string) =>
  `/admin/tenants/${encodeURIComponent(tenantId)}/bots/${encodeURIComponent(botId)}/documents`;

export function listDocuments(tenantId: string, botId: string) {
  return consoleFetch<BotDocument[]>(documentsPath(tenantId, botId));
}
