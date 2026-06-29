import uuid

from pydantic import BaseModel, ConfigDict, Field


class OrganizationCreate(BaseModel):
    name: str = Field(..., max_length=255)
    slug: str | None = Field(None, max_length=63, description="Si se omite, se deriva del nombre")
    description: str | None = None
    quota_vcpus: int | None = Field(None, ge=0)
    quota_memory_mb: int | None = Field(None, ge=0)
    quota_disk_gb: int | None = Field(None, ge=0)


class OrganizationUpdate(BaseModel):
    name: str | None = Field(None, max_length=255)
    description: str | None = None
    is_active: bool | None = None
    quota_vcpus: int | None = Field(None, ge=0)
    quota_memory_mb: int | None = Field(None, ge=0)
    quota_disk_gb: int | None = Field(None, ge=0)


class OrganizationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    description: str | None
    is_active: bool
    quota_vcpus: int | None
    quota_memory_mb: int | None
    quota_disk_gb: int | None
