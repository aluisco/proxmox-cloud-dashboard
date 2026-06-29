import uuid

from pydantic import BaseModel, ConfigDict, Field


class UserCreate(BaseModel):
    email: str = Field(..., max_length=320)
    password: str = Field(..., min_length=8, max_length=128)
    full_name: str | None = None
    organization_id: uuid.UUID | None = None
    is_superuser: bool = False


class UserUpdate(BaseModel):
    full_name: str | None = None
    password: str | None = Field(None, min_length=8, max_length=128)
    is_active: bool | None = None


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    full_name: str | None
    is_active: bool
    is_superuser: bool
    organization_id: uuid.UUID | None


class MeOut(UserOut):
    """Usuario actual + permisos efectivos a nivel de su organización."""

    permissions: list[str] = []
