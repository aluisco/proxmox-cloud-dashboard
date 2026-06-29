"""Listado de roles y gestión de asignaciones de rol (RoleAssignment)."""
import uuid

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import or_, select

from app.api.deps import CurrentUser, DbSession, ensure_permission
from app.core.permissions import Permission, Scope
from app.models.rbac import Role, RoleAssignment
from app.models.tenant import Project
from app.models.user import User
from app.schemas.rbac import RoleAssignmentCreate, RoleAssignmentOut, RoleOut
from app.services.authz import accessible_org_ids

roles_router = APIRouter(prefix="/roles", tags=["roles"])
assignments_router = APIRouter(prefix="/role-assignments", tags=["roles"])


@roles_router.get("", response_model=list[RoleOut])
async def list_roles(current_user: CurrentUser, db: DbSession) -> list[Role]:
    """Roles del sistema + roles propios de las orgs accesibles."""
    allowed = await accessible_org_ids(db, current_user)
    stmt = select(Role)
    if allowed is not None:
        org_filter = [Role.organization_id.is_(None)]
        if allowed:
            org_filter.append(Role.organization_id.in_(allowed))
        stmt = stmt.where(or_(*org_filter))
    result = await db.execute(stmt.order_by(Role.scope, Role.name))
    return list(result.scalars().all())


async def _authorize_assignment(
    db: DbSession, current_user: CurrentUser, scope: Scope,
    organization_id: uuid.UUID | None, project_id: uuid.UUID | None,
) -> None:
    """Quien concede un rol debe poder gestionar roles en ese scope."""
    if scope == Scope.SYSTEM:
        await ensure_permission(db, current_user, Permission.SYSTEM_MANAGE)
    elif scope == Scope.ORGANIZATION:
        await ensure_permission(
            db, current_user, Permission.ORG_MANAGE_ROLES,
            organization_id=organization_id,
        )
    else:  # PROJECT (hereda la org del proyecto)
        await ensure_permission(
            db, current_user, Permission.ORG_MANAGE_ROLES, project_id=project_id
        )


@assignments_router.post(
    "", response_model=RoleAssignmentOut, status_code=status.HTTP_201_CREATED
)
async def create_assignment(
    payload: RoleAssignmentCreate, current_user: CurrentUser, db: DbSession
) -> RoleAssignment:
    user = await db.get(User, payload.user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")
    role = await db.get(Role, payload.role_id)
    if role is None:
        raise HTTPException(status_code=404, detail="Rol no encontrado")
    if role.scope != payload.scope:
        raise HTTPException(
            status_code=400,
            detail=f"El rol '{role.name}' es de scope '{role.scope}', no '{payload.scope}'",
        )
    if payload.scope == Scope.PROJECT:
        project = await db.get(Project, payload.project_id)
        if project is None:
            raise HTTPException(status_code=404, detail="Proyecto no encontrado")

    await _authorize_assignment(
        db, current_user, payload.scope, payload.organization_id, payload.project_id
    )

    assignment = RoleAssignment(
        user_id=payload.user_id,
        role_id=payload.role_id,
        scope=payload.scope,
        organization_id=payload.organization_id,
        project_id=payload.project_id,
    )
    db.add(assignment)
    try:
        await db.flush()
    except Exception:
        await db.rollback()
        raise HTTPException(status_code=409, detail="La asignación ya existe")
    await db.refresh(assignment)
    return assignment


@assignments_router.get("", response_model=list[RoleAssignmentOut])
async def list_assignments(
    user_id: uuid.UUID, current_user: CurrentUser, db: DbSession
) -> list[RoleAssignment]:
    target = await db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")
    if target.id != current_user.id:
        await ensure_permission(
            db, current_user, Permission.ORG_MANAGE_MEMBERS,
            organization_id=target.organization_id,
        )
    result = await db.execute(
        select(RoleAssignment).where(RoleAssignment.user_id == user_id)
    )
    return list(result.scalars().all())


@assignments_router.delete("/{assignment_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_assignment(
    assignment_id: uuid.UUID, current_user: CurrentUser, db: DbSession
) -> None:
    assignment = await db.get(RoleAssignment, assignment_id)
    if assignment is None:
        raise HTTPException(status_code=404, detail="Asignación no encontrada")
    await _authorize_assignment(
        db, current_user, assignment.scope,
        assignment.organization_id, assignment.project_id,
    )
    await db.delete(assignment)
