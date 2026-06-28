"""Endpoint del usuario actual + sus permisos efectivos."""
from fastapi import APIRouter

from app.api.deps import CurrentUser, DbSession
from app.schemas.user import MeOut
from app.services.authz import effective_permissions

router = APIRouter(prefix="/me", tags=["me"])


@router.get("", response_model=MeOut)
async def read_me(current_user: CurrentUser, db: DbSession) -> MeOut:
    perms = await effective_permissions(
        db, current_user, organization_id=current_user.organization_id
    )
    return MeOut(
        id=current_user.id,
        email=current_user.email,
        full_name=current_user.full_name,
        is_active=current_user.is_active,
        is_superuser=current_user.is_superuser,
        organization_id=current_user.organization_id,
        permissions=sorted(perms),
    )
