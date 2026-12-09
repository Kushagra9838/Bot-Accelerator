import "server-only";

/** Base URL of the FastAPI backend, reachable from the Next.js server. */
export const API_URL = process.env.API_URL ?? "http://localhost:8000";

/** Secure cookies need HTTPS. Defaults to on in production; override with COOKIE_SECURE. */
export const COOKIE_SECURE = process.env.COOKIE_SECURE
  ? process.env.COOKIE_SECURE === "true"
  : process.env.NODE_ENV === "production";
