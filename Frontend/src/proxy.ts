import { NextResponse, type NextRequest } from "next/server";

import {
  ADMIN_HOME_PATH,
  ADMIN_LOGIN_PATH,
  SESSION_COOKIE,
  TENANT_HOME_PATH,
  TENANT_LOGIN_PATH,
} from "@/lib/auth/constants";

/**
 * Optimistic redirects based on whether a session cookie exists. Which kind of user may see which
 * console is checked in the layouts (lib/auth/dal.ts), and the backend verifies every request.
 */
export function proxy(request: NextRequest) {
  const { pathname, search } = request.nextUrl;
  const hasSession = request.cookies.has(SESSION_COOKIE);
  const area =
    pathname === ADMIN_LOGIN_PATH || pathname.startsWith(`${ADMIN_HOME_PATH}/`) || pathname === ADMIN_HOME_PATH
      ? { home: ADMIN_HOME_PATH, login: ADMIN_LOGIN_PATH }
      : { home: TENANT_HOME_PATH, login: TENANT_LOGIN_PATH };
  const isLogin = pathname === area.login;

  if (!isLogin && !hasSession) {
    const url = new URL(area.login, request.url);
    url.searchParams.set("next", pathname + search);
    return NextResponse.redirect(url);
  }
  if (isLogin && hasSession) {
    return NextResponse.redirect(new URL(area.home, request.url));
  }
  return NextResponse.next();
}

export const config = {
  matcher: ["/admin/:path*", "/dashboard/:path*", "/login"],
};
