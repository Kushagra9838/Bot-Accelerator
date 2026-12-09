import "server-only";

import { notFound } from "next/navigation";

import { ApiError } from "@/lib/api";
import { adminFetch } from "@/lib/auth/dal";
import { type ListParams, toQuery } from "@/lib/list-params";
import type { Page, Tenant, TenantStatus } from "@/lib/types";

export function listTenants(params: ListParams<TenantStatus>) {
  return adminFetch<Page<Tenant>>(`/admin/tenants?${toQuery(params)}`);
}

/** Total count only (limit=1), for dashboard stats. */
export async function countTenants(status?: TenantStatus) {
  const query = new URLSearchParams({ limit: "1" });
  if (status) query.set("status", status);
  return (await adminFetch<Page<Tenant>>(`/admin/tenants?${query}`)).total;
}

export async function getTenant(id: string) {
  try {
    return await adminFetch<Tenant>(`/admin/tenants/${encodeURIComponent(id)}`);
  } catch (error) {
    if (error instanceof ApiError && (error.status === 404 || error.status === 422)) notFound();
    throw error;
  }
}
