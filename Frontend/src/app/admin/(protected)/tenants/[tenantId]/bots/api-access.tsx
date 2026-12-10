"use client";

import { AlertTriangle, KeyRound, Loader2, Plus } from "lucide-react";
import { useState, useTransition } from "react";
import { toast } from "sonner";

import { ConfirmDialog } from "@/components/admin/confirm-dialog";
import { EmptyState } from "@/components/admin/empty-state";
import { CopyButton } from "@/components/admin/copy-button";
import { FieldError } from "@/components/admin/field-error";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { ApiKey, CreatedApiKey } from "@/lib/types";

import { createApiKey, revokeApiKey } from "./api-key-actions";

// ISO dates render identically on server and browser (no timezone-dependent formatting).
const day = (iso: string | null) => (iso ? iso.slice(0, 10) : null);

export function ApiAccess({
  tenantId,
  botId,
  initialKeys,
  apiUrl,
}: {
  tenantId: string;
  botId: string;
  initialKeys: ApiKey[];
  apiUrl: string;
}) {
  const [keys, setKeys] = useState(initialKeys);
  const [creating, setCreating] = useState(false);
  const [revoking, setRevoking] = useState<ApiKey | null>(null);
  const active = keys.filter((k) => !k.revoked_at);

  async function revoke() {
    const key = revoking!;
    const result = await revokeApiKey(tenantId, botId, key.id);
    if (!result.ok) {
      toast.error(result.error);
      return false;
    }
    setKeys((list) => list.map((k) => (k.id === key.id ? { ...k, revoked_at: new Date().toISOString() } : k)));
    toast.success(`Key “${key.name}” revoked`);
  }

  const endpoint = `${apiUrl}/api/v1/chat`;
  const curl = `curl ${endpoint} \\
  -H "Authorization: Bearer $BOT_API_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{"message": "Do you have the RAV4 Hybrid in blue?"}'`;
  const followUp = `{"message": "What about financing?", "conversation_id": "<conversation_id from the first reply>", "user_id": "<same user_id, if the first message had one>"}`;
  const stream = `{"message": "...", "stream": true}
# Server-Sent Events: start → sources → tool_call / tool_result (while using tools) → delta (text chunks) → done | error`;

  return (
    <div className="flex flex-col gap-6">
      <section className="flex flex-col gap-3" aria-label="API keys">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="flex flex-col gap-1">
            <h3 className="text-sm font-medium">API keys</h3>
            <p className="text-xs text-muted-foreground">
              Secret keys for the tenant&apos;s backend to call the chat API. Keep them server-side; never put them in a
              website or mobile app.
            </p>
          </div>
          <Button type="button" variant="outline" onClick={() => setCreating(true)}>
            <Plus />
            Create key
          </Button>
        </div>
        {keys.length === 0 ? (
          <EmptyState
            icon={KeyRound}
            title="No API keys yet"
            description="Create a key so a client's backend can call the chat API for this bot."
          />
        ) : (
          <ul className="divide-y rounded-lg border" aria-label="API key list">
            {keys.map((key) => (
              <li key={key.id} className="flex flex-wrap items-center justify-between gap-3 px-3 py-2.5">
                <div className="flex min-w-0 flex-col gap-0.5">
                  <span className="flex items-center gap-2 text-sm font-medium">
                    <KeyRound className="size-3.5 text-muted-foreground" />
                    {key.name}
                    {key.revoked_at && <Badge variant="outline">Revoked</Badge>}
                  </span>
                  <span className="text-xs text-muted-foreground">
                    <span className="font-mono">{key.key_prefix}…</span> · created {day(key.created_at)} ·{" "}
                    {key.last_used_at ? `last used ${day(key.last_used_at)}` : "never used"}
                  </span>
                </div>
                {!key.revoked_at && (
                  <Button type="button" variant="ghost" size="sm" onClick={() => setRevoking(key)}>
                    Revoke
                  </Button>
                )}
              </li>
            ))}
          </ul>
        )}
        {active.length === 0 && keys.length > 0 && (
          <p className="text-xs text-muted-foreground">All keys are revoked. Create a new one to use the API.</p>
        )}
      </section>

      <section className="flex flex-col gap-3" aria-label="Integration">
        <div className="flex flex-col gap-1">
          <h3 className="text-sm font-medium">Integration</h3>
          <p className="text-xs text-muted-foreground">
            The bot answers with its own model, system prompt and knowledge base. Responses include the conversation ID,
            the answer, the document sources used, and token usage. Limit: 60 requests per minute per key.
          </p>
        </div>
        <Snippet label="Send a message" code={curl} />
        <Snippet label="Continue the conversation" code={followUp} />
        <Snippet label="Stream the reply" code={stream} />
        <p className="text-xs text-muted-foreground">
          History: <span className="font-mono">GET {apiUrl}/api/v1/chat/conversations/&#123;id&#125;/messages</span>.
          Full reference at <span className="font-mono">{apiUrl}/docs</span>.
        </p>
      </section>

      <CreateKeyDialog
        open={creating}
        onClose={() => setCreating(false)}
        onCreated={(key) => setKeys((list) => [key, ...list])}
        tenantId={tenantId}
        botId={botId}
      />
      <ConfirmDialog
        open={revoking !== null}
        onOpenChange={(open) => !open && setRevoking(null)}
        title={revoking ? `Revoke “${revoking.name}”?` : ""}
        description="Apps using this key stop working immediately (HTTP 401). This can't be undone."
        confirmLabel="Revoke key"
        destructive
        onConfirm={revoke}
      />
    </div>
  );
}

export function Snippet({ label, code }: { label: string; code: string }) {
  return (
    <div className="flex flex-col gap-1.5">
      <div className="flex items-center justify-between">
        <span className="text-xs font-medium text-muted-foreground">{label}</span>
        <CopyButton value={code} label={`Copy: ${label}`} />
      </div>
      <pre className="overflow-x-auto rounded-lg border bg-muted/40 p-3 font-mono text-xs leading-relaxed">{code}</pre>
    </div>
  );
}

function CreateKeyDialog({
  open,
  onClose,
  onCreated,
  tenantId,
  botId,
}: {
  open: boolean;
  onClose: () => void;
  onCreated: (key: ApiKey) => void;
  tenantId: string;
  botId: string;
}) {
  const [name, setName] = useState("");
  const [error, setError] = useState<string>();
  const [created, setCreated] = useState<CreatedApiKey | null>(null);
  const [pending, startTransition] = useTransition();

  function close() {
    if (pending) return;
    // Forget the plaintext key as soon as the dialog closes.
    setName("");
    setError(undefined);
    setCreated(null);
    onClose();
  }

  function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!name.trim()) {
      setError("Give the key a name, e.g. the app that will use it.");
      return;
    }
    startTransition(async () => {
      const result = await createApiKey(tenantId, botId, name.trim());
      if (!result.ok) {
        setError(result.fieldErrors?.name ?? result.error);
        return;
      }
      const { key, ...stored } = result.data;
      setCreated(result.data);
      onCreated(stored);
      void key;
    });
  }

  return (
    <Dialog open={open} onOpenChange={(next) => !next && close()}>
      <DialogContent className="sm:max-w-lg">
        {created ? (
          <div className="flex flex-col gap-4">
            <DialogHeader>
              <DialogTitle>Copy your new API key</DialogTitle>
              <DialogDescription>Store it in the app&apos;s server configuration, e.g. as BOT_API_KEY.</DialogDescription>
            </DialogHeader>
            <div className="flex items-center gap-2">
              <Input value={created.key} readOnly className="font-mono text-xs" aria-label="New API key" />
              <CopyButton value={created.key} label="Copy API key" />
            </div>
            <p className="flex items-start gap-2 rounded-lg border border-amber-500/40 bg-amber-500/10 p-3 text-xs">
              <AlertTriangle className="mt-0.5 size-4 shrink-0 text-amber-600" />
              This is the only time the key is shown. If it&apos;s lost, revoke it and create a new one.
            </p>
            <DialogFooter>
              <Button type="button" onClick={close}>
                I&apos;ve stored the key
              </Button>
            </DialogFooter>
          </div>
        ) : (
          <form onSubmit={submit} className="flex flex-col gap-4">
            <DialogHeader>
              <DialogTitle>Create API key</DialogTitle>
              <DialogDescription>Name it after the app or environment that will use it.</DialogDescription>
            </DialogHeader>
            <div className="flex flex-col gap-2">
              <Label htmlFor="api-key-name">Name</Label>
              <Input
                id="api-key-name"
                value={name}
                onChange={(e) => {
                  setName(e.target.value);
                  setError(undefined);
                }}
                placeholder="e.g. Website backend (production)"
                maxLength={100}
                autoFocus
              />
              <FieldError message={error} />
            </div>
            <DialogFooter>
              <Button type="button" variant="outline" onClick={close} disabled={pending}>
                Cancel
              </Button>
              <Button type="submit" disabled={pending}>
                {pending && <Loader2 className="animate-spin" />}
                Create key
              </Button>
            </DialogFooter>
          </form>
        )}
      </DialogContent>
    </Dialog>
  );
}
