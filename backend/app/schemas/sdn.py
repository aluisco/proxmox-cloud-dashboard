import uuid

from pydantic import BaseModel, ConfigDict, Field, field_validator
import ipaddress


class NetworkCreate(BaseModel):
    project_id: uuid.UUID
    name: str = Field(..., max_length=255)
    cidr: str = Field(..., description="Subred en CIDR, p.ej. 10.20.0.0/24")
    gateway: str | None = Field(None, description="Si se omite, primera IP usable de la subred")

    @field_validator("cidr")
    @classmethod
    def _valid_cidr(cls, v: str) -> str:
        try:
            ipaddress.ip_network(v, strict=False)
        except ValueError as e:
            raise ValueError(f"CIDR inválido: {e}")
        return v


class NetworkOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    name: str
    cidr: str
    gateway: str
    vni: int
    proxmox_vnet: str
    status: str


class SdnZoneOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    proxmox_zone: str
    vrf_vni: int
    status: str
