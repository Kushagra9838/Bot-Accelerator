import { NextResponse, type NextRequest } from "next/server";

import {
  ADMIN_HOME_PATH,
  ADMIN_LOGIN_HIDDEN,
  ADMIN_LOGIN_PATH,
  ADMIN_LOGIN_ROUTE,
  SESSION_COOKIE,
  TENANT_HOME_PATH,
  TENANT_LOGIN_PATH,
} from "@/lib/auth/constants";

/** Renders the normal 404 page, as if nothing were there. */
const notFound = (request: NextRequest) => NextResponse.rewrite(new URL("/__not-found", request.url));

const inArea = (pathname: string, home: string) => pathname === home || pathname.startsWith(`${home}/`);

/**
 * Optimistic redirects based on whether a session cookie exists. Which kind of user may see which
 * console is checked in the layouts (lib/auth/dal.ts), and the backend verifies every request.
 */
export function proxy(request: NextRequest) {
  const { pathname, search } = request.nextUrl;
  const hasSession = request.cookies.has(SESSION_COOKIE);

  // ---- Super admin: sign-in at ADMIN_LOGIN_PATH (configurable), console under /admin ----
  if (pathname === ADMIN_LOGIN_PATH) {
    if (hasSession) return NextResponse.redirect(new URL(ADMIN_HOME_PATH, request.url));
    // The form itself lives at the file route; serve it here without changing the URL.
    return ADMIN_LOGIN_HIDDEN
      ? NextResponse.rewrite(new URL(ADMIN_LOGIN_ROUTE + search, request.url))
      : NextResponse.next();
  }
  if (inArea(pathname, ADMIN_HOME_PATH)) {
    // With a hidden sign-in URL, the admin console doesn't reveal it exists.
    if (ADMIN_LOGIN_HIDDEN && pathname === ADMIN_LOGIN_ROUTE) return notFound(request);
    if (hasSession) return NextResponse.next();
    if (ADMIN_LOGIN_HIDDEN) return notFound(request);
    const url = new URL(ADMIN_LOGIN_PATH, request.url);
    url.searchParams.set("next", pathname + search);
    return NextResponse.redirect(url);
  }

  // ---- Tenant users: sign-in at /login, console under /dashboard ----
  if (pathname === TENANT_LOGIN_PATH) {
    return hasSession ? NextResponse.redirect(new URL(TENANT_HOME_PATH, request.url)) : NextResponse.next();
  }
  if (inArea(pathname, TENANT_HOME_PATH) && !hasSession) {
    const url = new URL(TENANT_LOGIN_PATH, request.url);
    url.searchParams.set("next", pathname + search);
    return NextResponse.redirect(url);
  }
  return NextResponse.next();
}

export const config = {
  // Every page: the admin sign-in URL is configurable, so it can't be listed here.
  matcher: ["/((?!_next/static|_next/image|favicon.ico).*)"],
};
