from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, Field, SecretStr

from app.models import Provider


def _check_key(value: SecretStr) -> SecretStr:
    raw = value.get_secret_value().strip()
    if len(raw) < 8 or len(raw) > 512:
        raise ValueError("API key must be between 8 and 512 characters")
    if any(c.isspace() for c in raw):
        raise ValueError("API key must not contain spaces or line breaks")
    return SecretStr(raw)


class ProviderKeyUpdate(BaseModel):
    # SecretStr keeps the value out of reprs and logs.
    api_key: Annotated[SecretStr, AfterValidator(_check_key)] = Field(
        description="Write-only; never returned"
    )


class ProviderKeyStatus(BaseModel):
    provider: Provider
    configured: bool
    key_hint: str | None = None
    updated_at: datetime | None = None


class ProviderKeyRemoved(BaseModel):
    deactivated_bots: int
