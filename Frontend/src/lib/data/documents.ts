import "server-only";

import { adminFetch } from "@/lib/auth/dal";
import type { BotDocument } from "@/lib/types";

export const documentsPath = (tenantId: string, botId: string) =>
  `/admin/tenants/${encodeURIComponent(tenantId)}/bots/${encodeURIComponent(botId)}/documents`;

export function listDocuments(tenantId: string, botId: string) {
  return adminFetch<BotDocument[]>(documentsPath(tenantId, botId));
}
