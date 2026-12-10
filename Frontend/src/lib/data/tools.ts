import "server-only";

import { consoleFetch } from "@/lib/auth/dal";
import type { BotTool } from "@/lib/types";

export function listTools(tenantId: string, botId: string) {
  return consoleFetch<BotTool[]>(`/admin/tenants/${encodeURIComponent(tenantId)}/bots/${encodeURIComponent(botId)}/tools`);
}
