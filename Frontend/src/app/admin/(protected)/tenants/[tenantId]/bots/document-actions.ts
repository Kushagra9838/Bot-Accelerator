"use server";

import { runAction } from "@/lib/actions";
import { adminFetch } from "@/lib/auth/dal";
import { documentsPath, listDocuments } from "@/lib/data/documents";
import type { ActionResult, BotDocument, DocumentChunk, Page } from "@/lib/types";

const docPath = (tenantId: string, botId: string, documentId: string) =>
  `${documentsPath(tenantId, botId)}/${encodeURIComponent(documentId)}`;

export async function uploadDocument(tenantId: string, botId: string, formData: FormData): Promise<ActionResult<BotDocument>> {
  const file = formData.get("file");
  if (!(file instanceof File) || file.size === 0) return { ok: false, error: "Choose a file to upload." };
  const body = new FormData();
  body.set("file", file, file.name);
  return runAction(() => adminFetch<BotDocument>(documentsPath(tenantId, botId), { method: "POST", body }));
}

export async function fetchDocuments(tenantId: string, botId: string): Promise<ActionResult<BotDocument[]>> {
  return runAction(() => listDocuments(tenantId, botId));
}

export async function fetchChunks(
  tenantId: string,
  botId: string,
  documentId: string,
  offset: number,
): Promise<ActionResult<Page<DocumentChunk>>> {
  return runAction(() =>
    adminFetch<Page<DocumentChunk>>(`${docPath(tenantId, botId, documentId)}/chunks?limit=20&offset=${offset}`),
  );
}

export async function reprocessDocument(
  tenantId: string,
  botId: string,
  documentId: string,
): Promise<ActionResult<BotDocument>> {
  return runAction(() => adminFetch<BotDocument>(`${docPath(tenantId, botId, documentId)}/reprocess`, { method: "POST" }));
}

export async function deleteDocument(tenantId: string, botId: string, documentId: string): Promise<ActionResult> {
  return runAction(() => adminFetch<undefined>(docPath(tenantId, botId, documentId), { method: "DELETE" }));
}
