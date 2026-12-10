import "server-only";

import { consoleFetch } from "@/lib/auth/dal";
import type { Provider, ProviderKeyStatus } from "@/lib/types";

export function listProviderKeys(tenantId: string) {
  return consoleFetch<ProviderKeyStatus[]>(`/admin/tenants/${encodeURIComponent(tenantId)}/provider-keys`);
}

export async function configuredProviders(tenantId: string): Promise<Provider[]> {
  return (await listProviderKeys(tenantId)).filter((k) => k.configured).map((k) => k.provider);
}
