import "server-only";

import { redirect } from "next/navigation";
import { cache } from "react";

import { ApiError, apiFetch } from "@/lib/api";
import { ADMIN_HOME_PATH, TENANT_HOME_PATH, TENANT_LOGIN_PATH } from "@/lib/auth/constants";
import { getSessionToken } from "@/lib/auth/session";
import type { TenantRole } from "@/lib/types";

/** Whoever is signed in to the console: the super admin, or a user of one tenant. */
export type Viewer =
  | { kind: "admin"; id: string; email: string; name: null; tenant_id: null; tenant_name: null; role: null }
  | {
      kind: "tenant_user";
      id: string;
      email: string;
      name: string;
      tenant_id: string;
      tenant_name: string;
      role: TenantRole;
    };

/**
 * Calls the backend as the signed-in console user (super admin or tenant user).
 * Redirects to sign in when there's no session or the backend rejects the token.
 */
export async function consoleFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = await getSessionToken();
  if (!token) redirect(TENANT_LOGIN_PATH);

  try {
    return await apiFetch<T>(path, { ...init, token });
  } catch (error) {
    // Server Components can't modify cookies, so a route handler clears the stale one.
    if (error instanceof ApiError && error.status === 401) redirect("/session-expired");
    // A suspended tenant: same, with a reason the sign-in page explains.
    if (error instanceof ApiError && error.status === 403 && error.detail.includes("suspended")) {
      redirect("/session-expired?reason=suspended");
    }
    throw error;
  }
}

/** The signed-in console user, verified by the backend. */
export const getViewer = cache(() => consoleFetch<Viewer>("/auth/me"));

/** For super-admin pages: tenant users are sent to their own console. */
export async function requireAdmin() {
  const viewer = await getViewer();
  if (viewer.kind !== "admin") redirect(TENANT_HOME_PATH);
  return viewer;
}

/** For tenant-console pages: the super admin is sent to the admin console. */
export async function requireTenantUser() {
  const viewer = await getViewer();
  if (viewer.kind !== "tenant_user") redirect(ADMIN_HOME_PATH);
  return viewer;
}
