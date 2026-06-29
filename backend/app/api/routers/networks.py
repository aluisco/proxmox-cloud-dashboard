"""Redes del tenant (VNets EVPN). Crea recursos reales en el SDN de Proxmox."""
import ipaddress
import uuid

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession, ensure_permission
from app.core.permissions import Permission
from app.models.sdn import Network
from app.models.tenant import Project
from app.schemas.sdn import NetworkCreate, NetworkOut
from app.services import sdn as sdn_service

router = APIRouter(prefix="/networks", tags=["networks"])


async def _get_project_or_404(db: DbSession, project_id: uuid.UUID) -> Project:
    project = await db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Proyecto no encontrado")
    return project


@router.get("", response_model=list[NetworkOut])
async def list_networks(
    project_id: uuid.UUID, user: CurrentUser, db: DbSession
) -> list[Network]:
    await ensure_permission(db, user, Permission.NETWORK_READ, project_id=project_id)
    result = await db.execute(
        select(Network).where(Network.project_id == project_id).order_by(Network.name)
    )
    return list(result.scalars().all())


@router.post("", response_model=NetworkOut, status_code=status.HTTP_201_CREATED)
async def create_network(
    payload: NetworkCreate, user: CurrentUser, db: DbSession
) -> Network:
    project = await _get_project_or_404(db, payload.project_id)
    await ensure_permission(
        db, user, Permission.NETWORK_CREATE, project_id=project.id
    )

    net = ipaddress.ip_network(payload.cidr, strict=False)
    gateway = payload.gateway or str(next(net.hosts()))

    try:
        return await sdn_service.create_network(
            db, project, name=payload.name, cidr=str(net), gateway=gateway
        )
    except sdn_service.SdnError as e:
        raise HTTPException(status_code=502, detail=f"Error SDN: {e}")


@router.delete("/{network_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_network(
    network_id: uuid.UUID, user: CurrentUser, db: DbSession
) -> None:
    network = await db.get(Network, network_id)
    if network is None:
        raise HTTPException(status_code=404, detail="Red no encontrada")
    await ensure_permission(
        db, user, Permission.NETWORK_DELETE, project_id=network.project_id
    )
    try:
        await sdn_service.delete_network(db, network)
    except sdn_service.SdnError as e:
        raise HTTPException(status_code=502, detail=f"Error SDN: {e}")
