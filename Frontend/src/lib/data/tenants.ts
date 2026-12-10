import "server-only";

import { notFound } from "next/navigation";

import { ApiError } from "@/lib/api";
import { consoleFetch } from "@/lib/auth/dal";
import { type ListParams, toQuery } from "@/lib/list-params";
import type { Page, Tenant, TenantStatus } from "@/lib/types";

export function listTenants(params: ListParams<TenantStatus>) {
  return consoleFetch<Page<Tenant>>(`/admin/tenants?${toQuery(params)}`);
}

export async function getTenant(id: string) {
  try {
    return await consoleFetch<Tenant>(`/admin/tenants/${encodeURIComponent(id)}`);
  } catch (error) {
    if (error instanceof ApiError && (error.status === 404 || error.status === 422)) notFound();
    throw error;
  }
}
