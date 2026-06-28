"""Gestión de clústers Proxmox (Provider) y lectura de su inventario cacheado.

Operaciones reservadas a operadores de la plataforma (permiso provider.manage).
"""
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession
from app.core.crypto import encrypt
from app.core.permissions import Permission
from app.models.provider import Provider
from app.schemas.provider import InventoryOut, ProviderCreate, ProviderOut
from app.services.authz import has_permission
from app.services.inventory import get_cached_inventory, refresh_provider

router = APIRouter(prefix="/providers", tags=["providers"])


async def _require_provider_manage(user: CurrentUser, db: DbSession) -> None:
    if not await has_permission(db, user, Permission.PROVIDER_MANAGE):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Requiere permiso provider.manage",
        )


@router.get("", response_model=list[ProviderOut])
async def list_providers(
    current_user: CurrentUser,
    db: DbSession,
    _: None = Depends(_require_provider_manage),
) -> list[Provider]:
    result = await db.execute(select(Provider))
    return list(result.scalars().all())


@router.post("", response_model=ProviderOut, status_code=status.HTTP_201_CREATED)
async def create_provider(
    payload: ProviderCreate,
    current_user: CurrentUser,
    db: DbSession,
    _: None = Depends(_require_provider_manage),
) -> Provider:
    provider = Provider(
        name=payload.name,
        description=payload.description,
        hosts=payload.hosts,
        port=payload.port,
        username=payload.username,
        auth_method=payload.auth_method,
        token_name=payload.token_name,
        secret_encrypted=encrypt(payload.secret),
        verify_ssl=payload.verify_ssl,
    )
    db.add(provider)
    await db.flush()
    await db.refresh(provider)
    return provider


@router.get("/{provider_id}/inventory", response_model=InventoryOut)
async def provider_inventory(
    provider_id: uuid.UUID,
    current_user: CurrentUser,
    db: DbSession,
    refresh: bool = False,
    _: None = Depends(_require_provider_manage),
) -> InventoryOut:
    """Devuelve el snapshot cacheado del clúster. `?refresh=true` fuerza recarga."""
    if refresh:
        provider = await db.get(Provider, provider_id)
        if not provider:
            raise HTTPException(status_code=404, detail="Provider no encontrado")
        snapshot = await refresh_provider(provider)
    else:
        snapshot = await get_cached_inventory(provider_id)
        if snapshot is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Sin snapshot en caché todavía; prueba ?refresh=true",
            )
    return InventoryOut(**snapshot)
