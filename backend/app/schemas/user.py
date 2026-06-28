import uuid

from pydantic import BaseModel, ConfigDict, EmailStr


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    full_name: str | None
    is_active: bool
    is_superuser: bool
    organization_id: uuid.UUID | None


class MeOut(UserOut):
    """Usuario actual + permisos efectivos a nivel de su organización."""

    permissions: list[str] = []
