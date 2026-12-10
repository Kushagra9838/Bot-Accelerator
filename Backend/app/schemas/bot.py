import re
import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, HttpUrl, StringConstraints, model_validator

from app.models import BotStatus

# ---------- reusable field types (shared by full and partial models) ----------

Provider = Literal["anthropic", "openai", "google", "xai"]
ModelName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
SystemPrompt = Annotated[str, Field(max_length=20_000)]
Temperature = Annotated[float, Field(ge=0.0, le=1.0)]
MaxTokens = Annotated[int, Field(ge=1, le=64_000)]

DisplayName = Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)]
WelcomeMessage = Annotated[str, Field(max_length=1_000)]
HexColor = Annotated[str, StringConstraints(pattern=r"^#[0-9a-fA-F]{6}$")]
WidgetPosition = Literal["bottom-right", "bottom-left"]

_DOMAIN_RE = re.compile(
    r"^(\*\.)?[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)*(:\d{1,5})?$"
)


def _validate_domains(domains: list[str]) -> list[str]:
    cleaned = []
    for d in domains:
        d = d.strip().lower()
        if not _DOMAIN_RE.match(d):
            raise ValueError(
                f"Invalid domain '{d}'. Use e.g. 'example.com', '*.example.com' or 'localhost:3000'"
            )
        if d not in cleaned:
            cleaned.append(d)
    return cleaned


AllowedDomains = Annotated[list[str], Field(max_length=50), AfterValidator(_validate_domains)]
DailyMessageLimit = Annotated[int, Field(ge=1, le=100_000)]
TopK = Annotated[int, Field(ge=1, le=20)]
EmbeddingProvider = Literal["openai", "google"]  # Anthropic has no embeddings API
MinSimilarity = Annotated[float, Field(ge=0.0, le=1.0)]
KnowledgeProfile = Literal["general", "faq", "catalog", "manuals"]
ChunkSize = Annotated[int, Field(ge=300, le=3000)]
ChunkOverlap = Annotated[int, Field(ge=0, le=600)]
ContextWindow = Annotated[int, Field(ge=0, le=2)]

# ---------- full config (stored in bots.config) ----------


class ModelSettings(BaseModel):
    provider: Provider = "anthropic"
    model: ModelName = "claude-sonnet-5-5"
    system_prompt: SystemPrompt = "You are a helpful assistant."
    temperature: Temperature = 0.7
    max_tokens: MaxTokens = 1024


class WidgetSettings(BaseModel):
    display_name: DisplayName | None = Field(None, description="Falls back to the bot name")
    welcome_message: WelcomeMessage = "Hi! How can I help you today?"
    primary_color: HexColor = "#2563eb"
    avatar_url: HttpUrl | None = None
    position: WidgetPosition = "bottom-right"


class EmbedSettings(BaseModel):
    allowed_domains: AllowedDomains = Field(
        default_factory=list, description="Sites allowed to embed the widget. Empty = none allowed."
    )
    # The widget is public, so this caps what anonymous visitors can spend of the tenant's model quota.
    daily_message_limit: DailyMessageLimit = Field(
        500, description="Visitor messages per UTC day across all widget conversations"
    )


class RagSettings(BaseModel):
    enabled: bool = False
    embedding_provider: EmbeddingProvider = "openai"
    # The preset these settings started from (app.services.knowledge_profiles). Values below may be customised.
    profile: KnowledgeProfile = "general"
    # How documents are split; changing either re-chunks and re-embeds the bot's documents.
    chunk_size: ChunkSize = 1200
    chunk_overlap: ChunkOverlap = 200
    top_k: TopK = 5
    min_similarity: MinSimilarity = 0.0
    # Also match exact words (model names, stock numbers, codes) and fuse with vector results.
    hybrid_search: bool = False
    # Include this many neighbouring chunks on each side of a hit, for continuous context.
    context_window: ContextWindow = 0

    @model_validator(mode="after")
    def _overlap_smaller_than_chunks(self) -> RagSettings:
        if self.chunk_overlap * 2 > self.chunk_size:
            raise ValueError("chunk_overlap must be at most half of chunk_size")
        return self


class BotConfig(BaseModel):
    model: ModelSettings = Field(default_factory=ModelSettings)
    widget: WidgetSettings = Field(default_factory=WidgetSettings)
    embed: EmbedSettings = Field(default_factory=EmbedSettings)
    rag: RagSettings = Field(default_factory=RagSettings)


# ---------- partial config for PATCH ----------
# Omitted fields are left unchanged; explicit null is only accepted where the
# full config allows null (display_name, avatar_url).


class ModelSettingsUpdate(BaseModel):
    provider: Provider = None
    model: ModelName = None
    system_prompt: SystemPrompt = None
    temperature: Temperature = None
    max_tokens: MaxTokens = None


class WidgetSettingsUpdate(BaseModel):
    display_name: DisplayName | None = None
    welcome_message: WelcomeMessage = None
    primary_color: HexColor = None
    avatar_url: HttpUrl | None = None
    position: WidgetPosition = None


class EmbedSettingsUpdate(BaseModel):
    allowed_domains: AllowedDomains = None
    daily_message_limit: DailyMessageLimit = None


class RagSettingsUpdate(BaseModel):
    enabled: bool = None
    embedding_provider: EmbeddingProvider = None
    profile: KnowledgeProfile = None
    chunk_size: ChunkSize = None
    chunk_overlap: ChunkOverlap = None
    top_k: TopK = None
    min_similarity: MinSimilarity = None
    hybrid_search: bool = None
    context_window: ContextWindow = None


class BotConfigUpdate(BaseModel):
    model: ModelSettingsUpdate = None
    widget: WidgetSettingsUpdate = None
    embed: EmbedSettingsUpdate = None
    rag: RagSettingsUpdate = None


# ---------- bot requests / responses ----------

BotName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Description = Annotated[str, Field(max_length=2_000)]


class BotCreate(BaseModel):
    name: BotName
    description: Description | None = None
    status: BotStatus = BotStatus.ACTIVE
    config: BotConfig = Field(default_factory=BotConfig)


class BotUpdate(BaseModel):
    name: BotName = None
    description: Description | None = None
    status: BotStatus = None
    config: BotConfigUpdate = None


class BotRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tenant_id: uuid.UUID
    name: str
    description: str | None
    status: BotStatus
    public_key: str
    config: BotConfig
    created_at: datetime
    updated_at: datetime
