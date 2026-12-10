"use client";

import { FileText, Loader2, MoreHorizontal, RotateCw, ScrollText, Trash2, Upload } from "lucide-react";
import { useEffect, useRef, useState, useTransition } from "react";
import { toast } from "sonner";

import { ConfirmDialog } from "@/components/admin/confirm-dialog";
import { EmptyState } from "@/components/admin/empty-state";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { formatBytes } from "@/lib/format";
import { type BotDocument, DOCUMENT_EXTENSIONS, type DocumentStatus, MAX_UPLOAD_MB } from "@/lib/types";
import { cn } from "@/lib/utils";

import { ChunksDialog } from "./chunks-dialog";
import { deleteDocument, fetchDocuments, reprocessDocument, uploadDocument } from "./document-actions";

const POLL_MS = 3000;
const PENDING: DocumentStatus[] = ["uploaded", "processing"];

const STATUS: Record<DocumentStatus, { label: string; className: string }> = {
  uploaded: { label: "Queued", className: "bg-muted-foreground" },
  processing: { label: "Processing", className: "bg-sky-500" },
  ready: { label: "Ready", className: "bg-emerald-500" },
  failed: { label: "Failed", className: "bg-destructive" },
};

/** Checks the same rules as the backend so obvious mistakes fail instantly, without uploading. */
function precheck(file: File): string | undefined {
  const name = file.name.toLowerCase();
  if (!DOCUMENT_EXTENSIONS.some((ext) => name.endsWith(ext))) {
    return "Unsupported file type. Upload a PDF, Word (.docx), .txt or .md file.";
  }
  if (file.size === 0) return "The file is empty.";
  if (file.size > MAX_UPLOAD_MB * 1024 * 1024) return `Files must be ${MAX_UPLOAD_MB} MB or smaller.`;
}

export function DocumentsSection({
  tenantId,
  botId,
  initialDocuments,
  reloadSignal = 0,
}: {
  tenantId: string;
  botId: string;
  initialDocuments: BotDocument[];
  /** Bump to refetch, e.g. after a save that requeued documents for re-embedding. */
  reloadSignal?: number;
}) {
  const [documents, setDocuments] = useState(initialDocuments);
  const [uploading, startUpload] = useTransition();
  const [viewing, setViewing] = useState<BotDocument | null>(null);
  const [deleting, setDeleting] = useState<BotDocument | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const hasPending = documents.some((d) => PENDING.includes(d.status));

  useEffect(() => {
    if (reloadSignal === 0) return;
    fetchDocuments(tenantId, botId).then((result) => result.ok && setDocuments(result.data));
  }, [reloadSignal, tenantId, botId]);

  // Poll while anything is queued or processing; stop once everything has settled.
  useEffect(() => {
    if (!hasPending) return;
    const timer = setTimeout(async () => {
      const result = await fetchDocuments(tenantId, botId);
      if (result.ok) setDocuments(result.data);
    }, POLL_MS);
    return () => clearTimeout(timer);
  }, [hasPending, documents, tenantId, botId]);

  function onFileChosen(event: React.ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = ""; // allow choosing the same file again
    if (!file) return;
    const problem = precheck(file);
    if (problem) {
      toast.error(problem);
      return;
    }
    const formData = new FormData();
    formData.set("file", file);
    startUpload(async () => {
      const result = await uploadDocument(tenantId, botId, formData);
      if (!result.ok) {
        toast.error(result.error);
        return;
      }
      setDocuments((docs) => [result.data, ...docs]);
      toast.success(`“${result.data.filename}” uploaded. Extracting text…`);
    });
  }

  async function reprocess(doc: BotDocument) {
    const result = await reprocessDocument(tenantId, botId, doc.id);
    if (!result.ok) {
      toast.error(result.error);
      return;
    }
    setDocuments((docs) => docs.map((d) => (d.id === doc.id ? result.data : d)));
    toast.success(`Reprocessing “${doc.filename}”`);
  }

  async function remove() {
    const doc = deleting!;
    const result = await deleteDocument(tenantId, botId, doc.id);
    if (!result.ok) {
      toast.error(result.error);
      return false;
    }
    setDocuments((docs) => docs.filter((d) => d.id !== doc.id));
    toast.success(`“${doc.filename}” deleted`);
  }

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex flex-col gap-1">
          <h3 className="text-sm font-medium">Documents</h3>
          <p className="text-xs text-muted-foreground">
            PDF, Word (.docx), .txt or .md, up to {MAX_UPLOAD_MB} MB each. Text is extracted automatically.
          </p>
        </div>
        <input
          ref={inputRef}
          type="file"
          accept={DOCUMENT_EXTENSIONS.join(",")}
          className="hidden"
          onChange={onFileChosen}
          aria-label="Choose document to upload"
        />
        <Button type="button" variant="outline" onClick={() => inputRef.current?.click()} disabled={uploading}>
          {uploading ? <Loader2 className="animate-spin" /> : <Upload />}
          {uploading ? "Uploading…" : "Upload document"}
        </Button>
      </div>

      {documents.length === 0 ? (
        <EmptyState
          icon={FileText}
          title="No documents yet"
          description="Upload brochures, FAQs or policies for this bot to answer from."
        />
      ) : (
        <ul className="divide-y rounded-lg border" aria-label="Documents">
          {documents.map((doc) => (
            <li key={doc.id} className="flex items-start gap-3 px-3 py-3">
              <FileText className="mt-0.5 size-4 shrink-0 text-muted-foreground" />
              <div className="flex min-w-0 flex-1 flex-col gap-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="truncate text-sm font-medium" title={doc.filename}>
                    {doc.filename}
                  </span>
                  <DocumentStatusBadge status={doc.status} />
                </div>
                <span className="text-xs text-muted-foreground">
                  {[
                    doc.file_type.toUpperCase(),
                    formatBytes(doc.size_bytes),
                    doc.page_count != null && `${doc.page_count} page${doc.page_count === 1 ? "" : "s"}`,
                    doc.status === "ready" && `${doc.chunk_count} chunk${doc.chunk_count === 1 ? "" : "s"}`,
                  ]
                    .filter(Boolean)
                    .join(" · ")}
                </span>
                {doc.status === "failed" && doc.error && <span className="text-xs text-destructive">{doc.error}</span>}
              </div>
              <DropdownMenu>
                <DropdownMenuTrigger
                  render={<Button type="button" variant="ghost" size="icon-sm" aria-label={`Actions for ${doc.filename}`} />}
                >
                  <MoreHorizontal />
                </DropdownMenuTrigger>
                <DropdownMenuContent align="end">
                  <DropdownMenuItem disabled={doc.chunk_count === 0} onClick={() => setViewing(doc)}>
                    <ScrollText />
                    View text
                  </DropdownMenuItem>
                  <DropdownMenuItem disabled={PENDING.includes(doc.status)} onClick={() => reprocess(doc)}>
                    <RotateCw />
                    Reprocess
                  </DropdownMenuItem>
                  <DropdownMenuSeparator />
                  <DropdownMenuItem variant="destructive" onClick={() => setDeleting(doc)}>
                    <Trash2 />
                    Delete
                  </DropdownMenuItem>
                </DropdownMenuContent>
              </DropdownMenu>
            </li>
          ))}
        </ul>
      )}

      <ChunksDialog tenantId={tenantId} botId={botId} document={viewing} onClose={() => setViewing(null)} />
      <ConfirmDialog
        open={deleting !== null}
        onOpenChange={(open) => !open && setDeleting(null)}
        title={deleting ? `Delete “${deleting.filename}”?` : ""}
        description="The file and its extracted text are deleted permanently. The bot will no longer use it."
        confirmLabel="Delete document"
        destructive
        onConfirm={remove}
      />
    </div>
  );
}

function DocumentStatusBadge({ status }: { status: DocumentStatus }) {
  const { label, className } = STATUS[status];
  return (
    <Badge variant="outline" className="gap-1.5">
      {PENDING.includes(status) ? (
        <Loader2 className="size-3 animate-spin" aria-hidden />
      ) : (
        <span className={cn("size-1.5 rounded-full", className)} aria-hidden />
      )}
      {label}
    </Badge>
  );
}
