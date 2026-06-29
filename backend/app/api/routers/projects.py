"""CRUD de proyectos dentro de una organización."""
import uuid

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession, ensure_permission
from app.core.permissions import Permission
from app.core.utils import slugify
from app.models.tenant import Organization, Project
from app.schemas.project import ProjectCreate, ProjectOut, ProjectUpdate
from app.services import sdn as sdn_service
from app.services import vm as vm_service

router = APIRouter(prefix="/projects", tags=["projects"])


async def _get_project_or_404(db: DbSession, project_id: uuid.UUID) -> Project:
    project = await db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Proyecto no encontrado")
    return project


@router.post("", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
async def create_project(
    payload: ProjectCreate, user: CurrentUser, db: DbSession
) -> Project:
    org = await db.get(Organization, payload.organization_id)
    if org is None:
        raise HTTPException(status_code=404, detail="Organización no encontrada")
    await ensure_permission(
        db, user, Permission.PROJECT_CREATE, organization_id=payload.organization_id
    )

    slug = slugify(payload.slug or payload.name)
    dup = await db.execute(
        select(Project).where(
            Project.organization_id == payload.organization_id, Project.slug == slug
        )
    )
    if dup.scalar_one_or_none() is not None:
        raise HTTPException(status_code=409, detail=f"El slug '{slug}' ya existe en la org")

    project = Project(
        organization_id=payload.organization_id,
        name=payload.name,
        slug=slug,
        description=payload.description,
    )
    db.add(project)
    await db.flush()
    await db.refresh(project)
    return project


@router.get("", response_model=list[ProjectOut])
async def list_projects(
    organization_id: uuid.UUID, user: CurrentUser, db: DbSession
) -> list[Project]:
    await ensure_permission(
        db, user, Permission.PROJECT_READ, organization_id=organization_id
    )
    result = await db.execute(
        select(Project)
        .where(Project.organization_id == organization_id)
        .order_by(Project.name)
    )
    return list(result.scalars().all())


@router.get("/{project_id}", response_model=ProjectOut)
async def get_project(
    project_id: uuid.UUID, user: CurrentUser, db: DbSession
) -> Project:
    project = await _get_project_or_404(db, project_id)
    await ensure_permission(
        db, user, Permission.PROJECT_READ, project_id=project_id
    )
    return project


@router.patch("/{project_id}", response_model=ProjectOut)
async def update_project(
    project_id: uuid.UUID, payload: ProjectUpdate, user: CurrentUser, db: DbSession
) -> Project:
    project = await _get_project_or_404(db, project_id)
    await ensure_permission(
        db, user, Permission.PROJECT_UPDATE, project_id=project_id
    )
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(project, field, value)
    await db.flush()
    await db.refresh(project)
    return project


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(
    project_id: uuid.UUID, user: CurrentUser, db: DbSession
) -> None:
    project = await _get_project_or_404(db, project_id)
    await ensure_permission(
        db, user, Permission.PROJECT_DELETE, project_id=project_id
    )
    try:
        await vm_service.delete_project_vms(db, project.id)
        await sdn_service.deprovision_project_networks(db, project)
    except (sdn_service.SdnError, vm_service.VmError) as e:
        raise HTTPException(status_code=502, detail=f"No se pudo limpiar el proyecto: {e}")
    await db.delete(project)
