import { NextResponse, type NextRequest } from "next/server";

import { LOGIN_PATH, SESSION_COOKIE } from "@/lib/auth/constants";

/** Clears a token the backend rejected, then sends the admin back to login. */
export function GET(request: NextRequest) {
  const url = new URL(LOGIN_PATH, request.url);
  url.searchParams.set("reason", "expired");
  const response = NextResponse.redirect(url);
  response.cookies.delete(SESSION_COOKIE);
  return response;
}
