import "server-only";

import { redirect } from "next/navigation";
import { cache } from "react";

import { ApiError, apiFetch } from "@/lib/api";
import { LOGIN_PATH } from "@/lib/auth/constants";
import { getSessionToken } from "@/lib/auth/session";

export type Admin = {
  id: string;
  email: string;
  is_active: boolean;
  created_at: string;
};

/**
 * Calls the backend as the signed-in admin.
 * Redirects to login when there's no session or the backend rejects the token.
 */
export async function adminFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = await getSessionToken();
  if (!token) redirect(LOGIN_PATH);

  try {
    return await apiFetch<T>(path, { ...init, token });
  } catch (error) {
    // Server Components can't modify cookies, so a route handler clears the stale one.
    if (error instanceof ApiError && error.status === 401) redirect("/admin/session-expired");
    throw error;
  }
}

/** Returns the signed-in admin, verified by the backend. */
export const getCurrentAdmin = cache(() => adminFetch<Admin>("/admin/auth/me"));
