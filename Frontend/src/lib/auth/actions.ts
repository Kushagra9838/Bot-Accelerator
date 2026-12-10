"use server";

import { redirect } from "next/navigation";

import { ApiError, apiFetch } from "@/lib/api";
import {
  ADMIN_HOME_PATH,
  ADMIN_LOGIN_PATH,
  loginPathFor,
  TENANT_HOME_PATH,
  TENANT_LOGIN_PATH,
  tokenKind,
} from "@/lib/auth/constants";
import { deleteSession, getSessionToken, setSession } from "@/lib/auth/session";

export type LoginState = { error?: string; email?: string } | undefined;

type TokenResponse = { access_token: string; token_type: string; expires_in: number };

/** Only allow redirects back into the same console, never to another site. */
function safeNext(value: FormDataEntryValue | null, home: string, login: string): string {
  const next = typeof value === "string" ? value : "";
  if (next.startsWith(home) && !next.startsWith("//") && !next.startsWith(login)) return next;
  return home;
}

async function signIn(
  endpoint: string,
  home: string,
  login: string,
  formData: FormData,
): Promise<LoginState> {
  const email = String(formData.get("email") ?? "").trim();
  const password = String(formData.get("password") ?? "");
  if (!email || !password) return { error: "Enter your email and password.", email };

  let token: TokenResponse;
  try {
    token = await apiFetch<TokenResponse>(endpoint, { method: "POST", body: JSON.stringify({ email, password }) });
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) return { error: "Invalid email or password.", email };
    if (error instanceof ApiError && (error.status === 403 || error.status === 429)) {
      return { error: error.detail, email }; // suspended account, or too many attempts
    }
    if (error instanceof ApiError && error.status === 422) return { error: "Enter a valid email address.", email };
    console.error("Login request failed", error);
    return { error: "Couldn't reach the server. Please try again.", email };
  }

  await setSession(token.access_token, token.expires_in);
  redirect(safeNext(formData.get("next"), home, login));
}

/** Super admin sign-in (/admin/login). */
export async function adminLogin(_prev: LoginState, formData: FormData): Promise<LoginState> {
  return signIn("/admin/auth/login", ADMIN_HOME_PATH, ADMIN_LOGIN_PATH, formData);
}

/** Tenant user sign-in (/login). */
export async function tenantLogin(_prev: LoginState, formData: FormData): Promise<LoginState> {
  return signIn("/tenant/auth/login", TENANT_HOME_PATH, TENANT_LOGIN_PATH, formData);
}

export type InviteState = { error?: string; fieldErrors?: Record<string, string>; name?: string } | undefined;

/** Creates the invited account with the chosen password, then signs in to the tenant console. */
export async function acceptInvite(token: string, _prev: InviteState, formData: FormData): Promise<InviteState> {
  const name = String(formData.get("name") ?? "").trim();
  const password = String(formData.get("password") ?? "");
  const confirm = String(formData.get("confirm") ?? "");
  if (!name) return { fieldErrors: { name: "Enter your name." }, name };
  if (password.length < 8) return { fieldErrors: { password: "Use at least 8 characters." }, name };
  if (password !== confirm) return { fieldErrors: { confirm: "The passwords don't match." }, name };

  let session: TokenResponse;
  try {
    session = await apiFetch<TokenResponse>(`/invites/${encodeURIComponent(token)}/accept`, {
      method: "POST",
      body: JSON.stringify({ name, password }),
    });
  } catch (error) {
    if (error instanceof ApiError && [404, 409, 429].includes(error.status)) return { error: error.detail, name };
    console.error("Accepting invite failed", error);
    return { error: "Couldn't reach the server. Please try again.", name };
  }
  await setSession(session.access_token, session.expires_in);
  redirect(TENANT_HOME_PATH);
}

export async function logout() {
  const token = await getSessionToken();
  const kind = tokenKind(token);
  if (token) {
    try {
      // Revoke the token server-side so it can't be reused even if it leaked.
      await apiFetch<void>("/auth/logout", { method: "POST", token });
    } catch (error) {
      // 401 means it's already invalid. Anything else shouldn't block signing out locally.
      if (!(error instanceof ApiError && error.status === 401)) console.error("Logout request failed", error);
    }
  }
  await deleteSession();
  redirect(loginPathFor(kind));
}

export type PasswordState = { error?: string; fieldErrors?: Record<string, string>; done?: boolean } | undefined;

/** Changes the signed-in user's password. Other sessions are signed out; this one gets a fresh token. */
export async function changePassword(_prev: PasswordState, formData: FormData): Promise<PasswordState> {
  const current = String(formData.get("current") ?? "");
  const next = String(formData.get("next") ?? "");
  const confirm = String(formData.get("confirm") ?? "");
  if (!current) return { fieldErrors: { current: "Enter your current password." } };
  if (next.length < 8) return { fieldErrors: { next: "Use at least 8 characters." } };
  if (next !== confirm) return { fieldErrors: { confirm: "The passwords don't match." } };

  const token = await getSessionToken();
  try {
    const session = await apiFetch<TokenResponse>("/auth/change-password", {
      method: "POST",
      token,
      body: JSON.stringify({ current_password: current, new_password: next }),
    });
    await setSession(session.access_token, session.expires_in);
  } catch (error) {
    if (error instanceof ApiError && error.status === 400) return { fieldErrors: { current: error.detail } };
    if (error instanceof ApiError && error.status === 401) redirect("/session-expired");
    console.error("Changing password failed", error);
    return { error: "Couldn't change your password. Please try again." };
  }
  return { done: true };
}
