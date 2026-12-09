"use server";

import { redirect } from "next/navigation";

import { ApiError, apiFetch } from "@/lib/api";
import { HOME_PATH, LOGIN_PATH } from "@/lib/auth/constants";
import { deleteSession, getSessionToken, setSession } from "@/lib/auth/session";

export type LoginState = { error?: string; email?: string } | undefined;

type TokenResponse = { access_token: string; token_type: string; expires_in: number };

/** Only allow redirects back into the admin area, never to another site. */
function safeNext(value: FormDataEntryValue | null): string {
  const next = typeof value === "string" ? value : "";
  if (next.startsWith(HOME_PATH) && !next.startsWith("//") && !next.startsWith(LOGIN_PATH)) return next;
  return HOME_PATH;
}

export async function login(_prev: LoginState, formData: FormData): Promise<LoginState> {
  const email = String(formData.get("email") ?? "").trim();
  const password = String(formData.get("password") ?? "");
  if (!email || !password) return { error: "Enter your email and password.", email };

  let token: TokenResponse;
  try {
    token = await apiFetch<TokenResponse>("/admin/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) return { error: "Invalid email or password.", email };
    if (error instanceof ApiError && error.status === 422) return { error: "Enter a valid email address.", email };
    console.error("Login request failed", error);
    return { error: "Couldn't reach the server. Please try again.", email };
  }

  await setSession(token.access_token, token.expires_in);
  redirect(safeNext(formData.get("next")));
}

export async function logout() {
  const token = await getSessionToken();
  if (token) {
    try {
      // Revoke the token server-side so it can't be reused even if it leaked.
      await apiFetch<void>("/admin/auth/logout", { method: "POST", token });
    } catch (error) {
      // 401 means it's already invalid. Anything else shouldn't block signing out locally.
      if (!(error instanceof ApiError && error.status === 401)) console.error("Logout request failed", error);
    }
  }
  await deleteSession();
  redirect(LOGIN_PATH);
}
