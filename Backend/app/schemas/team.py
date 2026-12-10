import uuid
from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints

from app.models import TenantRole

PersonName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Password = Annotated[str, Field(min_length=8, max_length=128)]


class Me(BaseModel):
    """The signed-in console user: the super admin, or a user of one tenant."""

    kind: Literal["admin", "tenant_user"]
    id: uuid.UUID
    email: str
    name: str | None
    tenant_id: uuid.UUID | None
    tenant_name: str | None
    role: TenantRole | None


class InviteCreate(BaseModel):
    email: EmailStr
    role: TenantRole = TenantRole.MEMBER


class InviteRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    role: TenantRole
    expires_at: datetime
    created_at: datetime


class InviteCreated(InviteRead):
    token: str = Field(description="Shown only once. The invite link is <console>/invite/<token>.")


class InvitePreview(BaseModel):
    tenant_name: str
    email: str
    role: TenantRole
    expires_at: datetime


class InviteAccept(BaseModel):
    name: PersonName
    password: Password


class TenantUserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    name: str
    role: TenantRole
    is_active: bool
    last_login_at: datetime | None
    created_at: datetime


class TenantUserUpdate(BaseModel):
    role: TenantRole | None = None
    is_active: bool | None = None


class ActivityRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    actor_type: Literal["admin", "tenant_user"]
    actor_email: str
    action: str
    target: dict[str, Any]
    created_at: datetime
