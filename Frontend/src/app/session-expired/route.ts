import { NextResponse, type NextRequest } from "next/server";

import { loginPathFor, SESSION_COOKIE, tokenKind } from "@/lib/auth/constants";

/** Clears a token the backend rejected, then sends the user to the right sign-in page. */
export function GET(request: NextRequest) {
  const kind = tokenKind(request.cookies.get(SESSION_COOKIE)?.value);
  const url = new URL(loginPathFor(kind), request.url);
  url.searchParams.set("reason", request.nextUrl.searchParams.get("reason") === "suspended" ? "suspended" : "expired");
  const response = NextResponse.redirect(url);
  response.cookies.delete(SESSION_COOKIE);
  return response;
}
