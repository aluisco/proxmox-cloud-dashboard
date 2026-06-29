"""CRUD de usuarios. Alta dentro de una organización o (system) plataforma."""
import uuid

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession, ensure_permission
from app.core.permissions import Permission
from app.core.security import hash_password
from app.models.user import User
from app.schemas.user import UserCreate, UserOut, UserUpdate
from app.services.authz import accessible_org_ids

router = APIRouter(prefix="/users", tags=["users"])


async def _get_user_or_404(db: DbSession, user_id: uuid.UUID) -> User:
    user = await db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")
    return user


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def create_user(
    payload: UserCreate, current_user: CurrentUser, db: DbSession
) -> User:
    # Crear superusers o usuarios sin org es operación de plataforma.
    if payload.is_superuser or payload.organization_id is None:
        await ensure_permission(db, current_user, Permission.SYSTEM_MANAGE)
    else:
        await ensure_permission(
            db, current_user, Permission.ORG_MANAGE_MEMBERS,
            organization_id=payload.organization_id,
        )

    dup = await db.execute(select(User).where(User.email == payload.email))
    if dup.scalar_one_or_none() is not None:
        raise HTTPException(status_code=409, detail="El email ya está registrado")

    user = User(
        email=payload.email,
        full_name=payload.full_name,
        hashed_password=hash_password(payload.password),
        organization_id=payload.organization_id,
        is_superuser=payload.is_superuser,
        is_active=True,
    )
    db.add(user)
    await db.flush()
    await db.refresh(user)
    return user


@router.get("", response_model=list[UserOut])
async def list_users(current_user: CurrentUser, db: DbSession) -> list[User]:
    allowed = await accessible_org_ids(db, current_user)
    stmt = select(User)
    if allowed is not None:
        if not allowed:
            return [current_user]
        stmt = stmt.where(User.organization_id.in_(allowed))
    result = await db.execute(stmt.order_by(User.email))
    return list(result.scalars().all())


@router.get("/{user_id}", response_model=UserOut)
async def get_user(
    user_id: uuid.UUID, current_user: CurrentUser, db: DbSession
) -> User:
    if user_id == current_user.id:
        return current_user
    user = await _get_user_or_404(db, user_id)
    await ensure_permission(
        db, current_user, Permission.ORG_MANAGE_MEMBERS,
        organization_id=user.organization_id,
    )
    return user


@router.patch("/{user_id}", response_model=UserOut)
async def update_user(
    user_id: uuid.UUID, payload: UserUpdate, current_user: CurrentUser, db: DbSession
) -> User:
    user = await _get_user_or_404(db, user_id)
    # Uno puede editarse a sí mismo; gestionar a otros requiere permiso.
    if user.id != current_user.id:
        await ensure_permission(
            db, current_user, Permission.ORG_MANAGE_MEMBERS,
            organization_id=user.organization_id,
        )
    data = payload.model_dump(exclude_unset=True)
    if "password" in data and data["password"]:
        user.hashed_password = hash_password(data.pop("password"))
    else:
        data.pop("password", None)
    for field, value in data.items():
        setattr(user, field, value)
    await db.flush()
    await db.refresh(user)
    return user


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    user_id: uuid.UUID, current_user: CurrentUser, db: DbSession
) -> None:
    if user_id == current_user.id:
        raise HTTPException(status_code=400, detail="No puedes eliminarte a ti mismo")
    user = await _get_user_or_404(db, user_id)
    if user.is_superuser or user.organization_id is None:
        await ensure_permission(db, current_user, Permission.SYSTEM_MANAGE)
    else:
        await ensure_permission(
            db, current_user, Permission.ORG_MANAGE_MEMBERS,
            organization_id=user.organization_id,
        )
    await db.delete(user)
