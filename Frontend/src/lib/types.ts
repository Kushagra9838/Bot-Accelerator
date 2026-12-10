// Shapes returned by the FastAPI backend. Safe to import from client components.

export type Page<T> = { items: T[]; total: number; limit: number; offset: number };

export type TenantStatus = "active" | "suspended";
export type Tenant = {
  id: string;
  name: string;
  slug: string;
  contact_email: string | null;
  status: TenantStatus;
  created_at: string;
  updated_at: string;
};
export type TenantInput = {
  name: string;
  slug?: string;
  contact_email: string | null;
  status: TenantStatus;
};

export type BotStatus = "active" | "inactive";
export type Provider = "anthropic" | "openai" | "google" | "xai";
export const PROVIDER_LABELS: Record<Provider, string> = {
  anthropic: "Anthropic",
  openai: "OpenAI",
  google: "Google Gemini",
  xai: "xAI Grok",
};

/** Whether a tenant has stored its own key for a provider. The key itself is never sent to the frontend. */
export type ProviderKeyStatus = {
  provider: Provider;
  configured: boolean;
  key_hint: string | null;
  updated_at: string | null;
};
export type WidgetPosition = "bottom-right" | "bottom-left";

export type BotConfig = {
  model: { provider: Provider; model: string; system_prompt: string; temperature: number; max_tokens: number };
  widget: {
    display_name: string | null;
    welcome_message: string;
    primary_color: string;
    avatar_url: string | null;
    position: WidgetPosition;
  };
  embed: { allowed_domains: string[]; daily_message_limit: number };
  rag: {
    enabled: boolean;
    embedding_provider: EmbeddingProvider;
    profile: KnowledgeProfileId;
    chunk_size: number;
    chunk_overlap: number;
    top_k: number;
    min_similarity: number;
    hybrid_search: boolean;
    context_window: number;
  };
};

/** Anthropic and xAI have no embeddings API, so knowledge uses OpenAI or Gemini embeddings. */
export type EmbeddingProvider = "openai" | "google";
export const EMBEDDING_MODELS: Record<EmbeddingProvider, string> = {
  openai: "text-embedding-3-small",
  google: "gemini-embedding-2",
};

export type Bot = {
  id: string;
  tenant_id: string;
  name: string;
  description: string | null;
  status: BotStatus;
  public_key: string;
  config: BotConfig;
  created_at: string;
  updated_at: string;
};
export type BotInput = Pick<Bot, "name" | "description" | "status" | "config">;

/** Same defaults as the backend's BotConfig. */
export const DEFAULT_BOT_CONFIG: BotConfig = {
  model: {
    provider: "anthropic",
    model: "claude-sonnet-5-5",
    system_prompt: "You are a helpful assistant.",
    temperature: 0.7,
    max_tokens: 1024,
  },
  widget: {
    display_name: null,
    welcome_message: "Hi! How can I help you today?",
    primary_color: "#2563eb",
    avatar_url: null,
    position: "bottom-right",
  },
  embed: { allowed_domains: [], daily_message_limit: 500 },
  rag: {
    enabled: false,
    embedding_provider: "openai",
    profile: "general",
    chunk_size: 1200,
    chunk_overlap: 200,
    top_k: 5,
    min_similarity: 0,
    hybrid_search: false,
    context_window: 0,
  },
};

/** Result of a server action called from a client component. */
export type ActionResult<T = undefined> =
  | { ok: true; data: T }
  | { ok: false; error: string; fieldErrors?: Record<string, string> };

export type DocumentStatus = "uploaded" | "processing" | "ready" | "failed";
export type BotDocument = {
  id: string;
  bot_id: string;
  filename: string;
  file_type: "pdf" | "docx" | "txt" | "md";
  size_bytes: number;
  status: DocumentStatus;
  error: string | null;
  page_count: number | null;
  char_count: number | null;
  chunk_count: number;
  processed_at: string | null;
  created_at: string;
  updated_at: string;
};
export type DocumentChunk = {
  chunk_index: number;
  page: number | null;
  /** Heading path for Word/Markdown files, e.g. "Warranty > Hybrid battery". */
  section: string | null;
  char_count: number;
  content: string;
};

/** Mirrors the backend's upload rules, for instant feedback before sending a file. */
export const DOCUMENT_EXTENSIONS = [".pdf", ".docx", ".txt", ".md", ".markdown"];
export const MAX_UPLOAD_MB = 25;

export type SearchHit = {
  document_id: string;
  filename: string;
  chunk_index: number;
  page: number | null;
  section: string | null;
  content: string;
  similarity: number;
  keyword_match: boolean;
  /** Contains an identifier from the question (e.g. "LT2622"); kept even below the threshold. */
  exact_match: boolean;
  score: number;
  /** The hit plus neighbouring chunks, when context_window > 0. */
  context: string | null;
};
export type SearchResponse = {
  results: SearchHit[];
  embedding_model: string;
  top_k: number;
  min_similarity: number;
  /** "exact" for bots up to ~20k chunks (always the true top-k), "hnsw" index for larger bots. */
  strategy: "exact" | "hnsw";
  searched_chunks: number;
  /** The question's embedding came from the cache: no provider call. */
  cached_query: boolean;
  hybrid: boolean;
  context_window: number;
};

export type KnowledgeProfileId = "general" | "faq" | "catalog" | "manuals";
/** RAG settings a profile fills in. Defined by the backend (GET /admin/knowledge-profiles). */
export type KnowledgeProfileSettings = Pick<
  BotConfig["rag"],
  "chunk_size" | "chunk_overlap" | "top_k" | "min_similarity" | "hybrid_search" | "context_window"
>;
export type KnowledgeProfile = {
  id: KnowledgeProfileId;
  label: string;
  description: string;
  best_for: string;
  settings: KnowledgeProfileSettings;
};

/** A secret key a client's backend uses to call the chat API. The key itself is only returned at creation. */
export type ApiKey = {
  id: string;
  name: string;
  key_prefix: string;
  created_at: string;
  last_used_at: string | null;
  revoked_at: string | null;
};
export type CreatedApiKey = ApiKey & { key: string };

/** An endpoint on the client's backend that the bot can call to look up live data. */
export type BotTool = {
  id: string;
  bot_id: string;
  name: string;
  description: string;
  input_schema: Record<string, unknown>;
  url: string;
  timeout_seconds: number;
  requires_user: boolean;
  enabled: boolean;
  created_at: string;
  updated_at: string;
};
/** Returned on create and secret rotation only; the secret can't be retrieved later. */
export type BotToolWithSecret = BotTool & { signing_secret: string };
export type BotToolInput = Pick<
  BotTool,
  "name" | "description" | "input_schema" | "url" | "timeout_seconds" | "requires_user" | "enabled"
>;
export type ToolTestResult = {
  status: string;
  http_status: number | null;
  latency_ms: number | null;
  is_error: boolean;
  content: string;
  error: string | null;
};

/** GET /admin/stats: platform-wide totals for the dashboard. */
export type PlatformStats = {
  tenants: { total: number; active: number; suspended: number };
  bots: { total: number; active: number };
  documents: { total: number; ready: number; failed: number };
  conversations: number;
  messages: number;
  /** Visitor messages per UTC day (YYYY-MM-DD), oldest first. */
  messages_by_day: { date: string; count: number }[];
  top_bots: { bot_id: string; bot_name: string; tenant_id: string; tenant_name: string; messages: number }[];
};

export type TenantRole = "owner" | "member";

export type TenantUser = {
  id: string;
  email: string;
  name: string;
  role: TenantRole;
  is_active: boolean;
  last_login_at: string | null;
  created_at: string;
};

export type Invite = { id: string; email: string; role: TenantRole; expires_at: string; created_at: string };
/** Returned once when an invite is created; the link is /invite/<token>. */
export type CreatedInvite = Invite & { token: string };
export type InvitePreview = { tenant_name: string; email: string; role: TenantRole; expires_at: string };

/** One change in a tenant's activity log. */
export type ActivityEvent = {
  id: string;
  actor_type: "admin" | "tenant_user";
  actor_email: string;
  action: string;
  target: Record<string, string>;
  created_at: string;
};
