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
 * Returns the signed-in admin, verified by the backend.
 * Redirects to login when there's no session or the token is no longer valid.
 */
export const getCurrentAdmin = cache(async (): Promise<Admin> => {
  const token = await getSessionToken();
  if (!token) redirect(LOGIN_PATH);

  try {
    return await apiFetch<Admin>("/admin/auth/me", { token });
  } catch (error) {
    // Server Components can't modify cookies, so a route handler clears the stale one.
    if (error instanceof ApiError && error.status === 401) redirect("/admin/session-expired");
    throw error;
  }
});
