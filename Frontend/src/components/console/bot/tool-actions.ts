"use server";

import { runAction } from "@/lib/actions";
import { consoleFetch } from "@/lib/auth/dal";
import type { ActionResult, BotTool, BotToolInput, BotToolWithSecret, ToolTestResult } from "@/lib/types";

const base = (tenantId: string, botId: string) =>
  `/admin/tenants/${encodeURIComponent(tenantId)}/bots/${encodeURIComponent(botId)}/tools`;
const one = (tenantId: string, botId: string, toolId: string) => `${base(tenantId, botId)}/${encodeURIComponent(toolId)}`;

/** Returns the signing secret once; it can't be retrieved again, only rotated. */
export async function createTool(
  tenantId: string,
  botId: string,
  input: BotToolInput,
): Promise<ActionResult<BotToolWithSecret>> {
  return runAction(() =>
    consoleFetch<BotToolWithSecret>(base(tenantId, botId), { method: "POST", body: JSON.stringify(input) }),
  );
}

export async function updateTool(
  tenantId: string,
  botId: string,
  toolId: string,
  input: Partial<BotToolInput>,
): Promise<ActionResult<BotTool>> {
  return runAction(() =>
    consoleFetch<BotTool>(one(tenantId, botId, toolId), { method: "PATCH", body: JSON.stringify(input) }),
  );
}

export async function deleteTool(tenantId: string, botId: string, toolId: string): Promise<ActionResult> {
  return runAction(() => consoleFetch<undefined>(one(tenantId, botId, toolId), { method: "DELETE" }));
}

export async function rotateToolSecret(
  tenantId: string,
  botId: string,
  toolId: string,
): Promise<ActionResult<BotToolWithSecret>> {
  return runAction(() =>
    consoleFetch<BotToolWithSecret>(`${one(tenantId, botId, toolId)}/rotate-secret`, { method: "POST" }),
  );
}

export async function testTool(
  tenantId: string,
  botId: string,
  toolId: string,
  args: Record<string, unknown>,
  userId: string | null,
): Promise<ActionResult<ToolTestResult>> {
  return runAction(() =>
    consoleFetch<ToolTestResult>(`${one(tenantId, botId, toolId)}/test`, {
      method: "POST",
      body: JSON.stringify({ arguments: args, user_id: userId }),
    }),
  );
}
