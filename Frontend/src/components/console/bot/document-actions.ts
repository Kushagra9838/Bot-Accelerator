"use server";

import { runAction } from "@/lib/actions";
import { consoleFetch } from "@/lib/auth/dal";
import { documentsPath, listDocuments } from "@/lib/data/documents";
import type { ActionResult, BotDocument, DocumentChunk, Page, SearchResponse } from "@/lib/types";

const docPath = (tenantId: string, botId: string, documentId: string) =>
  `${documentsPath(tenantId, botId)}/${encodeURIComponent(documentId)}`;

export async function uploadDocument(tenantId: string, botId: string, formData: FormData): Promise<ActionResult<BotDocument>> {
  const file = formData.get("file");
  if (!(file instanceof File) || file.size === 0) return { ok: false, error: "Choose a file to upload." };
  const body = new FormData();
  body.set("file", file, file.name);
  return runAction(() => consoleFetch<BotDocument>(documentsPath(tenantId, botId), { method: "POST", body }));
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
    consoleFetch<Page<DocumentChunk>>(`${docPath(tenantId, botId, documentId)}/chunks?limit=20&offset=${offset}`),
  );
}

export async function reprocessDocument(
  tenantId: string,
  botId: string,
  documentId: string,
): Promise<ActionResult<BotDocument>> {
  return runAction(() => consoleFetch<BotDocument>(`${docPath(tenantId, botId, documentId)}/reprocess`, { method: "POST" }));
}

export async function deleteDocument(tenantId: string, botId: string, documentId: string): Promise<ActionResult> {
  return runAction(() => consoleFetch<undefined>(docPath(tenantId, botId, documentId), { method: "DELETE" }));
}

/** Runs retrieval with the given (possibly unsaved) top-k and minimum similarity. Uses the tenant's API key. */
export async function searchBot(
  tenantId: string,
  botId: string,
  query: string,
  topK: number,
  minSimilarity: number,
  hybridSearch: boolean,
  contextWindow: number,
): Promise<ActionResult<SearchResponse>> {
  const path = `/admin/tenants/${encodeURIComponent(tenantId)}/bots/${encodeURIComponent(botId)}/search`;
  return runAction(() =>
    consoleFetch<SearchResponse>(path, {
      method: "POST",
      body: JSON.stringify({
        query,
        top_k: topK,
        min_similarity: minSimilarity,
        hybrid_search: hybridSearch,
        context_window: contextWindow,
      }),
    }),
  );
}
