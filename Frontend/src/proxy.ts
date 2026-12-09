import { NextResponse, type NextRequest } from "next/server";

import { HOME_PATH, LOGIN_PATH, SESSION_COOKIE } from "@/lib/auth/constants";

/**
 * Optimistic redirects based on whether a session cookie exists.
 * The token itself is verified by the backend in lib/auth/dal.ts.
 */
export function proxy(request: NextRequest) {
  const { pathname, search } = request.nextUrl;
  const hasSession = request.cookies.has(SESSION_COOKIE);
  const isLogin = pathname === LOGIN_PATH;

  if (pathname === "/admin/session-expired") return NextResponse.next();

  if (!isLogin && !hasSession) {
    const url = new URL(LOGIN_PATH, request.url);
    url.searchParams.set("next", pathname + search);
    return NextResponse.redirect(url);
  }
  if (isLogin && hasSession) {
    return NextResponse.redirect(new URL(HOME_PATH, request.url));
  }
  return NextResponse.next();
}

export const config = {
  matcher: ["/admin/:path*"],
};
