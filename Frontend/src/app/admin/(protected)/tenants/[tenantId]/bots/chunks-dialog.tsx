"use client";

import { Loader2 } from "lucide-react";
import { useEffect, useState, useTransition } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import type { BotDocument, DocumentChunk } from "@/lib/types";

import { fetchChunks } from "./document-actions";

/** Shows the text extracted from a document, as the chunks RAG will search. */
export function ChunksDialog({
  tenantId,
  botId,
  document,
  onClose,
}: {
  tenantId: string;
  botId: string;
  document: BotDocument | null;
  onClose: () => void;
}) {
  const [chunks, setChunks] = useState<DocumentChunk[]>([]);
  const [total, setTotal] = useState(0);
  const [error, setError] = useState<string>();
  const [loading, startLoading] = useTransition();

  function load(documentId: string, offset: number) {
    startLoading(async () => {
      const result = await fetchChunks(tenantId, botId, documentId, offset);
      if (!result.ok) {
        setError(result.error);
        return;
      }
      setChunks((prev) => (offset === 0 ? result.data.items : [...prev, ...result.data.items]));
      setTotal(result.data.total);
    });
  }

  useEffect(() => {
    if (document) load(document.id, 0);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [document?.id]);

  function close(open: boolean) {
    if (open) return;
    setChunks([]);
    setTotal(0);
    setError(undefined);
    onClose();
  }

  return (
    <Dialog open={document !== null} onOpenChange={close}>
      <DialogContent className="flex max-h-[85vh] flex-col sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle className="truncate pr-6">{document?.filename}</DialogTitle>
          <DialogDescription>
            Extracted text, split into {document?.chunk_count ?? 0} chunks. This is what the bot will search when
            answering.
          </DialogDescription>
        </DialogHeader>
        <div className="-mx-4 flex min-h-0 flex-1 flex-col gap-3 overflow-y-auto px-4">
          {error && <p className="text-sm text-destructive">{error}</p>}
          {chunks.map((chunk) => (
            <section key={chunk.chunk_index} className="rounded-lg border bg-muted/30 p-3">
              <div className="mb-2 flex items-center gap-2 text-xs text-muted-foreground">
                <span className="font-medium">#{chunk.chunk_index + 1}</span>
                {chunk.page != null && <Badge variant="outline">Page {chunk.page}</Badge>}
                <span>{chunk.char_count.toLocaleString()} characters</span>
              </div>
              {chunk.section && (
                <p className="mb-1.5 text-xs font-medium text-foreground/80" title="Section (searched together with the text)">
                  {chunk.section}
                </p>
              )}
              <p className="text-sm whitespace-pre-wrap break-words">{chunk.content}</p>
            </section>
          ))}
          {loading && (
            <div className="flex justify-center py-4">
              <Loader2 className="size-5 animate-spin text-muted-foreground" />
            </div>
          )}
          {!loading && chunks.length < total && document && (
            <Button variant="outline" onClick={() => load(document.id, chunks.length)}>
              Load more ({total - chunks.length} remaining)
            </Button>
          )}
        </div>
      </DialogContent>
    </Dialog>
  );
}
