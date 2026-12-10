// Shared by proxy.ts and server code, so it must not import server-only modules.

/** One session cookie for both kinds of console user; the token says which kind it is. */
export const SESSION_COOKIE = "bot_session";

/** The platform's super admin: manages tenants. */
export const ADMIN_LOGIN_PATH = "/admin/login";
export const ADMIN_HOME_PATH = "/admin";

/** Tenant users: manage their own tenant's bots. */
export const TENANT_LOGIN_PATH = "/login";
export const TENANT_HOME_PATH = "/dashboard";

export type ViewerKind = "admin" | "tenant_user";

/** The kind of account a session token belongs to, read from its payload without verifying it.
 * Only for choosing where to send someone (which sign-in page); the backend verifies every request. */
export function tokenKind(token: string | undefined): ViewerKind | null {
  try {
    const payload = JSON.parse(atob(token!.split(".")[1].replace(/-/g, "+").replace(/_/g, "/")));
    return payload.type === "admin" ? "admin" : payload.type === "tenant" ? "tenant_user" : null;
  } catch {
    return null;
  }
}

export const loginPathFor = (kind: ViewerKind | null) => (kind === "admin" ? ADMIN_LOGIN_PATH : TENANT_LOGIN_PATH);
export const homePathFor = (kind: ViewerKind | null) => (kind === "admin" ? ADMIN_HOME_PATH : TENANT_HOME_PATH);
