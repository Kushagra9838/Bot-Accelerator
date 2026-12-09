"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";

import { runAction } from "@/lib/actions";
import { adminFetch } from "@/lib/auth/dal";
import type { ActionResult, Tenant, TenantInput, TenantStatus } from "@/lib/types";

const url = (id: string) => `/admin/tenants/${encodeURIComponent(id)}`;

function withSlugConflict(result: ActionResult<Tenant>): ActionResult<Tenant> {
  // The backend reports a taken slug as 409; show it on the slug field.
  if (!result.ok && result.error.includes("already in use")) {
    return { ...result, fieldErrors: { ...result.fieldErrors, slug: result.error } };
  }
  return result;
}

export async function createTenant(input: TenantInput): Promise<ActionResult<Tenant>> {
  const result = await runAction(() =>
    adminFetch<Tenant>("/admin/tenants", { method: "POST", body: JSON.stringify(input) }),
  );
  if (result.ok) revalidatePath("/admin", "layout");
  return withSlugConflict(result);
}

export async function updateTenant(id: string, input: Partial<TenantInput>): Promise<ActionResult<Tenant>> {
  const result = await runAction(() => adminFetch<Tenant>(url(id), { method: "PATCH", body: JSON.stringify(input) }));
  if (result.ok) revalidatePath("/admin", "layout");
  return withSlugConflict(result);
}

export async function setTenantStatus(id: string, status: TenantStatus) {
  return updateTenant(id, { status });
}

/** Deletes the tenant (and its bots). Pass `redirectTo` when called from a page that will no longer exist. */
export async function deleteTenant(id: string, redirectTo?: string): Promise<ActionResult> {
  const result = await runAction(() => adminFetch<undefined>(url(id), { method: "DELETE" }));
  if (!result.ok) return result;
  revalidatePath("/admin", "layout");
  if (redirectTo) redirect(redirectTo);
  return result;
}
