import "server-only";

/** Base URL of the FastAPI backend, reachable from the Next.js server. */
export const API_URL = process.env.API_URL ?? "http://localhost:8000";

/** The backend's URL as client apps reach it (shown in integration examples). */
export const PUBLIC_API_URL = (process.env.PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/$/, "");

/** Secure cookies need HTTPS. Defaults to on in production; override with COOKIE_SECURE. */
export const COOKIE_SECURE = process.env.COOKIE_SECURE
  ? process.env.COOKIE_SECURE === "true"
  : process.env.NODE_ENV === "production";
