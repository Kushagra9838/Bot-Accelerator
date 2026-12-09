"use server";

import { revalidatePath } from "next/cache";

import { runAction } from "@/lib/actions";
import { adminFetch } from "@/lib/auth/dal";
import type { ActionResult, Provider, ProviderKeyStatus } from "@/lib/types";

const url = (tenantId: string, provider: Provider) =>
  `/admin/tenants/${encodeURIComponent(tenantId)}/provider-keys/${encodeURIComponent(provider)}`;

/** Stores the key encrypted on the backend. The key is passed straight through and never logged or returned. */
export async function setProviderKey(
  tenantId: string,
  provider: Provider,
  apiKey: string,
): Promise<ActionResult<ProviderKeyStatus>> {
  const result = await runAction(() =>
    adminFetch<ProviderKeyStatus>(url(tenantId, provider), { method: "PUT", body: JSON.stringify({ api_key: apiKey }) }),
  );
  if (result.ok) revalidatePath("/admin", "layout");
  return result;
}

export async function removeProviderKey(
  tenantId: string,
  provider: Provider,
): Promise<ActionResult<{ deactivated_bots: number }>> {
  const result = await runAction(() =>
    adminFetch<{ deactivated_bots: number }>(url(tenantId, provider), { method: "DELETE" }),
  );
  if (result.ok) revalidatePath("/admin", "layout");
  return result;
}
