"use client";

import {
  BookOpen,
  Code2,
  Cpu,
  FileText,
  KeyRound,
  Loader2,
  MessageSquare,
  Plus,
  RefreshCw,
  Save,
  Settings2,
  ShieldCheck,
  Trash2,
  Wrench,
  X,
} from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";
import { toast } from "sonner";

import { ConfirmDialog } from "@/components/admin/confirm-dialog";
import { CopyButton } from "@/components/admin/copy-button";
import { EmptyState } from "@/components/admin/empty-state";
import { FieldError } from "@/components/admin/field-error";
import { type Crumb, PageHeader } from "@/components/admin/page-header";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Slider } from "@/components/ui/slider";
import { Switch } from "@/components/ui/switch";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/textarea";
import {
  type ApiKey,
  type Bot,
  type BotConfig,
  type BotDocument,
  type BotInput,
  type BotTool,
  DEFAULT_BOT_CONFIG,
  EMBEDDING_MODELS,
  type EmbeddingProvider,
  type KnowledgeProfile,
  PROVIDER_LABELS,
  type Provider,
  type Tenant,
} from "@/lib/types";
import { cn } from "@/lib/utils";

import { createBot, deleteBot, rotateBotKey, updateBot } from "./actions";
import { ApiAccess, Snippet } from "./api-access";
import { DocumentsSection } from "./documents-section";
import { KnowledgeProfilePicker } from "./knowledge-profile-picker";
import { TestSearch } from "./test-search";
import { ToolsSection } from "./tools-section";
import { WidgetPreview } from "./widget-preview";

const TABS = [
  {
    value: "general",
    label: "General",
    icon: Settings2,
    description: "Name, internal note and whether the bot answers visitors.",
    fields: ["name", "description", "status"],
  },
  {
    value: "model",
    label: "Model",
    icon: Cpu,
    description: "The provider and model that write replies, and how they behave.",
    fields: ["config.model"],
  },
  {
    value: "widget",
    label: "Widget",
    icon: MessageSquare,
    description: "How the chat widget looks on the tenant's website.",
    fields: ["config.widget"],
  },
  {
    value: "embed",
    label: "Embed",
    icon: Code2,
    description: "Put the chat widget on the tenant's website.",
    fields: ["config.embed"],
  },
  {
    value: "knowledge",
    label: "Knowledge",
    icon: BookOpen,
    description: "Documents the bot answers from, and how they're searched.",
    fields: ["config.rag"],
  },
  {
    value: "tools",
    label: "Tools",
    icon: Wrench,
    description: "Endpoints on the tenant's site the bot can call for live data.",
    fields: [],
  },
  {
    value: "api",
    label: "API",
    icon: KeyRound,
    description: "Keys and examples for calling this bot from a client's backend.",
    fields: [],
  },
] as const;


// Suggestions only; any model ID the provider accepts can be typed. The first entry is the default
// applied when switching provider.
const MODEL_SUGGESTIONS: Record<BotConfig["model"]["provider"], string[]> = {
  anthropic: ["claude-sonnet-5-5", "claude-opus-5-5", "claude-haiku-4-5"],
  openai: ["gpt-6.1-terra", "gpt-6.2-sol", "gpt-6-luna", "gpt-5-nano"],
  google: ["gemini-4-hydrogen", "gemini-4-neon", "gemini-4-carbon", "gemini-3.5-flash-lite"],
  xai: ["grok-4.7", "grok-4.3", "grok-4.20-0309-non-reasoning"],
};
const BOT_STATUSES = { active: "Active", inactive: "Inactive" };
const POSITIONS = { "bottom-right": "Bottom right", "bottom-left": "Bottom left" };

// Mirrors the backend's allowed_domains validation.
const DOMAIN_RE = /^(\*\.)?[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)*(:\d{1,5})?$/;

const sliderValue = (value: number | readonly number[]) => (Array.isArray(value) ? value[0] : value) as number;

/** Empty optional strings are sent as null, matching the API's "not set". */
function normalize(input: BotInput): BotInput {
  return {
    ...input,
    name: input.name.trim(),
    description: input.description?.trim() || null,
    config: {
      ...input.config,
      widget: {
        ...input.config.widget,
        display_name: input.config.widget.display_name?.trim() || null,
        avatar_url: input.config.widget.avatar_url?.trim() || null,
      },
    },
  };
}

export function BotEditor({
  tenant,
  bot,
  configuredProviders,
  documents = [],
  profiles,
  apiKeys = [],
  tools = [],
  apiUrl = "",
  paths,
  crumbs: parentCrumbs,
  canEditKeys,
}: {
  tenant: Tenant;
  bot?: Bot;
  /** The bot's uploaded documents (edit mode only). */
  documents?: BotDocument[];
  /** Knowledge profile presets from the backend. */
  profiles: KnowledgeProfile[];
  /** Chat API keys (edit mode only). */
  apiKeys?: ApiKey[];
  /** Tools the bot can call (edit mode only). */
  tools?: BotTool[];
  /** Backend URL shown in integration examples. */
  apiUrl?: string;
  /** Providers this tenant has stored an API key for. A bot can only be active with a key. */
  configuredProviders: Provider[];
  /** Where this console keeps things: the admin console (/admin/tenants/<id>) or the tenant's own (/dashboard). */
  paths: {
    /** Bot pages live at `${base}/bots/<id>`. */
    base: string;
    /** The bot list, shown after deleting a bot. */
    bots: string;
    /** The provider keys page. */
    keys: string;
  };
  /** Breadcrumbs before this bot's name. */
  crumbs: Crumb[];
  /** Whether the viewer can add provider keys (tenant owners only). */
  canEditKeys: boolean;
}) {
  const router = useRouter();
  const editing = Boolean(bot);
  const hasKeyFor = (provider: Provider) => configuredProviders.includes(provider);
  const initial: BotInput = bot
    ? { name: bot.name, description: bot.description, status: bot.status, config: bot.config }
    : {
        name: "",
        description: null,
        status: hasKeyFor(DEFAULT_BOT_CONFIG.model.provider) ? "active" : "inactive",
        config: DEFAULT_BOT_CONFIG,
      };

  const [form, setForm] = useState<BotInput>(initial);
  const [saved, setSaved] = useState<BotInput>(initial);
  const [publicKey, setPublicKey] = useState(bot?.public_key);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [tab, setTab] = useState<string>("general");
  const [domainDraft, setDomainDraft] = useState("");
  const [domainError, setDomainError] = useState<string>();
  const [confirm, setConfirm] = useState<"rotate" | "delete" | null>(null);
  const [saving, startSaving] = useTransition();
  const [documentsReload, setDocumentsReload] = useState(0);

  const dirty = JSON.stringify(normalize(form)) !== JSON.stringify(normalize(saved));
  const current = TABS.find((t) => t.value === tab) ?? TABS[0];
  const provider = form.config.model.provider;
  const missingKey = !hasKeyFor(provider);
  const embeddingProvider = form.config.rag.embedding_provider;
  // Settings that change how documents are chunked or embedded; saving them re-processes documents.
  const processingKey = (rag: BotConfig["rag"]) => `${rag.embedding_provider}|${rag.chunk_size}|${rag.chunk_overlap}`;
  const processingChanged = editing && processingKey(form.config.rag) !== processingKey(saved.config.rag);
  const err = (path: string) => errors[path];
  const tabHasError = (fields: readonly string[]) =>
    Object.keys(errors).some((path) => fields.some((f) => path === f || path.startsWith(`${f}.`)));

  function set<K extends keyof BotInput>(key: K, value: BotInput[K]) {
    setForm((f) => ({ ...f, [key]: value }));
  }
  function setSection<S extends keyof BotConfig>(section: S, patch: Partial<BotConfig[S]>) {
    setForm((f) => ({ ...f, config: { ...f.config, [section]: { ...f.config[section], ...patch } } }));
  }

  function addDomain() {
    const domain = domainDraft.trim().toLowerCase();
    if (!domain) return;
    if (!DOMAIN_RE.test(domain)) {
      setDomainError("Use a hostname like example.com, *.example.com or localhost:3000 (no https:// or paths).");
      return;
    }
    const domains = form.config.embed.allowed_domains;
    if (!domains.includes(domain)) setSection("embed", { allowed_domains: [...domains, domain] });
    setDomainDraft("");
    setDomainError(undefined);
  }

  function save() {
    const input = normalize(form);
    startSaving(async () => {
      const result = editing ? await updateBot(tenant.id, bot!.id, input) : await createBot(tenant.id, input);
      if (!result.ok) {
        const fieldErrors = result.fieldErrors ?? {};
        setErrors(fieldErrors);
        const firstBad = TABS.find((t) => Object.keys(fieldErrors).some((p) => t.fields.some((f) => p.startsWith(f))));
        if (firstBad) setTab(firstBad.value);
        toast.error(result.error);
        return;
      }
      setErrors({});
      if (editing) {
        const next = { name: result.data.name, description: result.data.description, status: result.data.status, config: result.data.config };
        const reembedding = processingKey(next.config.rag) !== processingKey(saved.config.rag);
        setForm(next);
        setSaved(next);
        toast.success(reembedding ? "Bot saved. Documents are being re-processed with the new settings." : "Bot saved");
        if (reembedding) setDocumentsReload((n) => n + 1);
      } else {
        toast.success(`Bot “${result.data.name}” created`);
        router.push(`${paths.base}/bots/${result.data.id}`);
      }
    });
  }

  async function rotate() {
    const result = await rotateBotKey(tenant.id, bot!.id);
    if (!result.ok) {
      toast.error(result.error);
      return false;
    }
    setPublicKey(result.data.public_key);
    toast.success("New public key issued");
  }

  async function remove() {
    const result = await deleteBot(tenant.id, bot!.id, paths.bots);
    if (!result.ok) {
      toast.error(result.error);
      return false;
    }
    toast.success(`Bot “${bot!.name}” deleted`);
  }

  const crumbs: Crumb[] = [...parentCrumbs, { label: editing ? bot!.name : "New bot" }];
  const keysLink = (text: string) => (
    <Link href={paths.keys} className="font-medium text-foreground underline underline-offset-4">
      {text}
    </Link>
  );

  return (
    <>
      <PageHeader
        crumbs={crumbs}
        title={editing ? form.name || bot!.name : "New bot"}
        description={editing ? `Bot for ${tenant.name}` : `Create a bot for ${tenant.name}. You can change everything later.`}
        actions={
          <>
            {editing && (
              <Button variant="destructive" onClick={() => setConfirm("delete")} disabled={saving}>
                <Trash2 />
                Delete
              </Button>
            )}
            {/* Edits are saved from the bar that appears at the bottom once something changes. */}
            {!editing && (
              <Button onClick={save} disabled={saving}>
                {saving ? <Loader2 className="animate-spin" /> : <Save />}
                Create bot
              </Button>
            )}
          </>
        }
      />

      {missingKey && (
        <Alert>
          <KeyRound />
          <AlertTitle>No {PROVIDER_LABELS[provider]} API key for {tenant.name}</AlertTitle>
          <AlertDescription>
            <p>
              This bot can be saved as inactive, but it can&apos;t be activated until the key is added.{" "}
              {canEditKeys ? (
                <>{keysLink("Add it on the Provider keys page")}.</>
              ) : (
                <>Provider keys are added by the tenant&apos;s owners ({keysLink("see which are set")}).</>
              )}
            </p>
          </AlertDescription>
        </Alert>
      )}

      <Tabs
        value={tab}
        onValueChange={(v) => setTab(String(v))}
        orientation="vertical"
        className="flex-col gap-6 lg:flex-row lg:items-start"
      >
        <TabsList
          aria-label="Bot settings"
          className="h-auto! w-full shrink-0 flex-row! justify-start gap-1 overflow-x-auto bg-transparent p-0 ring-0 lg:sticky lg:top-20 lg:w-48 lg:flex-col!"
        >
          {TABS.map((t) => (
            <TabsTrigger
              key={t.value}
              value={t.value}
              className="h-8 w-auto! flex-none justify-start gap-2 px-2.5 text-muted-foreground data-active:bg-muted data-active:text-foreground data-active:shadow-none lg:w-full!"
            >
              <t.icon />
              {t.label}
              {tabHasError(t.fields) && (
                <span className="ml-auto size-1.5 rounded-full bg-destructive" aria-label="has errors" />
              )}
            </TabsTrigger>
          ))}
        </TabsList>

        <div
          className={
            tab === "widget"
              ? "grid min-w-0 flex-1 items-start gap-6 xl:grid-cols-[minmax(0,1fr)_320px]"
              : "min-w-0 flex-1"
          }
        >
          <Card>
            <CardHeader className="border-b">
              <CardTitle>{current.label}</CardTitle>
              <CardDescription>{current.description}</CardDescription>
            </CardHeader>
            <CardContent>
              {/* ---------- General ---------- */}
              <TabsContent value="general" className="flex flex-col gap-5">
                <Field label="Name" htmlFor="bot-name" error={err("name")}>
                  <Input
                    id="bot-name"
                    value={form.name}
                    onChange={(e) => set("name", e.target.value)}
                    placeholder="Support assistant"
                    aria-invalid={!!err("name")}
                  />
                </Field>
                <Field label="Description" htmlFor="bot-description" error={err("description")} hint="Internal note, not shown to visitors.">
                  <Textarea
                    id="bot-description"
                    value={form.description ?? ""}
                    onChange={(e) => set("description", e.target.value)}
                    rows={3}
                  />
                </Field>
                <Field label="Status" error={err("status")} hint="Inactive bots keep their settings but won't answer visitors.">
                  <Select items={BOT_STATUSES} value={form.status} onValueChange={(v) => v && set("status", v as BotInput["status"])}>
                    <SelectTrigger className="w-48">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      {Object.entries(BOT_STATUSES).map(([value, label]) => (
                        <SelectItem key={value} value={value} disabled={value === "active" && missingKey}>
                          {label}
                          {value === "active" && missingKey && " (needs API key)"}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </Field>
              </TabsContent>

              {/* ---------- Model ---------- */}
              <TabsContent value="model" className="flex flex-col gap-5">
                <div className="grid gap-5 sm:grid-cols-2">
                  <Field label="Provider" error={err("config.model.provider")}>
                    <Select
                      items={PROVIDER_LABELS}
                      value={form.config.model.provider}
                      onValueChange={(v) => {
                        if (!v || v === form.config.model.provider) return;
                        const next = v as Provider;
                        // A model ID from another provider would never work, so switch to this provider's default.
                        setSection("model", { provider: next, model: MODEL_SUGGESTIONS[next][0] });
                        if (!hasKeyFor(next) && form.status === "active") {
                          set("status", "inactive");
                          toast.info(`Set to inactive: this tenant has no ${PROVIDER_LABELS[next]} API key.`);
                        }
                      }}
                    >
                      <SelectTrigger className="w-full">
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        {Object.entries(PROVIDER_LABELS).map(([value, label]) => (
                          <SelectItem key={value} value={value}>
                            {label}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </Field>
                  <Field label="Model" htmlFor="bot-model" error={err("config.model.model")}>
                    <Input
                      id="bot-model"
                      list="model-suggestions"
                      value={form.config.model.model}
                      onChange={(e) => setSection("model", { model: e.target.value })}
                      className="font-mono"
                      aria-invalid={!!err("config.model.model")}
                    />
                    <datalist id="model-suggestions">
                      {MODEL_SUGGESTIONS[form.config.model.provider].map((m) => (
                        <option key={m} value={m} />
                      ))}
                    </datalist>
                  </Field>
                </div>
                <Field
                  label="System prompt"
                  htmlFor="bot-prompt"
                  error={err("config.model.system_prompt")}
                  hint={`${form.config.model.system_prompt.length.toLocaleString()} / 20,000 characters`}
                >
                  <Textarea
                    id="bot-prompt"
                    value={form.config.model.system_prompt}
                    onChange={(e) => setSection("model", { system_prompt: e.target.value })}
                    rows={8}
                    className="font-mono text-sm"
                  />
                </Field>
                <div className="grid gap-5 sm:grid-cols-2">
                  <Field
                    label={`Temperature · ${form.config.model.temperature.toFixed(2)}`}
                    error={err("config.model.temperature")}
                    hint="Lower is more focused, higher is more creative."
                  >
                    <Slider
                      min={0}
                      max={1}
                      step={0.05}
                      value={[form.config.model.temperature]}
                      onValueChange={(v) => setSection("model", { temperature: sliderValue(v) })}
                      className="py-2"
                    />
                  </Field>
                  <Field label="Max tokens" htmlFor="bot-max-tokens" error={err("config.model.max_tokens")} hint="Upper limit for each reply (1–64,000).">
                    <Input
                      id="bot-max-tokens"
                      type="number"
                      min={1}
                      max={64000}
                      value={Number.isFinite(form.config.model.max_tokens) ? form.config.model.max_tokens : ""}
                      onChange={(e) => setSection("model", { max_tokens: e.target.valueAsNumber })}
                      aria-invalid={!!err("config.model.max_tokens")}
                    />
                  </Field>
                </div>
              </TabsContent>

              {/* ---------- Widget ---------- */}
              <TabsContent value="widget" className="flex flex-col gap-5">
                <Field label="Display name" htmlFor="bot-display-name" error={err("config.widget.display_name")} hint="Shown in the widget header. Defaults to the bot name.">
                  <Input
                    id="bot-display-name"
                    value={form.config.widget.display_name ?? ""}
                    onChange={(e) => setSection("widget", { display_name: e.target.value })}
                    placeholder={form.name || "Bot name"}
                  />
                </Field>
                <Field label="Welcome message" htmlFor="bot-welcome" error={err("config.widget.welcome_message")}>
                  <Textarea
                    id="bot-welcome"
                    value={form.config.widget.welcome_message}
                    onChange={(e) => setSection("widget", { welcome_message: e.target.value })}
                    rows={3}
                  />
                </Field>
                <div className="grid gap-5 sm:grid-cols-2">
                  <Field label="Primary colour" htmlFor="bot-color" error={err("config.widget.primary_color")}>
                    <div className="flex items-center gap-2">
                      <input
                        type="color"
                        aria-label="Pick colour"
                        value={/^#[0-9a-f]{6}$/i.test(form.config.widget.primary_color) ? form.config.widget.primary_color : "#2563eb"}
                        onChange={(e) => setSection("widget", { primary_color: e.target.value })}
                        className="h-8 w-10 cursor-pointer rounded-md border bg-transparent p-0.5"
                      />
                      <Input
                        id="bot-color"
                        value={form.config.widget.primary_color}
                        onChange={(e) => setSection("widget", { primary_color: e.target.value })}
                        className="font-mono"
                        aria-invalid={!!err("config.widget.primary_color")}
                      />
                    </div>
                  </Field>
                  <Field label="Position" error={err("config.widget.position")}>
                    <Select
                      items={POSITIONS}
                      value={form.config.widget.position}
                      onValueChange={(v) => v && setSection("widget", { position: v as BotConfig["widget"]["position"] })}
                    >
                      <SelectTrigger className="w-full">
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        {Object.entries(POSITIONS).map(([value, label]) => (
                          <SelectItem key={value} value={value}>
                            {label}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </Field>
                </div>
                <Field label="Avatar URL" htmlFor="bot-avatar" error={err("config.widget.avatar_url")} hint="Optional. Square image, served over HTTPS.">
                  <Input
                    id="bot-avatar"
                    type="url"
                    value={form.config.widget.avatar_url ?? ""}
                    onChange={(e) => setSection("widget", { avatar_url: e.target.value })}
                    placeholder="https://…"
                    aria-invalid={!!err("config.widget.avatar_url")}
                  />
                </Field>
              </TabsContent>

              {/* ---------- Embed ---------- */}
              <TabsContent value="embed" className="flex flex-col gap-6">
                <EmbedStatus
                  editing={editing}
                  active={saved.status === "active"}
                  domains={saved.config.embed.allowed_domains.length}
                />

                {editing && publicKey && (
                  <section className="flex flex-col gap-2" aria-label="Install">
                    <Snippet
                      label="Install code"
                      code={`<script src="${apiUrl}/widget.js" data-bot="${publicKey}" async></script>`}
                    />
                    <p className="text-xs text-muted-foreground">
                      Paste it before <code className="font-mono">&lt;/body&gt;</code> on every page where the chat should
                      appear. It loads the look from the Widget tab, so changes there go live without touching the site.
                    </p>
                  </section>
                )}

                <Field
                  label="Allowed domains"
                  error={domainError ?? err("config.embed.allowed_domains")}
                  hint="Only these sites can load the widget. Use *.example.com for subdomains, and add a port for local testing (localhost:3000). Leave empty to turn the widget off."
                >
                  <div className="flex gap-2">
                    <Input
                      value={domainDraft}
                      onChange={(e) => {
                        setDomainDraft(e.target.value);
                        setDomainError(undefined);
                      }}
                      onKeyDown={(e) => {
                        if (e.key === "Enter") {
                          e.preventDefault();
                          addDomain();
                        }
                      }}
                      placeholder="example.com"
                      className="font-mono"
                      aria-label="Domain to allow"
                    />
                    <Button type="button" variant="outline" onClick={addDomain}>
                      <Plus />
                      Add
                    </Button>
                  </div>
                  {form.config.embed.allowed_domains.length > 0 && (
                    <ul className="flex flex-wrap gap-2 pt-1">
                      {form.config.embed.allowed_domains.map((domain) => (
                        <li key={domain}>
                          <Badge variant="secondary" className="gap-1 py-0.5 pr-1 font-mono">
                            {domain}
                            <button
                              type="button"
                              aria-label={`Remove ${domain}`}
                              className="rounded-sm p-0.5 hover:bg-foreground/10"
                              onClick={() =>
                                setSection("embed", {
                                  allowed_domains: form.config.embed.allowed_domains.filter((d) => d !== domain),
                                })
                              }
                            >
                              <X className="size-3" />
                            </button>
                          </Badge>
                        </li>
                      ))}
                    </ul>
                  )}
                </Field>

                <Field
                  label="Daily message limit"
                  htmlFor="daily-limit"
                  error={err("config.embed.daily_message_limit")}
                  hint="Visitor messages per day (UTC) across all widget chats. Caps what anonymous visitors can spend of the tenant's model quota."
                >
                  <Input
                    id="daily-limit"
                    type="number"
                    min={1}
                    max={100000}
                    className="max-w-40"
                    value={form.config.embed.daily_message_limit}
                    onChange={(e) => setSection("embed", { daily_message_limit: e.target.valueAsNumber || 0 })}
                  />
                </Field>

                <Alert>
                  <ShieldCheck />
                  <AlertTitle>Visitors are anonymous</AlertTitle>
                  <AlertDescription>
                    The widget runs in visitors&apos; browsers, so it can&apos;t know who is signed in. It only offers
                    tools that don&apos;t need a signed-in user, and each browser can only see its own chats. For
                    account-specific help (orders, bookings), call the bot from the tenant&apos;s backend via the API tab.
                  </AlertDescription>
                </Alert>

                <div className="flex flex-col gap-2">
                  <Label>Public key</Label>
                  {editing && publicKey ? (
                    <>
                      <div className="flex items-center gap-2">
                        <Input value={publicKey} readOnly className="font-mono" aria-label="Public key" />
                        <CopyButton value={publicKey} label="Copy public key" />
                        <Button type="button" variant="outline" onClick={() => setConfirm("rotate")}>
                          <RefreshCw />
                          Rotate
                        </Button>
                      </div>
                      <p className="text-xs text-muted-foreground">
                        Identifies this bot to the widget. It&apos;s public by design; rotating it breaks the install
                        code on every site until it&apos;s updated.
                      </p>
                    </>
                  ) : (
                    <p className="text-sm text-muted-foreground">Generated when the bot is created.</p>
                  )}
                </div>
              </TabsContent>

              {/* ---------- Knowledge ---------- */}
              <TabsContent value="knowledge" className="flex flex-col gap-6">
                <Field
                  label="Embedding provider"
                  error={err("config.rag.embedding_provider")}
                  hint={
                    hasKeyFor(embeddingProvider)
                      ? `Documents and questions are embedded with ${EMBEDDING_MODELS[embeddingProvider]} using the tenant's key. Changing it re-embeds all documents.`
                      : undefined
                  }
                >
                  <Select
                    items={{ openai: PROVIDER_LABELS.openai, google: PROVIDER_LABELS.google }}
                    value={embeddingProvider}
                    onValueChange={(v) => v && setSection("rag", { embedding_provider: v as EmbeddingProvider })}
                  >
                    <SelectTrigger className="w-56">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      {(["openai", "google"] as const).map((p) => (
                        <SelectItem key={p} value={p}>
                          {PROVIDER_LABELS[p]}
                          {!hasKeyFor(p) && " (no key)"}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                  {!hasKeyFor(embeddingProvider) && (
                    <p className="text-xs text-amber-600 dark:text-amber-500">
                      There&apos;s no {PROVIDER_LABELS[embeddingProvider]} API key yet, so documents can&apos;t be embedded
                      (Anthropic and xAI don&apos;t offer embeddings).{" "}
                      {canEditKeys ? "Add an OpenAI or Gemini key on the " : "An owner needs to add an OpenAI or Gemini key on the "}
                      <Link href={paths.keys} className="underline underline-offset-4">
                        Provider keys page
                      </Link>
                      .
                    </p>
                  )}
                </Field>
                <KnowledgeProfilePicker
                  profiles={profiles}
                  rag={form.config.rag}
                  onSelect={(profile) => setSection("rag", { profile: profile.id, ...profile.settings })}
                />
                {editing ? (
                  <DocumentsSection
                    tenantId={tenant.id}
                    botId={bot!.id}
                    initialDocuments={documents}
                    reloadSignal={documentsReload}
                  />
                ) : (
                  <EmptyState
                    icon={FileText}
                    title="Create the bot first"
                    description="Documents can be uploaded once the bot is saved."
                  />
                )}
                <div className="flex items-start justify-between gap-4 rounded-lg border p-4">
                  <div className="flex flex-col gap-1">
                    <Label htmlFor="rag-enabled">Use knowledge base</Label>
                    <p className="text-xs text-muted-foreground">
                      Search this bot&apos;s documents for every message and answer from the best matches. When
                      off, the bot answers from its prompt and tools only.
                    </p>
                  </div>
                  <Switch
                    id="rag-enabled"
                    checked={form.config.rag.enabled}
                    onCheckedChange={(checked) => setSection("rag", { enabled: checked })}
                  />
                </div>
                <section className="flex flex-col gap-5" aria-label="Search settings">
                  <h3 className="text-sm font-medium">Search settings</h3>
                  <div className="grid gap-6 sm:grid-cols-2">
                    <Field
                      label={`Results to retrieve · ${form.config.rag.top_k}`}
                      error={err("config.rag.top_k")}
                      hint="How many document chunks to include (1–20)."
                    >
                      <Slider
                        min={1}
                        max={20}
                        step={1}
                        value={[form.config.rag.top_k]}
                        onValueChange={(v) => setSection("rag", { top_k: sliderValue(v) })}
                        className="py-2"
                      />
                    </Field>
                    <Field
                      label={`Minimum similarity · ${form.config.rag.min_similarity.toFixed(2)}`}
                      error={err("config.rag.min_similarity")}
                      hint="Ignore chunks less relevant than this. Check typical scores with Test search."
                    >
                      <Slider
                        min={0}
                        max={1}
                        step={0.05}
                        value={[form.config.rag.min_similarity]}
                        onValueChange={(v) => setSection("rag", { min_similarity: sliderValue(v) })}
                        className="py-2"
                      />
                    </Field>
                  </div>
                  <div className="grid gap-6 sm:grid-cols-2">
                    <div className="flex items-start justify-between gap-4 rounded-lg border p-3">
                      <div className="flex flex-col gap-1">
                        <Label htmlFor="rag-hybrid">Hybrid search</Label>
                        <p className="text-xs text-muted-foreground">
                          Also match exact words such as model names, trims and stock numbers. Exact matches are kept even
                          below the similarity threshold.
                        </p>
                      </div>
                      <Switch
                        id="rag-hybrid"
                        checked={form.config.rag.hybrid_search}
                        onCheckedChange={(checked) => setSection("rag", { hybrid_search: checked })}
                      />
                    </div>
                    <Field
                      label="Surrounding context"
                      error={err("config.rag.context_window")}
                      hint="Include neighbouring passages with each result, so long explanations aren't cut off."
                    >
                      <Select
                        items={{ "0": "Off", "1": "1 passage each side", "2": "2 passages each side" }}
                        value={String(form.config.rag.context_window)}
                        onValueChange={(v) => v && setSection("rag", { context_window: Number(v) })}
                      >
                        <SelectTrigger className="w-full" aria-label="Surrounding context">
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="0">Off</SelectItem>
                          <SelectItem value="1">1 passage each side</SelectItem>
                          <SelectItem value="2">2 passages each side</SelectItem>
                        </SelectContent>
                      </Select>
                    </Field>
                  </div>
                </section>

                <section className="flex flex-col gap-4" aria-label="Chunking">
                  <div className="flex flex-col gap-1">
                    <h3 className="text-sm font-medium">Chunking</h3>
                    <p className="text-xs text-muted-foreground">
                      How documents are split before embedding. Changing these re-processes all of this bot&apos;s
                      documents (a new embedding run on the tenant&apos;s key).
                    </p>
                  </div>
                  <div className="grid gap-6 sm:grid-cols-2">
                    <Field
                      label="Chunk size (characters)"
                      htmlFor="rag-chunk-size"
                      error={err("config.rag.chunk_size")}
                      hint="300–3,000. Smaller is more precise; larger keeps more context together."
                    >
                      <Input
                        id="rag-chunk-size"
                        type="number"
                        min={300}
                        max={3000}
                        step={100}
                        value={Number.isFinite(form.config.rag.chunk_size) ? form.config.rag.chunk_size : ""}
                        onChange={(e) => setSection("rag", { chunk_size: e.target.valueAsNumber })}
                        aria-invalid={!!err("config.rag.chunk_size")}
                      />
                    </Field>
                    <Field
                      label="Overlap (characters)"
                      htmlFor="rag-chunk-overlap"
                      error={err("config.rag.chunk_overlap") ?? err("config.rag")}
                      hint="Text repeated between neighbouring chunks. At most half the chunk size."
                    >
                      <Input
                        id="rag-chunk-overlap"
                        type="number"
                        min={0}
                        max={600}
                        step={50}
                        value={Number.isFinite(form.config.rag.chunk_overlap) ? form.config.rag.chunk_overlap : ""}
                        onChange={(e) => setSection("rag", { chunk_overlap: e.target.valueAsNumber })}
                        aria-invalid={!!(err("config.rag.chunk_overlap") ?? err("config.rag"))}
                      />
                    </Field>
                  </div>
                </section>

                {editing && (
                  <TestSearch
                    tenantId={tenant.id}
                    botId={bot!.id}
                    topK={form.config.rag.top_k}
                    minSimilarity={form.config.rag.min_similarity}
                    hybridSearch={form.config.rag.hybrid_search}
                    contextWindow={form.config.rag.context_window}
                    disabledReason={
                      processingChanged
                        ? "Save first: changed chunking or embedding settings re-process documents before search can use them."
                        : !hasKeyFor(embeddingProvider)
                          ? `Add a ${PROVIDER_LABELS[embeddingProvider]} API key for this tenant to search.`
                          : undefined
                    }
                  />
                )}
              </TabsContent>
              {/* ---------- Tools ---------- */}
              <TabsContent value="tools">
                {editing ? (
                  <ToolsSection tenantId={tenant.id} botId={bot!.id} initialTools={tools} />
                ) : (
                  <EmptyState
                    icon={Wrench}
                    title="Create the bot first"
                    description="Tools can be added once the bot is saved."
                  />
                )}
              </TabsContent>
              {/* ---------- API ---------- */}
              <TabsContent value="api">
                {editing ? (
                  <ApiAccess tenantId={tenant.id} botId={bot!.id} initialKeys={apiKeys} apiUrl={apiUrl} />
                ) : (
                  <EmptyState
                    icon={KeyRound}
                    title="Create the bot first"
                    description="API keys for client apps can be created once the bot is saved."
                  />
                )}
              </TabsContent>
            </CardContent>
          </Card>

          {tab === "widget" && (
            <aside className="flex flex-col gap-2 xl:sticky xl:top-20">
              <div className="text-sm font-medium">Live preview</div>
              <WidgetPreview botName={form.name} widget={form.config.widget} />
            </aside>
          )}
        </div>
      </Tabs>

      {editing && dirty && (
        <div className="sticky bottom-4 z-20 mx-auto flex w-full max-w-xl animate-in items-center justify-between gap-3 rounded-xl border bg-background/90 py-2 pr-2 pl-4 shadow-lg backdrop-blur-md fade-in slide-in-from-bottom-2">
          <span className="text-sm text-muted-foreground">
            {processingChanged ? "Unsaved changes · documents will be re-processed" : "You have unsaved changes"}
          </span>
          <div className="flex gap-2">
            <Button
              variant="ghost"
              onClick={() => {
                setForm(saved);
                setErrors({});
              }}
              disabled={saving}
            >
              Discard
            </Button>
            <Button onClick={save} disabled={saving}>
              {saving ? <Loader2 className="animate-spin" /> : <Save />}
              Save changes
            </Button>
          </div>
        </div>
      )}

      {editing && (
        <>
          <ConfirmDialog
            open={confirm === "rotate"}
            onOpenChange={(open) => !open && setConfirm(null)}
            title="Rotate public key?"
            description="Websites using the current key will stop loading this bot until they're updated with the new one."
            confirmLabel="Rotate key"
            onConfirm={rotate}
          />
          <ConfirmDialog
            open={confirm === "delete"}
            onOpenChange={(open) => !open && setConfirm(null)}
            title={`Delete ${bot!.name}?`}
            description="The bot is removed from the admin console and its public key stops working."
            confirmLabel="Delete bot"
            destructive
            onConfirm={remove}
          />
        </>
      )}
    </>
  );
}

function EmbedStatus({ editing, active, domains }: { editing: boolean; active: boolean; domains: number }) {
  const [tone, title, detail] = !editing
    ? (["off", "Not installed yet", "Create the bot to get its install code."] as const)
    : domains === 0
      ? (["off", "Widget is off", "Add at least one website below, then save, to turn it on."] as const)
      : !active
        ? (["warn", "Widget is hidden", "The bot is inactive. Activate it on the General tab to show the widget."] as const)
        : ([
            "on",
            "Widget is live",
            `Allowed on ${domains} ${domains === 1 ? "website" : "websites"}. Visitors can chat as soon as the code is installed.`,
          ] as const);
  return (
    <div className="flex items-start gap-3 rounded-lg border bg-muted/30 p-3">
      <span
        className={cn(
          "mt-1.5 size-2 shrink-0 rounded-full",
          tone === "on" ? "bg-emerald-500" : tone === "warn" ? "bg-amber-500" : "bg-muted-foreground/40",
        )}
        aria-hidden
      />
      <div className="flex flex-col gap-0.5">
        <span className="text-sm font-medium">{title}</span>
        <span className="text-xs text-muted-foreground">{detail}</span>
      </div>
    </div>
  );
}

function Field({
  label,
  htmlFor,
  error,
  hint,
  children,
}: {
  label: string;
  htmlFor?: string;
  error?: string;
  hint?: string;
  children: React.ReactNode;
}) {
  return (
    <div className="flex flex-col gap-2">
      <Label htmlFor={htmlFor}>{label}</Label>
      {children}
      {error ? <FieldError message={error} /> : hint && <p className="text-xs text-muted-foreground">{hint}</p>}
    </div>
  );
}
