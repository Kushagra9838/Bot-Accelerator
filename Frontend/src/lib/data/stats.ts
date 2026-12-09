import "server-only";

import { cache } from "react";

import { adminFetch } from "@/lib/auth/dal";
import type { PlatformStats } from "@/lib/types";

/** Cached per request: several dashboard sections read the same stats. */
export const getStats = cache((days: number = 14) => adminFetch<PlatformStats>(`/admin/stats?days=${days}`));
