"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";

import { runAction } from "@/lib/actions";
import { adminFetch } from "@/lib/auth/dal";
import type { ActionResult, Bot, BotInput } from "@/lib/types";

const base = (tenantId: string) => `/admin/tenants/${encodeURIComponent(tenantId)}/bots`;
const url = (tenantId: string, botId: string) => `${base(tenantId)}/${encodeURIComponent(botId)}`;

export async function createBot(tenantId: string, input: BotInput): Promise<ActionResult<Bot>> {
  const result = await runAction(() => adminFetch<Bot>(base(tenantId), { method: "POST", body: JSON.stringify(input) }));
  if (result.ok) revalidatePath("/admin", "layout");
  return result;
}

export async function updateBot(tenantId: string, botId: string, input: BotInput): Promise<ActionResult<Bot>> {
  const result = await runAction(() =>
    adminFetch<Bot>(url(tenantId, botId), { method: "PATCH", body: JSON.stringify(input) }),
  );
  if (result.ok) revalidatePath("/admin", "layout");
  return result;
}

export async function rotateBotKey(tenantId: string, botId: string): Promise<ActionResult<Bot>> {
  const result = await runAction(() => adminFetch<Bot>(`${url(tenantId, botId)}/rotate-key`, { method: "POST" }));
  if (result.ok) revalidatePath("/admin", "layout");
  return result;
}

/** Deletes the bot. Pass `redirectTo` when called from the bot's own page. */
export async function deleteBot(tenantId: string, botId: string, redirectTo?: string): Promise<ActionResult> {
  const result = await runAction(() => adminFetch<undefined>(url(tenantId, botId), { method: "DELETE" }));
  if (!result.ok) return result;
  revalidatePath("/admin", "layout");
  if (redirectTo) redirect(redirectTo);
  return result;
}
