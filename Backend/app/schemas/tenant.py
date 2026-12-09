import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints

from app.models import TenantStatus

Slug = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        to_lower=True,
        min_length=2,
        max_length=63,
        pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$",
    ),
]
TenantName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class TenantCreate(BaseModel):
    name: TenantName
    slug: Slug | None = Field(None, description="Generated from the name when omitted")
    contact_email: EmailStr | None = None
    status: TenantStatus = TenantStatus.ACTIVE


class TenantUpdate(BaseModel):
    # Omitted fields are left unchanged; the non-nullable ones reject explicit nulls.
    name: TenantName = None
    slug: Slug = None
    contact_email: EmailStr | None = None
    status: TenantStatus = None


class TenantRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    contact_email: str | None
    status: TenantStatus
    created_at: datetime
    updated_at: datetime
