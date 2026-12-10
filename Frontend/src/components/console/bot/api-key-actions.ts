"use server";

import { runAction } from "@/lib/actions";
import { consoleFetch } from "@/lib/auth/dal";
import type { ActionResult, CreatedApiKey } from "@/lib/types";

const base = (tenantId: string, botId: string) =>
  `/admin/tenants/${encodeURIComponent(tenantId)}/bots/${encodeURIComponent(botId)}/api-keys`;

/** Returns the new key's plaintext once; it can't be retrieved again. */
export async function createApiKey(tenantId: string, botId: string, name: string): Promise<ActionResult<CreatedApiKey>> {
  return runAction(() =>
    consoleFetch<CreatedApiKey>(base(tenantId, botId), { method: "POST", body: JSON.stringify({ name }) }),
  );
}

export async function revokeApiKey(tenantId: string, botId: string, keyId: string): Promise<ActionResult> {
  return runAction(() => consoleFetch<undefined>(`${base(tenantId, botId)}/${encodeURIComponent(keyId)}`, { method: "DELETE" }));
}
