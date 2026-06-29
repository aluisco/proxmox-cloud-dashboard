import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class SshKeyUpload(BaseModel):
    project_id: uuid.UUID
    name: str = Field(..., max_length=255)
    public_key: str = Field(..., description="Clave pública en formato OpenSSH")


class SshKeyGenerate(BaseModel):
    project_id: uuid.UUID
    name: str = Field(..., max_length=255)
    key_type: Literal["ed25519", "rsa"] = "ed25519"


class SshKeyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    name: str
    public_key: str
    fingerprint: str | None


class SshKeyGenerated(SshKeyOut):
    """Respuesta al generar: incluye la privada UNA sola vez (no se almacena)."""

    private_key: str
