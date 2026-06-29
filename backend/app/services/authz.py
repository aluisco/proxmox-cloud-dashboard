"""Motor de autorización RBAC.

Resuelve si un usuario tiene un permiso sobre un recurso, considerando la
herencia de scopes: SYSTEM -> ORGANIZATION -> PROJECT. Un permiso concedido en
un scope superior aplica a los inferiores; uno concedido en proyecto solo aplica
a ese proyecto.
"""
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.permissions import Permission, Scope
from app.models.rbac import RoleAssignment
from app.models.tenant import Project
from app.models.user import User


class AuthorizationError(Exception):
    """El usuario no tiene el permiso requerido."""


async def _load_assignments(db: AsyncSession, user_id: uuid.UUID) -> list[RoleAssignment]:
    result = await db.execute(
        select(RoleAssignment)
        .where(RoleAssignment.user_id == user_id)
        .options(selectinload(RoleAssignment.role))
    )
    return list(result.scalars().all())


async def _project_org(db: AsyncSession, project_id: uuid.UUID) -> uuid.UUID | None:
    result = await db.execute(
        select(Project.organization_id).where(Project.id == project_id)
    )
    return result.scalar_one_or_none()


async def has_permission(
    db: AsyncSession,
    user: User,
    permission: Permission,
    *,
    organization_id: uuid.UUID | None = None,
    project_id: uuid.UUID | None = None,
) -> bool:
    """True si `user` puede ejercer `permission` sobre el scope indicado."""
    if user.is_superuser:
        return True

    # Si pedimos a nivel de proyecto, derivamos su org para la herencia.
    target_org = organization_id
    if project_id is not None and target_org is None:
        target_org = await _project_org(db, project_id)

    perm = permission.value
    assignments = await _load_assignments(db, user.id)

    for a in assignments:
        if perm not in a.role.permissions:
            continue

        if a.scope == Scope.SYSTEM:
            return True

        if a.scope == Scope.ORGANIZATION:
            # Aplica a la org y, por herencia, a cualquier proyecto suyo.
            if target_org is not None and a.organization_id == target_org:
                return True

        elif a.scope == Scope.PROJECT:
            if project_id is not None and a.project_id == project_id:
                return True

    return False


async def require_permission(
    db: AsyncSession,
    user: User,
    permission: Permission,
    *,
    organization_id: uuid.UUID | None = None,
    project_id: uuid.UUID | None = None,
) -> None:
    """Igual que has_permission pero lanza AuthorizationError si falla."""
    allowed = await has_permission(
        db, user, permission,
        organization_id=organization_id, project_id=project_id,
    )
    if not allowed:
        raise AuthorizationError(
            f"Permiso requerido: {permission.value}"
        )


async def accessible_org_ids(db: AsyncSession, user: User) -> set[uuid.UUID] | None:
    """IDs de organizaciones que el usuario puede ver.

    Devuelve None si puede verlas TODAS (superuser o asignación SYSTEM); en otro
    caso, el conjunto de orgs donde tiene asignación o a la que pertenece.
    """
    if user.is_superuser:
        return None

    org_ids: set[uuid.UUID] = set()
    if user.organization_id is not None:
        org_ids.add(user.organization_id)

    for a in await _load_assignments(db, user.id):
        if a.scope == Scope.SYSTEM:
            return None  # ve todo
        if a.organization_id is not None:
            org_ids.add(a.organization_id)
        if a.project_id is not None:
            project_org = await _project_org(db, a.project_id)
            if project_org is not None:
                org_ids.add(project_org)
    return org_ids


async def effective_permissions(
    db: AsyncSession,
    user: User,
    *,
    organization_id: uuid.UUID | None = None,
    project_id: uuid.UUID | None = None,
) -> set[str]:
    """Conjunto de permisos efectivos del usuario en el scope dado.

    Útil para que el frontend pinte/oculte acciones.
    """
    if user.is_superuser:
        return {p.value for p in Permission}

    target_org = organization_id
    if project_id is not None and target_org is None:
        target_org = await _project_org(db, project_id)

    perms: set[str] = set()
    for a in await _load_assignments(db, user.id):
        if a.scope == Scope.SYSTEM:
            perms.update(a.role.permissions)
        elif a.scope == Scope.ORGANIZATION and a.organization_id == target_org:
            perms.update(a.role.permissions)
        elif a.scope == Scope.PROJECT and a.project_id == project_id:
            perms.update(a.role.permissions)
    return perms
