"use client";

import { AlertTriangle, Loader2, Play, Plus, Wrench } from "lucide-react";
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
import { Switch } from "@/components/ui/switch";
import { Textarea } from "@/components/ui/textarea";
import type { BotTool, BotToolInput, BotToolWithSecret, ToolTestResult } from "@/lib/types";

import { createTool, deleteTool, rotateToolSecret, testTool, updateTool } from "./tool-actions";

// Mirrors the backend's tool name rule.
const NAME_RE = /^[a-z][a-z0-9_]{0,63}$/;

const EXAMPLE_SCHEMA = `{
  "type": "object",
  "properties": {
    "order_id": { "type": "string", "description": "The order number, e.g. LT-1001", "maxLength": 20 }
  },
  "required": ["order_id"],
  "additionalProperties": false
}`;

const EMPTY: BotToolInput = {
  name: "",
  description: "",
  input_schema: {},
  url: "",
  timeout_seconds: 10,
  requires_user: true,
  enabled: true,
};

const VERIFY_SNIPPET = `// Node.js (Express): verify on the RAW body, before parsing JSON.
import { createHmac, timingSafeEqual } from "node:crypto";

app.post("/bot-tools/order-status", express.raw({ type: "application/json" }), (req, res) => {
  const ts = Number(req.get("X-Bot-Timestamp"));
  const expected = "v1=" + createHmac("sha256", process.env.BOT_TOOL_SECRET)
    .update(\`\${ts}.\`).update(req.body).digest("hex");
  const given = Buffer.from(req.get("X-Bot-Signature") ?? "");
  if (Math.abs(Date.now() / 1000 - ts) > 300 || given.length !== expected.length ||
      !timingSafeEqual(given, Buffer.from(expected))) return res.status(401).end();

  const { arguments: args, context } = JSON.parse(req.body);
  // Filter by context.user_id (set by the platform), never by anything in args.
  const order = db.orders.find(args.order_id, { customerId: context.user_id });
  order ? res.json(order) : res.status(404).json({ error: "Order not found" });
});`;

const REQUEST_SNIPPET = `POST <your url>
X-Bot-Timestamp: 1765280000
X-Bot-Signature: v1=<hex HMAC-SHA256(secret, "<timestamp>.<raw body>")>
X-Bot-Request-Id: <unique per call>

{"tool": "get_order_status",
 "arguments": {"order_id": "LT-1001"},          ← chosen by the model
 "context": {"user_id": "cust-42",               ← from the conversation (trusted)
             "conversation_id": "…", "bot_id": "…", "tenant_id": "…", "request_id": "…"}}`;

export function ToolsSection({
  tenantId,
  botId,
  initialTools,
}: {
  tenantId: string;
  botId: string;
  initialTools: BotTool[];
}) {
  const [tools, setTools] = useState(initialTools);
  const [editing, setEditing] = useState<BotTool | "new" | null>(null);
  const [testing, setTesting] = useState<BotTool | null>(null);
  const [deleting, setDeleting] = useState<BotTool | null>(null);
  const [rotating, setRotating] = useState<BotTool | null>(null);
  const [secret, setSecret] = useState<BotToolWithSecret | null>(null);

  const upsert = (tool: BotTool) =>
    setTools((list) =>
      (list.some((t) => t.id === tool.id) ? list.map((t) => (t.id === tool.id ? tool : t)) : [...list, tool]).sort(
        (a, b) => a.name.localeCompare(b.name),
      ),
    );

  async function toggle(tool: BotTool, enabled: boolean) {
    upsert({ ...tool, enabled });
    const result = await updateTool(tenantId, botId, tool.id, { enabled });
    if (!result.ok) {
      upsert(tool);
      toast.error(result.error);
      return;
    }
    toast.success(`${tool.name} ${enabled ? "enabled" : "disabled"}`);
  }

  async function remove() {
    const tool = deleting!;
    const result = await deleteTool(tenantId, botId, tool.id);
    if (!result.ok) {
      toast.error(result.error);
      return false;
    }
    setTools((list) => list.filter((t) => t.id !== tool.id));
    toast.success(`Tool “${tool.name}” deleted`);
  }

  async function rotate() {
    const tool = rotating!;
    const result = await rotateToolSecret(tenantId, botId, tool.id);
    if (!result.ok) {
      toast.error(result.error);
      return false;
    }
    setSecret(result.data);
  }

  return (
    <div className="flex flex-col gap-6">
      <section className="flex flex-col gap-3" aria-label="Tools">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="flex flex-col gap-1">
            <h3 className="text-sm font-medium">Tools</h3>
            <p className="text-xs text-muted-foreground">
              Endpoints on the tenant&apos;s backend the bot can call to look up live data, such as order status. The
              model only picks a tool and its arguments; the platform makes a signed request and sends the
              conversation&apos;s user ID as trusted context. Read-only lookups only.
            </p>
          </div>
          <Button type="button" variant="outline" onClick={() => setEditing("new")}>
            <Plus />
            Add tool
          </Button>
        </div>
        {tools.length === 0 ? (
          <EmptyState
            icon={Wrench}
            title="No tools yet"
            description="The bot answers from its prompt and knowledge base only. Add a tool to let it look up live data."
          />
        ) : (
          <ul className="divide-y rounded-lg border" aria-label="Tool list">
            {tools.map((tool) => (
              <li key={tool.id} className="flex flex-col gap-2 px-3 py-2.5">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <span className="flex min-w-0 items-center gap-2 text-sm font-medium">
                    <Wrench className="size-3.5 shrink-0 text-muted-foreground" />
                    <span className="font-mono">{tool.name}</span>
                    {tool.requires_user && <Badge variant="outline">Needs user</Badge>}
                    {!tool.enabled && <Badge variant="secondary">Disabled</Badge>}
                  </span>
                  <Switch
                    checked={tool.enabled}
                    onCheckedChange={(checked) => void toggle(tool, checked)}
                    aria-label={`Enable ${tool.name}`}
                  />
                </div>
                <p className="text-xs text-muted-foreground">{tool.description}</p>
                <span className="truncate font-mono text-xs text-muted-foreground" title={tool.url}>
                  POST {tool.url} · {tool.timeout_seconds}s timeout
                </span>
                <div className="flex flex-wrap gap-1">
                  <Button type="button" variant="ghost" size="sm" onClick={() => setTesting(tool)}>
                    <Play />
                    Test
                  </Button>
                  <Button type="button" variant="ghost" size="sm" onClick={() => setEditing(tool)}>
                    Edit
                  </Button>
                  <Button type="button" variant="ghost" size="sm" onClick={() => setRotating(tool)}>
                    Rotate secret
                  </Button>
                  <Button type="button" variant="ghost" size="sm" onClick={() => setDeleting(tool)}>
                    Delete
                  </Button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="flex flex-col gap-3" aria-label="Building a tool endpoint">
        <div className="flex flex-col gap-1">
          <h3 className="text-sm font-medium">Building a tool endpoint</h3>
          <p className="text-xs text-muted-foreground">
            Public HTTPS only; private and internal addresses are blocked and redirects aren&apos;t followed. Respond
            with JSON (at most 64 KB) within the timeout. Use a 4xx with a short <span className="font-mono">error</span>{" "}
            for &quot;not found&quot; so the bot can explain it. Tools marked <em>Needs user</em> are only offered in
            conversations whose chat requests include a <span className="font-mono">user_id</span>.
          </p>
        </div>
        <Snippet label="What your endpoint receives" code={REQUEST_SNIPPET} />
        <Snippet label="Verify the signature and scope by user" code={VERIFY_SNIPPET} />
      </section>

      <ToolDialog
        tool={editing}
        onClose={() => setEditing(null)}
        onSaved={(tool) => {
          upsert(tool);
          if ("signing_secret" in tool) setSecret(tool as BotToolWithSecret);
        }}
        tenantId={tenantId}
        botId={botId}
      />
      <TestDialog tool={testing} onClose={() => setTesting(null)} tenantId={tenantId} botId={botId} />
      <SecretDialog tool={secret} onClose={() => setSecret(null)} />
      <ConfirmDialog
        open={deleting !== null}
        onOpenChange={(open) => !open && setDeleting(null)}
        title={deleting ? `Delete “${deleting.name}”?` : ""}
        description="The bot stops calling this endpoint immediately. Past call logs are kept."
        confirmLabel="Delete tool"
        destructive
        onConfirm={remove}
      />
      <ConfirmDialog
        open={rotating !== null}
        onOpenChange={(open) => !open && setRotating(null)}
        title={rotating ? `Rotate the secret for “${rotating.name}”?` : ""}
        description="Requests are signed with the new secret right away. Calls fail verification until the endpoint uses it."
        confirmLabel="Rotate secret"
        onConfirm={rotate}
      />
    </div>
  );
}

function Snippet({ label, code }: { label: string; code: string }) {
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

function ToolDialog({
  tool,
  onClose,
  onSaved,
  tenantId,
  botId,
}: {
  tool: BotTool | "new" | null;
  onClose: () => void;
  onSaved: (tool: BotTool | BotToolWithSecret) => void;
  tenantId: string;
  botId: string;
}) {
  const isNew = tool === "new";
  return (
    <Dialog open={tool !== null} onOpenChange={(next) => !next && onClose()}>
      <DialogContent className="sm:max-w-xl">
        {tool !== null && (
          // Keyed so the form resets each time the dialog opens for a different tool.
          <ToolForm
            key={isNew ? "new" : tool.id}
            initial={isNew ? EMPTY : tool}
            toolId={isNew ? null : tool.id}
            onClose={onClose}
            onSaved={onSaved}
            tenantId={tenantId}
            botId={botId}
          />
        )}
      </DialogContent>
    </Dialog>
  );
}

function ToolForm({
  initial,
  toolId,
  onClose,
  onSaved,
  tenantId,
  botId,
}: {
  initial: BotToolInput;
  toolId: string | null;
  onClose: () => void;
  onSaved: (tool: BotTool | BotToolWithSecret) => void;
  tenantId: string;
  botId: string;
}) {
  const [form, setForm] = useState(initial);
  const [schemaText, setSchemaText] = useState(
    toolId ? JSON.stringify(initial.input_schema, null, 2) : EXAMPLE_SCHEMA,
  );
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [formError, setFormError] = useState<string>();
  const [pending, startTransition] = useTransition();
  const set = (patch: Partial<BotToolInput>) => {
    setForm((f) => ({ ...f, ...patch }));
    setErrors({});
    setFormError(undefined);
  };

  function submit(event: React.FormEvent) {
    event.preventDefault();
    const problems: Record<string, string> = {};
    if (!NAME_RE.test(form.name)) problems.name = "Lowercase letters, digits and underscores, starting with a letter.";
    if (!form.description.trim()) problems.description = "Tell the model when to use this tool.";
    const url = form.url.trim();
    if (!/^https?:\/\/[^/\s]+\S*$/.test(url) || url.indexOf("://") !== url.lastIndexOf("://"))
      problems.url = "Enter one full URL, e.g. https://api.example.com/bot-tools/order-status.";
    let schema: Record<string, unknown> = {};
    try {
      schema = JSON.parse(schemaText);
      if (typeof schema !== "object" || schema === null || Array.isArray(schema)) throw new Error();
    } catch {
      problems.input_schema = "Enter valid JSON, e.g. the example schema.";
    }
    if (Object.keys(problems).length) {
      setErrors(problems);
      return;
    }
    const input = { ...form, description: form.description.trim(), url: form.url.trim(), input_schema: schema };
    startTransition(async () => {
      const result = toolId
        ? await updateTool(tenantId, botId, toolId, input)
        : await createTool(tenantId, botId, input);
      if (!result.ok) {
        setErrors(result.fieldErrors ?? {});
        setFormError(result.error);
        return;
      }
      toast.success(toolId ? `Tool “${result.data.name}” saved` : `Tool “${result.data.name}” added`);
      onSaved(result.data);
      onClose();
    });
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-4">
      <DialogHeader>
        <DialogTitle>{toolId ? `Edit ${initial.name}` : "Add tool"}</DialogTitle>
        <DialogDescription>
          The model sees the name, description and input schema. The URL and signing secret never reach it.
        </DialogDescription>
      </DialogHeader>
      <div className="flex max-h-[60vh] flex-col gap-4 overflow-y-auto pr-1">
        <div className="flex flex-col gap-2">
          <Label htmlFor="tool-name">Name</Label>
          <Input
            id="tool-name"
            value={form.name}
            onChange={(e) => set({ name: e.target.value })}
            placeholder="get_order_status"
            className="font-mono"
            maxLength={64}
            autoFocus
          />
          <FieldError message={errors.name} />
        </div>
        <div className="flex flex-col gap-2">
          <Label htmlFor="tool-description">Description</Label>
          <Textarea
            id="tool-description"
            value={form.description}
            onChange={(e) => set({ description: e.target.value })}
            placeholder="Look up the status and delivery date of one of the customer's orders."
            maxLength={1024}
            rows={2}
          />
          <FieldError message={errors.description} />
        </div>
        <div className="flex flex-col gap-2">
          <Label htmlFor="tool-url">Endpoint URL</Label>
          <Input
            id="tool-url"
            value={form.url}
            onChange={(e) => set({ url: e.target.value })}
            placeholder="https://api.example.com/bot-tools/order-status"
            className="font-mono text-xs"
            maxLength={2048}
          />
          <FieldError message={errors.url} />
        </div>
        <div className="flex flex-col gap-2">
          <Label htmlFor="tool-schema">Input schema (JSON Schema)</Label>
          <Textarea
            id="tool-schema"
            value={schemaText}
            onChange={(e) => {
              setSchemaText(e.target.value);
              setErrors({});
              setFormError(undefined);
            }}
            className="font-mono text-xs"
            rows={9}
            spellCheck={false}
          />
          {errors.input_schema ? (
            <FieldError message={errors.input_schema} />
          ) : (
            <p className="text-xs text-muted-foreground">
              The arguments the model fills in. Don&apos;t include a user ID: the platform sends it as context.
            </p>
          )}
        </div>
        <div className="flex flex-wrap gap-6">
          <div className="flex flex-col gap-2">
            <Label htmlFor="tool-timeout">Timeout (seconds)</Label>
            <Input
              id="tool-timeout"
              type="number"
              min={1}
              max={30}
              value={form.timeout_seconds}
              onChange={(e) => set({ timeout_seconds: Number(e.target.value) })}
              className="w-24"
            />
            <FieldError message={errors.timeout_seconds} />
          </div>
          <div className="flex items-center gap-2 pt-6">
            <Switch
              id="tool-requires-user"
              checked={form.requires_user}
              onCheckedChange={(checked) => set({ requires_user: checked })}
            />
            <Label htmlFor="tool-requires-user">Needs a user ID</Label>
          </div>
        </div>
        {formError && <FieldError message={formError} />}
      </div>
      <DialogFooter>
        <Button type="button" variant="outline" onClick={onClose} disabled={pending}>
          Cancel
        </Button>
        <Button type="submit" disabled={pending}>
          {pending && <Loader2 className="animate-spin" />}
          {toolId ? "Save tool" : "Add tool"}
        </Button>
      </DialogFooter>
    </form>
  );
}

function SecretDialog({ tool, onClose }: { tool: BotToolWithSecret | null; onClose: () => void }) {
  return (
    <Dialog open={tool !== null} onOpenChange={(next) => !next && onClose()}>
      <DialogContent className="sm:max-w-lg">
        {tool && (
          <div className="flex flex-col gap-4">
            <DialogHeader>
              <DialogTitle>Copy the signing secret</DialogTitle>
              <DialogDescription>
                Store it on the server behind <span className="font-mono">{tool.name}</span>, e.g. as BOT_TOOL_SECRET,
                and use it to verify X-Bot-Signature on every request.
              </DialogDescription>
            </DialogHeader>
            <div className="flex items-center gap-2">
              <Input value={tool.signing_secret} readOnly className="font-mono text-xs" aria-label="Signing secret" />
              <CopyButton value={tool.signing_secret} label="Copy signing secret" />
            </div>
            <p className="flex items-start gap-2 rounded-lg border border-amber-500/40 bg-amber-500/10 p-3 text-xs">
              <AlertTriangle className="mt-0.5 size-4 shrink-0 text-amber-600" />
              This is the only time the secret is shown. If it&apos;s lost, rotate it.
            </p>
            <DialogFooter>
              <Button type="button" onClick={onClose}>
                I&apos;ve stored the secret
              </Button>
            </DialogFooter>
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
}

/** Sample arguments from the schema's properties, so the admin only fills in values. */
function sampleArguments(schema: Record<string, unknown>): string {
  const properties = (schema.properties ?? {}) as Record<string, { type?: string }>;
  const sample = Object.fromEntries(
    Object.entries(properties).map(([key, prop]) => [
      key,
      prop.type === "number" || prop.type === "integer" ? 0 : prop.type === "boolean" ? false : "",
    ]),
  );
  return JSON.stringify(sample, null, 2);
}

function TestDialog({
  tool,
  onClose,
  tenantId,
  botId,
}: {
  tool: BotTool | null;
  onClose: () => void;
  tenantId: string;
  botId: string;
}) {
  return (
    <Dialog open={tool !== null} onOpenChange={(next) => !next && onClose()}>
      <DialogContent className="sm:max-w-xl">
        {tool && <TestForm key={tool.id} tool={tool} tenantId={tenantId} botId={botId} onClose={onClose} />}
      </DialogContent>
    </Dialog>
  );
}

function TestForm({
  tool,
  tenantId,
  botId,
  onClose,
}: {
  tool: BotTool;
  tenantId: string;
  botId: string;
  onClose: () => void;
}) {
  const [argsText, setArgsText] = useState(() => sampleArguments(tool.input_schema));
  const [userId, setUserId] = useState("");
  const [error, setError] = useState<string>();
  const [result, setResult] = useState<ToolTestResult | null>(null);
  const [pending, startTransition] = useTransition();

  function run(event: React.FormEvent) {
    event.preventDefault();
    let args: Record<string, unknown>;
    try {
      args = JSON.parse(argsText);
      if (typeof args !== "object" || args === null || Array.isArray(args)) throw new Error();
    } catch {
      setError("Arguments must be a JSON object.");
      return;
    }
    setError(undefined);
    startTransition(async () => {
      const response = await testTool(tenantId, botId, tool.id, args, userId.trim() || null);
      if (!response.ok) {
        setError(response.error);
        return;
      }
      setResult(response.data);
    });
  }

  return (
    <form onSubmit={run} className="flex flex-col gap-4">
      <DialogHeader>
        <DialogTitle>
          Test <span className="font-mono">{tool.name}</span>
        </DialogTitle>
        <DialogDescription>
          Sends a real signed request with <span className="font-mono">context.test = true</span> and shows exactly
          what the model would see.
        </DialogDescription>
      </DialogHeader>
      <div className="flex flex-col gap-2">
        <Label htmlFor="test-args">Arguments</Label>
        <Textarea
          id="test-args"
          value={argsText}
          onChange={(e) => setArgsText(e.target.value)}
          className="font-mono text-xs"
          rows={5}
          spellCheck={false}
        />
      </div>
      <div className="flex flex-col gap-2">
        <Label htmlFor="test-user">User ID (context.user_id)</Label>
        <Input
          id="test-user"
          value={userId}
          onChange={(e) => setUserId(e.target.value)}
          placeholder="e.g. cust-42"
          maxLength={255}
        />
      </div>
      <FieldError message={error} />
      {result && (
        <div className="flex flex-col gap-1.5" aria-live="polite">
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <Badge variant={result.is_error ? "destructive" : "secondary"}>{result.status}</Badge>
            {result.http_status !== null && <span>HTTP {result.http_status}</span>}
            {result.latency_ms !== null && <span className="text-muted-foreground">{result.latency_ms} ms</span>}
            {result.error && <span className="text-muted-foreground">· {result.error}</span>}
          </div>
          <pre className="max-h-56 overflow-auto rounded-lg border bg-muted/40 p-3 font-mono text-xs leading-relaxed whitespace-pre-wrap">
            {result.content}
          </pre>
        </div>
      )}
      <DialogFooter>
        <Button type="button" variant="outline" onClick={onClose} disabled={pending}>
          Close
        </Button>
        <Button type="submit" disabled={pending}>
          {pending ? <Loader2 className="animate-spin" /> : <Play />}
          Send test request
        </Button>
      </DialogFooter>
    </form>
  );
}
