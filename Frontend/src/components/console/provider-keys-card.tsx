"use client";

import { Eye, EyeOff, KeyRound, Loader2, Lock, Trash2 } from "lucide-react";
import { useState, useTransition } from "react";
import { toast } from "sonner";

import { ConfirmDialog } from "@/components/admin/confirm-dialog";
import { FieldError } from "@/components/admin/field-error";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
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
import { PROVIDER_LABELS, type Provider, type ProviderKeyStatus } from "@/lib/types";

import { removeProviderKey, setProviderKey } from "./key-actions";

/** `updatedLabel` is formatted on the server so it can't differ between server and browser rendering. */
export type ProviderKeyRow = ProviderKeyStatus & { updatedLabel: string | null };

export function ProviderKeysCard({
  tenantId,
  keys,
  canEdit,
  readOnlyNote,
}: {
  tenantId: string;
  keys: ProviderKeyRow[];
  /** Only the tenant's owners add, replace or remove keys (it's their account and bill). */
  canEdit: boolean;
  /** Shown instead of the buttons when the viewer can't change keys. */
  readOnlyNote?: string;
}) {
  const [editing, setEditing] = useState<Provider | null>(null);
  const [removing, setRemoving] = useState<Provider | null>(null);

  async function remove() {
    const provider = removing!;
    const result = await removeProviderKey(tenantId, provider);
    if (!result.ok) {
      toast.error(result.error);
      return false;
    }
    const n = result.data.deactivated_bots;
    toast.success(
      `${PROVIDER_LABELS[provider]} key removed` + (n ? `. ${n} active bot${n === 1 ? " was" : "s were"} set to inactive.` : ""),
    );
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-base">
          <KeyRound className="size-4" />
          Provider keys
        </CardTitle>
        <CardDescription>
          AI provider keys the bots use, billed to the account each key belongs to. Keys are encrypted and can&apos;t
          be viewed again after saving.
        </CardDescription>
        {!canEdit && readOnlyNote && (
          <p className="mt-2 flex items-center gap-1.5 text-xs text-muted-foreground">
            <Lock className="size-3" />
            {readOnlyNote}
          </p>
        )}
      </CardHeader>
      <CardContent>
        <ul className="divide-y">
          {keys.map((key) => (
            <li key={key.provider} className="flex flex-wrap items-center justify-between gap-3 py-3 first:pt-0 last:pb-0">
              <div className="flex min-w-0 flex-col gap-0.5">
                <span className="text-sm font-medium">{PROVIDER_LABELS[key.provider]}</span>
                {key.configured ? (
                  <span className="flex items-center gap-1.5 text-xs text-muted-foreground">
                    <Lock className="size-3" />
                    <span className="font-mono">••••{key.key_hint}</span>
                    {key.updatedLabel && <>· updated {key.updatedLabel}</>}
                  </span>
                ) : (
                  <span className="text-xs text-muted-foreground">No key — bots using this provider can&apos;t be activated.</span>
                )}
              </div>
              <div className="flex items-center gap-2">
                {!canEdit ? (
                  <Badge variant={key.configured ? "secondary" : "outline"}>
                    {key.configured ? "Configured" : "Not set"}
                  </Badge>
                ) : key.configured ? (
                  <>
                    <Badge variant="secondary">Configured</Badge>
                    <Button variant="outline" size="sm" onClick={() => setEditing(key.provider)}>
                      Replace
                    </Button>
                    <Button
                      variant="ghost"
                      size="icon-sm"
                      aria-label={`Remove ${PROVIDER_LABELS[key.provider]} key`}
                      onClick={() => setRemoving(key.provider)}
                    >
                      <Trash2 />
                    </Button>
                  </>
                ) : (
                  <Button variant="outline" size="sm" onClick={() => setEditing(key.provider)}>
                    Add key
                  </Button>
                )}
              </div>
            </li>
          ))}
        </ul>
      </CardContent>

      <KeyDialog tenantId={tenantId} provider={editing} onClose={() => setEditing(null)} />
      <ConfirmDialog
        open={removing !== null}
        onOpenChange={(open) => !open && setRemoving(null)}
        title={removing ? `Remove the ${PROVIDER_LABELS[removing]} key?` : ""}
        description="The key is deleted permanently. Any active bots using this provider will be set to inactive."
        confirmLabel="Remove key"
        destructive
        onConfirm={remove}
      />
    </Card>
  );
}

function KeyDialog({ tenantId, provider, onClose }: { tenantId: string; provider: Provider | null; onClose: () => void }) {
  const [value, setValue] = useState("");
  const [visible, setVisible] = useState(false);
  const [error, setError] = useState<string>();
  const [pending, startTransition] = useTransition();

  function close() {
    if (pending) return;
    // Don't keep the key in memory after the dialog closes.
    setValue("");
    setVisible(false);
    setError(undefined);
    onClose();
  }

  function submit(event: React.FormEvent) {
    event.preventDefault();
    const apiKey = value.trim();
    if (!apiKey) {
      setError("Paste the API key.");
      return;
    }
    startTransition(async () => {
      const result = await setProviderKey(tenantId, provider!, apiKey);
      if (!result.ok) {
        setError(result.fieldErrors?.api_key ?? result.error);
        return;
      }
      toast.success(`${PROVIDER_LABELS[provider!]} key saved`);
      setValue("");
      setVisible(false);
      setError(undefined);
      onClose();
    });
  }

  return (
    <Dialog open={provider !== null} onOpenChange={(open) => !open && close()}>
      <DialogContent className="sm:max-w-md">
        <form onSubmit={submit} className="flex flex-col gap-4" autoComplete="off">
          <DialogHeader>
            <DialogTitle>{provider ? `${PROVIDER_LABELS[provider]} API key` : "API key"}</DialogTitle>
            <DialogDescription>
              Paste the tenant&apos;s key. It&apos;s encrypted before storage and only the last 4 characters will be
              shown afterwards. Saving replaces any existing key.
            </DialogDescription>
          </DialogHeader>
          <div className="flex flex-col gap-2">
            <Label htmlFor="provider-api-key">API key</Label>
            <div className="flex gap-2">
              <Input
                id="provider-api-key"
                type={visible ? "text" : "password"}
                value={value}
                onChange={(e) => {
                  setValue(e.target.value);
                  setError(undefined);
                }}
                autoComplete="off"
                spellCheck={false}
                data-1p-ignore
                data-lpignore="true"
                className="font-mono"
                aria-invalid={!!error}
                autoFocus
              />
              <Button
                type="button"
                variant="outline"
                size="icon"
                aria-label={visible ? "Hide key" : "Show key"}
                onClick={() => setVisible((v) => !v)}
              >
                {visible ? <EyeOff /> : <Eye />}
              </Button>
            </div>
            <FieldError message={error} />
          </div>
          <DialogFooter>
            <Button type="button" variant="outline" onClick={close} disabled={pending}>
              Cancel
            </Button>
            <Button type="submit" disabled={pending}>
              {pending && <Loader2 className="animate-spin" />}
              Save key
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
