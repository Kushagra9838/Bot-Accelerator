import "server-only";

import { consoleFetch } from "@/lib/auth/dal";
import type { ActivityEvent, Invite, PlatformStats, TenantUser } from "@/lib/types";

const base = (tenantId: string) => `/admin/tenants/${encodeURIComponent(tenantId)}`;

export function listUsers(tenantId: string) {
  return consoleFetch<TenantUser[]>(`${base(tenantId)}/users`);
}

/** Open invites. Only the super admin and the tenant's owners may list them. */
export function listInvites(tenantId: string) {
  return consoleFetch<Invite[]>(`${base(tenantId)}/invites`);
}

export function listActivity(tenantId: string, limit = 50) {
  return consoleFetch<ActivityEvent[]>(`${base(tenantId)}/activity?limit=${limit}`);
}

export function getTenantStats(tenantId: string, days = 14) {
  return consoleFetch<PlatformStats>(`${base(tenantId)}/stats?days=${days}`);
}
