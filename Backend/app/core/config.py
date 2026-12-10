from pathlib import Path
from typing import Literal, Self

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]

INSECURE_DEFAULTS = {"change-me-in-production-use-a-long-random-string", "admin123", "bot"}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    environment: Literal["local", "staging", "production"] = "local"
    log_level: str = "INFO"
    api_v1_prefix: str = "/api/v1"

    postgres_user: str = "bot"
    postgres_password: str = "bot"
    postgres_db: str = "bot"
    postgres_host: str = "localhost"
    postgres_port: int = 5432

    redis_url: str = "redis://localhost:6380/0"
    cors_origins: list[str] = ["http://localhost:3000"]

    jwt_secret: str = "change-me-in-production-use-a-long-random-string"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    # Sign-in attempts per minute, for both sign-in pages. Per IP is higher: offices share one address.
    login_attempts_per_minute: int = 10  # per email
    login_attempts_per_minute_per_ip: int = 50
    invite_expire_days: int = 7
    invite_attempts_per_minute: int = 20  # per IP, for opening and accepting invite links

    admin_email: str = "admin@example.com"
    admin_password: str = "admin123"

    # Master keys for encrypting tenant API keys at rest: "id:base64key[,id:base64key...]".
    # The first entry encrypts new data; the rest are kept only to decrypt older data during rotation.
    # Generate one with: python -c "import os,base64;print('v1:'+base64.urlsafe_b64encode(os.urandom(32)).decode())"
    encryption_keys: str

    # Document storage (AWS S3 in production; any S3-compatible server locally).
    s3_bucket: str = "bot-documents"
    s3_region: str = "us-east-1"
    s3_endpoint_url: str | None = None  # leave unset for AWS; set for a local S3-compatible server
    aws_access_key_id: str | None = None
    aws_secret_access_key: SecretStr | None = None
    s3_server_side_encryption: str = "AES256"  # set empty to disable (local servers without KMS)
    s3_auto_create_bucket: bool = False  # local only; production buckets are provisioned separately
    max_upload_mb: int = 25

    # Retrieval: bots with at most this many embedded chunks get exact (100% recall) search over
    # their own rows; larger bots use the HNSW index.
    rag_exact_search_max_chunks: int = 20_000
    rag_hnsw_ef_search: int = 100  # HNSW candidate list size; higher = better recall, slower
    rag_hnsw_max_scan_tuples: int = 50_000  # cap on rows an HNSW iterative scan may visit
    rag_query_cache_ttl_seconds: int = 86_400  # cache question embeddings for a day (0 disables)

    # Public chat API
    chat_rate_limit_per_minute: int = 60  # per API key
    chat_history_messages: int = 20  # previous messages sent to the model for context
    chat_max_message_chars: int = 4000
    chat_request_timeout_seconds: float = 60.0

    # Embeddable widget (public: called from visitors' browsers with the bot's public key).
    widget_rate_limit_per_minute_per_ip: int = 20
    widget_rate_limit_per_minute_per_visitor: int = 10

    # Tool calling: bots call endpoints on the client's backend (app.services.tools).
    tool_max_rounds: int = 5  # model -> tools -> model cycles per user message
    tool_max_calls_per_round: int = 5
    tool_calls_per_minute: int = 120  # per bot
    tool_turn_budget_seconds: float = 45.0  # after this, the model must answer with what it has
    tool_response_max_bytes: int = 65_536  # larger responses are rejected
    tool_result_max_chars: int = 16_000  # text passed to the model, truncated beyond this
    max_tools_per_bot: int = 20
    # Local development only: allow http:// and private/loopback addresses (e.g. localhost demos).
    tools_allow_private_urls: bool = False

    anthropic_base_url: str | None = None  # None = SDK default (https://api.anthropic.com)
    xai_base_url: str = "https://api.x.ai/v1"

    # Embedding provider endpoints (overridable for proxies or testing).
    openai_base_url: str = "https://api.openai.com/v1"
    gemini_base_url: str = "https://generativelanguage.googleapis.com/v1beta"

    @property
    def database_url(self) -> str:
        return (
            f"postgresql+asyncpg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @model_validator(mode="after")
    def _reject_insecure_defaults(self) -> Self:
        if self.environment != "local":
            for name in ("jwt_secret", "admin_password", "postgres_password"):
                value = getattr(self, name)
                if value in INSECURE_DEFAULTS:
                    raise ValueError(f"{name.upper()} must be changed when ENVIRONMENT={self.environment}")
            if len(self.jwt_secret) < 32:
                raise ValueError("JWT_SECRET must be at least 32 characters outside local")
            if self.tools_allow_private_urls:
                raise ValueError("TOOLS_ALLOW_PRIVATE_URLS is only allowed when ENVIRONMENT=local")
            if not (self.aws_access_key_id and self.aws_secret_access_key):
                raise ValueError("AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY are required outside local")
        return self


settings = Settings()
