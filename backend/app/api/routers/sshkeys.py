"""Gestión de llaves SSH por proyecto (para inyectar en VMs vía cloud-init)."""
import uuid

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession, ensure_permission
from app.core.permissions import Permission
from app.models.sshkey import SshKey
from app.models.tenant import Project
from app.schemas.sshkey import (
    SshKeyGenerate,
    SshKeyGenerated,
    SshKeyOut,
    SshKeyUpload,
)
from app.services import sshkey as sshkey_service

router = APIRouter(prefix="/ssh-keys", tags=["ssh-keys"])


async def _project_or_404(db: DbSession, project_id: uuid.UUID) -> Project:
    project = await db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Proyecto no encontrado")
    return project


@router.get("", response_model=list[SshKeyOut])
async def list_keys(
    project_id: uuid.UUID, user: CurrentUser, db: DbSession
) -> list[SshKey]:
    await ensure_permission(db, user, Permission.SSHKEY_READ, project_id=project_id)
    result = await db.execute(
        select(SshKey).where(SshKey.project_id == project_id).order_by(SshKey.name)
    )
    return list(result.scalars().all())


@router.post("", response_model=SshKeyOut, status_code=status.HTTP_201_CREATED)
async def upload_key(
    payload: SshKeyUpload, user: CurrentUser, db: DbSession
) -> SshKey:
    await _project_or_404(db, payload.project_id)
    await ensure_permission(db, user, Permission.SSHKEY_MANAGE, project_id=payload.project_id)

    fp = sshkey_service.fingerprint(payload.public_key)
    if fp is None:
        raise HTTPException(status_code=400, detail="Clave pública SSH inválida")

    key = SshKey(
        project_id=payload.project_id,
        name=payload.name,
        public_key=payload.public_key.strip(),
        fingerprint=fp,
    )
    db.add(key)
    await db.flush()
    await db.refresh(key)
    return key


@router.post("/generate", response_model=SshKeyGenerated, status_code=status.HTTP_201_CREATED)
async def generate_key(
    payload: SshKeyGenerate, user: CurrentUser, db: DbSession
) -> SshKeyGenerated:
    await _project_or_404(db, payload.project_id)
    await ensure_permission(db, user, Permission.SSHKEY_MANAGE, project_id=payload.project_id)

    public, private = sshkey_service.generate_keypair(payload.name, payload.key_type)
    key = SshKey(
        project_id=payload.project_id,
        name=payload.name,
        public_key=public,
        fingerprint=sshkey_service.fingerprint(public),
    )
    db.add(key)
    await db.flush()
    await db.refresh(key)
    return SshKeyGenerated(
        id=key.id, project_id=key.project_id, name=key.name,
        public_key=key.public_key, fingerprint=key.fingerprint,
        private_key=private,
    )


@router.delete("/{key_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_key(key_id: uuid.UUID, user: CurrentUser, db: DbSession) -> None:
    key = await db.get(SshKey, key_id)
    if key is None:
        raise HTTPException(status_code=404, detail="Llave no encontrada")
    await ensure_permission(db, user, Permission.SSHKEY_MANAGE, project_id=key.project_id)
    await db.delete(key)
