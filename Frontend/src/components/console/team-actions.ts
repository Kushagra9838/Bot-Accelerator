"use server";

import { revalidateConsole, runAction } from "@/lib/actions";
import { consoleFetch } from "@/lib/auth/dal";
import type { ActionResult, CreatedInvite, TenantRole, TenantUser } from "@/lib/types";

const base = (tenantId: string) => `/admin/tenants/${encodeURIComponent(tenantId)}`;

export async function createInvite(
  tenantId: string,
  email: string,
  role: TenantRole,
): Promise<ActionResult<CreatedInvite>> {
  const result = await runAction(() =>
    consoleFetch<CreatedInvite>(`${base(tenantId)}/invites`, { method: "POST", body: JSON.stringify({ email, role }) }),
  );
  if (result.ok) revalidateConsole();
  return result;
}

export async function revokeInvite(tenantId: string, inviteId: string): Promise<ActionResult> {
  const result = await runAction(() =>
    consoleFetch<undefined>(`${base(tenantId)}/invites/${encodeURIComponent(inviteId)}`, { method: "DELETE" }),
  );
  if (result.ok) revalidateConsole();
  return result;
}

export async function updateUser(
  tenantId: string,
  userId: string,
  change: { role?: TenantRole; is_active?: boolean },
): Promise<ActionResult<TenantUser>> {
  const result = await runAction(() =>
    consoleFetch<TenantUser>(`${base(tenantId)}/users/${encodeURIComponent(userId)}`, {
      method: "PATCH",
      body: JSON.stringify(change),
    }),
  );
  if (result.ok) revalidateConsole();
  return result;
}

export async function removeUser(tenantId: string, userId: string): Promise<ActionResult> {
  const result = await runAction(() =>
    consoleFetch<undefined>(`${base(tenantId)}/users/${encodeURIComponent(userId)}`, { method: "DELETE" }),
  );
  if (result.ok) revalidateConsole();
  return result;
}
