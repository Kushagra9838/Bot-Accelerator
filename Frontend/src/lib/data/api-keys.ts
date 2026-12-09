import "server-only";

import { adminFetch } from "@/lib/auth/dal";
import type { ApiKey } from "@/lib/types";

export function listApiKeys(tenantId: string, botId: string) {
  return adminFetch<ApiKey[]>(`/admin/tenants/${encodeURIComponent(tenantId)}/bots/${encodeURIComponent(botId)}/api-keys`);
}
