"""Servicio SDN (este-oeste): aprovisiona zonas EVPN y VNets en Proxmox.

- Asigna VNIs/handles globalmente únicos desde la DB (sin colisiones; ni el
  admin ni el cliente ven nunca un VNI).
- Crea los recursos REALES en el SDN de Proxmox y aplica la config.
NO toca el FortiGate: el borde norte-sur es otra rebanada.
"""
import logging

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.provider import Provider
from app.models.sdn import Network, SdnZone
from app.models.tenant import Project
from app.services.proxmox import ProxmoxConnector

logger = logging.getLogger(__name__)


class SdnError(Exception):
    """Fallo aprovisionando recursos SDN."""


async def get_active_connector(db: AsyncSession) -> ProxmoxConnector:
    """Conector al clúster activo (de momento, single-cluster: el primero)."""
    result = await db.execute(
        select(Provider).where(Provider.is_active.is_(True)).limit(1)
    )
    provider = result.scalar_one_or_none()
    if provider is None:
        raise SdnError("No hay ningún Provider Proxmox activo")
    return ProxmoxConnector(provider)


async def _alloc(db: AsyncSession, column, start: int, end: int) -> int:
    """Devuelve el siguiente entero libre en [start, end] para esa columna."""
    current = (await db.execute(select(func.max(column)))).scalar()
    nxt = start if current is None else current + 1
    if nxt > end:
        raise SdnError(f"Pool de VNIs agotado ({start}-{end})")
    return nxt


async def _ensure_controller(conn: ProxmoxConnector, db: AsyncSession) -> None:
    """Crea el controller EVPN global si no existe (peers = hosts del provider)."""
    name = settings.SDN_EVPN_CONTROLLER
    existing = await conn.get("cluster/sdn/controllers")
    names = {c.get("controller") for c in (existing or [])}
    if name in names:
        return
    peers = ",".join(conn.provider.hosts)
    await conn.post(
        "cluster/sdn/controllers",
        controller=name, type="evpn", asn=settings.SDN_EVPN_ASN, peers=peers,
    )
    logger.info("Controller EVPN '%s' creado (asn=%s)", name, settings.SDN_EVPN_ASN)


async def _apply(conn: ProxmoxConnector) -> None:
    await conn.put("cluster/sdn")


async def provision_zone(
    db: AsyncSession, organization_id, conn: ProxmoxConnector | None = None
) -> SdnZone:
    """Garantiza la zona EVPN (VRF) del tenant. Idempotente."""
    existing = await db.execute(
        select(SdnZone).where(SdnZone.organization_id == organization_id)
    )
    zone = existing.scalar_one_or_none()
    if zone is not None:
        return zone

    conn = conn or await get_active_connector(db)
    await _ensure_controller(conn, db)

    vrf_vni = await _alloc(db, SdnZone.vrf_vni, settings.SDN_VRF_VNI_START, settings.SDN_VRF_VNI_END)
    handle = f"z{vrf_vni}"  # <=8 chars

    await conn.post(
        "cluster/sdn/zones",
        zone=handle, type="evpn",
        controller=settings.SDN_EVPN_CONTROLLER,
        **{"vrf-vxlan": vrf_vni}, ipam="pve", mtu=1450,
    )
    await _apply(conn)

    zone = SdnZone(
        organization_id=organization_id,
        proxmox_zone=handle,
        vrf_vni=vrf_vni,
        status="active",
    )
    db.add(zone)
    await db.flush()
    await db.refresh(zone)
    logger.info("Zona EVPN '%s' (vrf-vxlan=%s) creada para org %s", handle, vrf_vni, organization_id)
    return zone


async def create_network(
    db: AsyncSession, project: Project, name: str, cidr: str, gateway: str
) -> Network:
    """Crea una VNet+subred en la zona del tenant y la aplica."""
    conn = await get_active_connector(db)
    zone = await provision_zone(db, project.organization_id, conn)

    vni = await _alloc(db, Network.vni, settings.SDN_L2_VNI_START, settings.SDN_L2_VNI_END)
    handle = f"v{vni}"  # <=8 chars

    await conn.post("cluster/sdn/vnets", vnet=handle, zone=zone.proxmox_zone, tag=vni)
    await conn.post(
        f"cluster/sdn/vnets/{handle}/subnets",
        subnet=cidr, type="subnet", gateway=gateway,
    )
    await _apply(conn)

    network = Network(
        project_id=project.id,
        zone_id=zone.id,
        name=name,
        proxmox_vnet=handle,
        vni=vni,
        cidr=cidr,
        gateway=gateway,
        status="active",
    )
    db.add(network)
    await db.flush()
    await db.refresh(network)
    logger.info("VNet '%s' (vni=%s, %s) creada en zona %s", handle, vni, cidr, zone.proxmox_zone)
    return network


async def _zone_for_org(db: AsyncSession, organization_id) -> SdnZone | None:
    result = await db.execute(
        select(SdnZone).where(SdnZone.organization_id == organization_id)
    )
    return result.scalar_one_or_none()


async def _delete_vnet_resources(
    conn: ProxmoxConnector, zone_handle: str, network: Network
) -> None:
    """Borra subred + vnet de una red en Proxmox (sin apply; se aplica fuera)."""
    subnet_id = f"{zone_handle}-{network.cidr.replace('/', '-')}"
    try:
        await conn.delete(f"cluster/sdn/vnets/{network.proxmox_vnet}/subnets/{subnet_id}")
    except Exception as e:  # noqa: BLE001 - la subred puede no existir
        logger.warning("No se pudo borrar subred %s: %s", subnet_id, e)
    await conn.delete(f"cluster/sdn/vnets/{network.proxmox_vnet}")


async def delete_network(db: AsyncSession, network: Network) -> None:
    """Borra la VNet (y su subred) en Proxmox y el registro."""
    conn = await get_active_connector(db)
    zone = await db.get(SdnZone, network.zone_id)
    if zone is not None:
        await _delete_vnet_resources(conn, zone.proxmox_zone, network)
        await _apply(conn)
    await db.delete(network)


async def deprovision_project_networks(db: AsyncSession, project: Project) -> None:
    """Borra en Proxmox todas las VNets de un proyecto (la zona se mantiene)."""
    nets = (
        await db.execute(select(Network).where(Network.project_id == project.id))
    ).scalars().all()
    if not nets:
        return
    zone = await _zone_for_org(db, project.organization_id)
    if zone is None:
        return
    conn = await get_active_connector(db)
    for n in nets:
        await _delete_vnet_resources(conn, zone.proxmox_zone, n)
    await _apply(conn)


async def deprovision_zone(db: AsyncSession, organization_id) -> None:
    """Borra en Proxmox toda la red de un tenant: sus VNets y la zona EVPN.

    No borra filas de la DB (el cascade del borrado de la org se encarga).
    """
    zone = await _zone_for_org(db, organization_id)
    if zone is None:
        return
    conn = await get_active_connector(db)
    nets = (
        await db.execute(select(Network).where(Network.zone_id == zone.id))
    ).scalars().all()
    for n in nets:
        await _delete_vnet_resources(conn, zone.proxmox_zone, n)
    await conn.delete(f"cluster/sdn/zones/{zone.proxmox_zone}")
    await _apply(conn)
    logger.info("Zona EVPN '%s' deprovisionada (org %s)", zone.proxmox_zone, organization_id)
