import uuid

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.core.permissions import Scope


class RoleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str | None
    scope: Scope
    is_system: bool
    permissions: list[str]
    organization_id: uuid.UUID | None


class RoleAssignmentCreate(BaseModel):
    user_id: uuid.UUID
    role_id: uuid.UUID
    scope: Scope
    organization_id: uuid.UUID | None = None
    project_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def _check_scope(self) -> "RoleAssignmentCreate":
        if self.scope == Scope.ORGANIZATION and self.organization_id is None:
            raise ValueError("scope=org requiere organization_id")
        if self.scope == Scope.PROJECT and self.project_id is None:
            raise ValueError("scope=project requiere project_id")
        return self


class RoleAssignmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    role_id: uuid.UUID
    scope: Scope
    organization_id: uuid.UUID | None
    project_id: uuid.UUID | None
