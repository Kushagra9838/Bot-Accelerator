import "server-only";

import { adminFetch } from "@/lib/auth/dal";
import type { BotTool } from "@/lib/types";

export function listTools(tenantId: string, botId: string) {
  return adminFetch<BotTool[]>(`/admin/tenants/${encodeURIComponent(tenantId)}/bots/${encodeURIComponent(botId)}/tools`);
}
