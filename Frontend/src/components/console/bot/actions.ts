"use server";

import { redirect } from "next/navigation";

import { revalidateConsole, runAction } from "@/lib/actions";
import { consoleFetch } from "@/lib/auth/dal";
import type { ActionResult, Bot, BotInput } from "@/lib/types";

const base = (tenantId: string) => `/admin/tenants/${encodeURIComponent(tenantId)}/bots`;
const url = (tenantId: string, botId: string) => `${base(tenantId)}/${encodeURIComponent(botId)}`;

export async function createBot(tenantId: string, input: BotInput): Promise<ActionResult<Bot>> {
  const result = await runAction(() => consoleFetch<Bot>(base(tenantId), { method: "POST", body: JSON.stringify(input) }));
  if (result.ok) revalidateConsole();
  return result;
}

export async function updateBot(tenantId: string, botId: string, input: BotInput): Promise<ActionResult<Bot>> {
  const result = await runAction(() =>
    consoleFetch<Bot>(url(tenantId, botId), { method: "PATCH", body: JSON.stringify(input) }),
  );
  if (result.ok) revalidateConsole();
  return result;
}

export async function rotateBotKey(tenantId: string, botId: string): Promise<ActionResult<Bot>> {
  const result = await runAction(() => consoleFetch<Bot>(`${url(tenantId, botId)}/rotate-key`, { method: "POST" }));
  if (result.ok) revalidateConsole();
  return result;
}

/** Deletes the bot. Pass `redirectTo` when called from the bot's own page. */
export async function deleteBot(tenantId: string, botId: string, redirectTo?: string): Promise<ActionResult> {
  const result = await runAction(() => consoleFetch<undefined>(url(tenantId, botId), { method: "DELETE" }));
  if (!result.ok) return result;
  revalidateConsole();
  if (redirectTo) redirect(redirectTo);
  return result;
}
