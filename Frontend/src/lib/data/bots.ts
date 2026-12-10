import "server-only";

import { notFound } from "next/navigation";

import { ApiError } from "@/lib/api";
import { consoleFetch } from "@/lib/auth/dal";
import { type ListParams, toQuery } from "@/lib/list-params";
import type { Bot, BotStatus, Page } from "@/lib/types";

const base = (tenantId: string) => `/admin/tenants/${encodeURIComponent(tenantId)}/bots`;

export function listBots(tenantId: string, params: ListParams<BotStatus>) {
  return consoleFetch<Page<Bot>>(`${base(tenantId)}?${toQuery(params)}`);
}

export async function getBot(tenantId: string, botId: string) {
  try {
    return await consoleFetch<Bot>(`${base(tenantId)}/${encodeURIComponent(botId)}`);
  } catch (error) {
    if (error instanceof ApiError && (error.status === 404 || error.status === 422)) notFound();
    throw error;
  }
}
