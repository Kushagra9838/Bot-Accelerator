"use client";

import { Loader2, Search } from "lucide-react";
import { useState, useTransition } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import type { SearchResponse } from "@/lib/types";

import { searchBot } from "./document-actions";

/** Try retrieval against the bot's embedded documents, using the form's current top-k and similarity. */
export function TestSearch({
  tenantId,
  botId,
  topK,
  minSimilarity,
  disabledReason,
}: {
  tenantId: string;
  botId: string;
  topK: number;
  minSimilarity: number;
  /** When set, searching is disabled and this explains why. */
  disabledReason?: string;
}) {
  const [query, setQuery] = useState("");
  const [response, setResponse] = useState<SearchResponse | null>(null);
  const [error, setError] = useState<string>();
  const [pending, startSearch] = useTransition();

  function submit(event: React.FormEvent) {
    event.preventDefault();
    const q = query.trim();
    if (!q || disabledReason) return;
    startSearch(async () => {
      const result = await searchBot(tenantId, botId, q, topK, minSimilarity);
      if (!result.ok) {
        setError(result.error);
        setResponse(null);
        return;
      }
      setError(undefined);
      setResponse(result.data);
    });
  }

  return (
    <div className="flex flex-col gap-3 rounded-lg border p-4">
      <div className="flex flex-col gap-1">
        <h3 className="text-sm font-medium">Test search</h3>
        <p className="text-xs text-muted-foreground">
          Ask a question to see which document chunks the bot would use, with the top-{topK} and minimum similarity
          set above (try values before saving). Uses the tenant&apos;s API key.
        </p>
      </div>
      <form onSubmit={submit} className="flex gap-2">
        <Input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="e.g. How long is the hybrid battery warranty?"
          aria-label="Test search query"
          disabled={!!disabledReason}
          maxLength={1000}
        />
        <Button type="submit" variant="outline" disabled={pending || !query.trim() || !!disabledReason}>
          {pending ? <Loader2 className="animate-spin" /> : <Search />}
          Search
        </Button>
      </form>
      {disabledReason && <p className="text-xs text-muted-foreground">{disabledReason}</p>}
      {error && <p className="text-sm text-destructive">{error}</p>}

      {response && (
        <div className="flex flex-col gap-2" aria-label="Search results">
          <p className="text-xs text-muted-foreground">
            {response.results.length === 0
              ? `No chunks scored at or above ${response.min_similarity.toFixed(2)}.`
              : `${response.results.length} result${response.results.length === 1 ? "" : "s"} · ${response.embedding_model.split("@")[0]}`}
          </p>
          {response.results.map((hit) => (
            <article key={`${hit.document_id}-${hit.chunk_index}`} className="rounded-lg border bg-muted/30 p-3">
              <div className="mb-1.5 flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                <span
                  className="inline-flex items-center gap-1.5 font-medium text-foreground tabular-nums"
                  title="Cosine similarity (1 = identical meaning)"
                >
                  <span className="h-1.5 w-12 overflow-hidden rounded-full bg-muted">
                    <span
                      className="block h-full rounded-full bg-primary"
                      style={{ width: `${Math.max(0, Math.min(1, hit.similarity)) * 100}%` }}
                    />
                  </span>
                  {hit.similarity.toFixed(3)}
                </span>
                <span className="truncate">{hit.filename}</span>
                {hit.page != null && <Badge variant="outline">Page {hit.page}</Badge>}
              </div>
              {hit.section && <p className="mb-1 text-xs font-medium text-foreground/80">{hit.section}</p>}
              <p className="line-clamp-4 text-sm whitespace-pre-wrap break-words">{hit.content}</p>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
