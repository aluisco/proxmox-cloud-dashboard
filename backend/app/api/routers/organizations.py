"""CRUD de organizaciones (tenants). Reservado a operadores con permisos."""
import uuid

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession, ensure_permission
from app.core.permissions import Permission
from app.core.utils import slugify
from app.models.tenant import Organization
from app.schemas.organization import (
    OrganizationCreate,
    OrganizationOut,
    OrganizationUpdate,
)
from app.services import sdn as sdn_service
from app.services import vm as vm_service
from app.services.authz import accessible_org_ids

router = APIRouter(prefix="/organizations", tags=["organizations"])


async def _get_org_or_404(db: DbSession, org_id: uuid.UUID) -> Organization:
    org = await db.get(Organization, org_id)
    if org is None:
        raise HTTPException(status_code=404, detail="Organización no encontrada")
    return org


@router.post("", response_model=OrganizationOut, status_code=status.HTTP_201_CREATED)
async def create_organization(
    payload: OrganizationCreate, user: CurrentUser, db: DbSession
) -> Organization:
    await ensure_permission(db, user, Permission.ORG_CREATE)

    slug = slugify(payload.slug or payload.name)
    exists = await db.execute(select(Organization).where(Organization.slug == slug))
    if exists.scalar_one_or_none() is not None:
        raise HTTPException(status_code=409, detail=f"El slug '{slug}' ya existe")

    org = Organization(
        name=payload.name,
        slug=slug,
        description=payload.description,
        quota_vcpus=payload.quota_vcpus,
        quota_memory_mb=payload.quota_memory_mb,
        quota_disk_gb=payload.quota_disk_gb,
    )
    db.add(org)
    await db.flush()
    await db.refresh(org)
    return org


@router.get("", response_model=list[OrganizationOut])
async def list_organizations(user: CurrentUser, db: DbSession) -> list[Organization]:
    allowed = await accessible_org_ids(db, user)
    stmt = select(Organization)
    if allowed is not None:
        if not allowed:
            return []
        stmt = stmt.where(Organization.id.in_(allowed))
    result = await db.execute(stmt.order_by(Organization.name))
    return list(result.scalars().all())


@router.get("/{org_id}", response_model=OrganizationOut)
async def get_organization(
    org_id: uuid.UUID, user: CurrentUser, db: DbSession
) -> Organization:
    org = await _get_org_or_404(db, org_id)
    await ensure_permission(db, user, Permission.ORG_READ, organization_id=org_id)
    return org


@router.patch("/{org_id}", response_model=OrganizationOut)
async def update_organization(
    org_id: uuid.UUID, payload: OrganizationUpdate, user: CurrentUser, db: DbSession
) -> Organization:
    org = await _get_org_or_404(db, org_id)
    await ensure_permission(db, user, Permission.ORG_UPDATE, organization_id=org_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(org, field, value)
    await db.flush()
    await db.refresh(org)
    return org


@router.delete("/{org_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_organization(
    org_id: uuid.UUID, user: CurrentUser, db: DbSession
) -> None:
    org = await _get_org_or_404(db, org_id)
    await ensure_permission(db, user, Permission.ORG_DELETE)
    # Primero deprovisiona el SDN en Proxmox (evita VNets/zona huérfanas);
    # el cascade de la DB borra luego las filas.
    try:
        await vm_service.delete_org_vms(db, org.id)
        await sdn_service.deprovision_zone(db, org.id)
    except (sdn_service.SdnError, vm_service.VmError) as e:
        raise HTTPException(status_code=502, detail=f"No se pudo limpiar la organización: {e}")
    await db.delete(org)
