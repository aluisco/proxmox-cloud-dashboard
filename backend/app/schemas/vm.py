import uuid
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class VmCreate(BaseModel):
    project_id: uuid.UUID
    name: str = Field(..., max_length=255)
    template_vmid: int
    cores: int = Field(..., ge=1, le=128)
    memory_mb: int = Field(..., ge=128)
    disk_gb: int = Field(..., ge=1)
    network_id: uuid.UUID = Field(..., description="Una VM debe ir en una red del tenant")
    ip_address: str | None = Field(
        None, description="IP fija dentro de la subred; si se omite, se asigna automáticamente"
    )
    username: str | None = Field(
        None, max_length=64,
        description="Usuario cloud-init; si se omite, el de la imagen (debian/ubuntu/...), que ya trae sudo",
    )
    ssh_key_ids: list[uuid.UUID] = Field(default_factory=list, description="Llaves SSH a inyectar")
    ssh_key: str | None = Field(None, description="Clave pública SSH suelta (opcional, además de las anteriores)")
    start: bool = True


class VmOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    network_id: uuid.UUID | None
    name: str
    vmid: int
    node: str
    cores: int
    memory_mb: int
    disk_gb: int
    ip_address: str | None
    status: str


class VmPowerRequest(BaseModel):
    action: str = Field(..., description="start | stop | shutdown | reboot")


class VmStatusOut(BaseModel):
    vmid: int
    status: str               # running | stopped | unknown
    uptime: int | None = None
    raw: dict[str, Any] = {}


class TemplateOut(BaseModel):
    vmid: int
    name: str
    node: str
