// Shared by proxy.ts and server code, so it must not import server-only modules.

/** One session cookie for both kinds of console user; the token says which kind it is. */
export const SESSION_COOKIE = "bot_session";

/** The platform's super admin: manages tenants. */
export const ADMIN_HOME_PATH = "/admin";
/** The file route that renders the admin sign-in form. Only reachable through ADMIN_LOGIN_PATH. */
export const ADMIN_LOGIN_ROUTE = "/admin/login";

const RESERVED = ["/admin", "/dashboard", "/login", "/invite", "/session-expired", "/_next", "/api"];

/**
 * The admin sign-in's public URL. Set ADMIN_LOGIN_PATH to a hard-to-guess path in production
 * (e.g. /ops-7f3k2m/login): /admin/login then returns 404, and so does /admin without a session,
 * so the admin console isn't discoverable. This hides the page; the backend's rate-limited login
 * and a strong password are what protect it.
 */
export const ADMIN_LOGIN_PATH = (() => {
  const path = (process.env.ADMIN_LOGIN_PATH ?? "").trim().replace(/\/+$/, "");
  if (!path) return ADMIN_LOGIN_ROUTE;
  if (!/^(\/[A-Za-z0-9._~-]+)+$/.test(path) || RESERVED.some((r) => path === r || path.startsWith(`${r}/`))) {
    throw new Error(`ADMIN_LOGIN_PATH must be a path like /ops-7f3k2m/login, outside ${RESERVED.join(", ")}`);
  }
  return path;
})();

/** Whether the admin sign-in has been moved off the default, guessable URL. */
export const ADMIN_LOGIN_HIDDEN = ADMIN_LOGIN_PATH !== ADMIN_LOGIN_ROUTE;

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
