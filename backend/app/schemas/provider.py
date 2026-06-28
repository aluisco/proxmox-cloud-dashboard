import uuid
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ProviderCreate(BaseModel):
    name: str = Field(..., max_length=255)
    description: str | None = None
    hosts: list[str] = Field(..., min_length=1)
    port: int = 8006
    username: str = "root@pam"
    auth_method: Literal["password", "token"] = "password"
    token_name: str | None = None
    secret: str = Field(..., description="Contraseña o valor del token; se cifra al guardar")
    verify_ssl: bool = False


class ProviderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str | None
    hosts: list[str]
    port: int
    username: str
    auth_method: str
    token_name: str | None
    verify_ssl: bool
    is_active: bool
    # El secreto NUNCA se expone en la API.


class InventoryOut(BaseModel):
    """Snapshot cacheado del clúster (lo que lee el frontend)."""

    provider_id: str
    provider_name: str
    ok: bool
    cluster_name: str | None = None
    fetched_at: float
    error: str | None = None
    nodes: list[dict[str, Any]] = []
    resources: list[dict[str, Any]] = []
    status: list[dict[str, Any]] = []
