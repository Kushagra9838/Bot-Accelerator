import "server-only";

import { API_URL } from "@/lib/env";

export class ApiError extends Error {
  constructor(
    public status: number,
    public detail: string,
    /** Raw `detail` from the response, e.g. FastAPI's list of validation errors. */
    public data?: unknown,
  ) {
    super(detail);
    this.name = "ApiError";
  }
}

type ApiFetchOptions = RequestInit & { token?: string };

/** Calls the backend's /api/v1 API from the server. Throws ApiError on non-2xx. */
export async function apiFetch<T>(path: string, { token, headers, ...init }: ApiFetchOptions = {}): Promise<T> {
  const res = await fetch(`${API_URL}/api/v1${path}`, {
    ...init,
    headers: {
      // FormData bodies (file uploads) set their own multipart Content-Type with a boundary.
      ...(init.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...headers,
    },
  });

  if (!res.ok) {
    let detail = res.statusText;
    let data: unknown;
    try {
      data = (await res.json()).detail;
      detail = typeof data === "string" ? data : "Validation failed";
    } catch {
      // Non-JSON error body; keep statusText.
    }
    throw new ApiError(res.status, detail, data);
  }

  return (res.status === 204 ? undefined : await res.json()) as T;
}
