import "server-only";

import { consoleFetch } from "@/lib/auth/dal";
import type { ApiKey } from "@/lib/types";

export function listApiKeys(tenantId: string, botId: string) {
  return consoleFetch<ApiKey[]>(`/admin/tenants/${encodeURIComponent(tenantId)}/bots/${encodeURIComponent(botId)}/api-keys`);
}
