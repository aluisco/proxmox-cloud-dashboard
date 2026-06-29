"""Servicio de aprovisionamiento de VMs.

Despliegue automático: clona una plantilla cloud-init, ajusta CPU/RAM/disco,
conecta la VM a la red (VNet) del tenant, le asigna IP (IPAM simple) y la
arranca. Crea la VM REAL en Proxmox; en la DB solo guardamos la propiedad.
Aplica cuotas del tenant. Más adelante: "flavors" (specs predefinidas) encima.
"""
import asyncio
import ipaddress
import logging
import time
from urllib.parse import quote

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.ipam import IpAllocation
from app.models.sdn import Network
from app.models.tenant import Organization, Project
from app.models.vm import VirtualMachine
from app.services.proxmox import ProxmoxConnector
from app.services.sdn import get_active_connector

logger = logging.getLogger(__name__)


class VmError(Exception):
    """Fallo aprovisionando o gestionando una VM."""


async def _wait_task(conn: ProxmoxConnector, node: str, upid: str, timeout: int = 180) -> None:
    """Espera a que termine una tarea de Proxmox (p.ej. el clonado)."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        status = await conn.get(f"nodes/{node}/tasks/{upid}/status")
        if status.get("status") == "stopped":
            if status.get("exitstatus") not in ("OK", None):
                raise VmError(f"Tarea Proxmox falló: {status.get('exitstatus')}")
            return
        await asyncio.sleep(2)
    raise VmError("Timeout esperando la tarea de Proxmox")


async def _template_node(conn: ProxmoxConnector, template_vmid: int) -> str:
    """Nodo donde vive la plantilla (colocamos la VM ahí; storage local en lab)."""
    resources = await conn.cluster_resources()
    for r in resources:
        if r.get("type") == "qemu" and int(r.get("vmid", -1)) == template_vmid:
            return r["node"]
    raise VmError(f"Plantilla {template_vmid} no encontrada en el clúster")


async def _check_quota(
    db: AsyncSession, organization_id, add_cores: int, add_mem_mb: int
) -> None:
    org = await db.get(Organization, organization_id)
    if org is None:
        raise VmError("Organización no encontrada")
    # Suma de recursos ya comprometidos por las VMs del tenant.
    used = await db.execute(
        select(
            func.coalesce(func.sum(VirtualMachine.cores), 0),
            func.coalesce(func.sum(VirtualMachine.memory_mb), 0),
        )
        .join(Project, Project.id == VirtualMachine.project_id)
        .where(Project.organization_id == organization_id)
    )
    used_cores, used_mem = used.one()
    if org.quota_vcpus is not None and used_cores + add_cores > org.quota_vcpus:
        raise VmError(
            f"Cuota de vCPU superada ({used_cores}+{add_cores} > {org.quota_vcpus})"
        )
    if org.quota_memory_mb is not None and used_mem + add_mem_mb > org.quota_memory_mb:
        raise VmError(
            f"Cuota de RAM superada ({used_mem}+{add_mem_mb} > {org.quota_memory_mb} MB)"
        )


async def _used_ips(db: AsyncSession, network: Network) -> set[str]:
    rows = await db.execute(
        select(IpAllocation.ip_address).where(IpAllocation.network_id == network.id)
    )
    return set(rows.scalars().all())


async def reserve_ip(
    db: AsyncSession, network: Network, manual: str | None
) -> tuple[str, IpAllocation]:
    """Reserva una IP en la tabla IPAM: manual (validada y libre) o automática.

    Inserta la reserva (unicidad network+ip evita duplicados). Si el resto del
    aprovisionamiento falla, la transacción revierte y la IP se libera sola.
    """
    net = ipaddress.ip_network(network.cidr, strict=False)
    gw = ipaddress.ip_address(network.gateway)
    used = await _used_ips(db, network)

    if manual:
        try:
            addr = ipaddress.ip_address(manual)
        except ValueError:
            raise VmError(f"IP inválida: {manual}")
        if addr not in net.hosts():
            raise VmError(f"La IP {manual} no pertenece a la subred {network.cidr}")
        if addr == gw:
            raise VmError(f"La IP {manual} es el gateway de la red")
        if str(addr) in used:
            raise VmError(f"La IP {manual} ya está en uso en esta red")
        ip = str(addr)
    else:
        ip = None
        for host in net.hosts():
            if host == gw or str(host) in used:
                continue
            ip = str(host)
            break
        if ip is None:
            raise VmError(f"Sin IPs libres en {network.cidr}")

    alloc = IpAllocation(network_id=network.id, ip_address=ip)
    db.add(alloc)
    await db.flush()
    return ip, alloc


async def create_vm(
    db: AsyncSession,
    project: Project,
    *,
    name: str,
    template_vmid: int,
    cores: int,
    memory_mb: int,
    disk_gb: int,
    network: Network,
    ip_address: str | None = None,
    username: str | None = None,
    ssh_key: str | None = None,
    start: bool = True,
) -> VirtualMachine:
    await _check_quota(db, project.organization_id, cores, memory_mb)
    conn = await get_active_connector(db)

    node = await _template_node(conn, template_vmid)
    newid = int(await conn.get("cluster/nextid"))

    # IP: manual (validada y libre) o automática, registrada en IPAM.
    ip_address, ip_alloc = await reserve_ip(db, network, ip_address)

    # Todo el aprovisionamiento en Proxmox va en un bloque con rollback: si algo
    # falla tras el clon, destruimos la VM a medio crear (no dejar huérfanos).
    masklen = ipaddress.ip_network(network.cidr, strict=False).prefixlen
    try:
        # 1) Clonar la plantilla (full clone) y esperar a que termine.
        upid = await conn.post(
            f"nodes/{node}/qemu/{template_vmid}/clone",
            newid=newid, name=name, full=1,
        )
        await _wait_task(conn, node, upid)

        # 2) Configurar CPU/RAM, red (VNet del tenant) y cloud-init.
        cfg: dict = {
            "cores": cores,
            "memory": memory_mb,
            # Display VGA estándar para que la consola noVNC muestre la pantalla
            # (la plantilla podría venir con salida serie, que sale en blanco).
            "vga": "std",
            # La VM SIEMPRE va en la VNet del tenant (nunca en vmbr0 de gestión).
            "net0": f"virtio,bridge={network.proxmox_vnet}",
            "ipconfig0": f"ip={ip_address}/{masklen},gw={network.gateway}",
        }
        # Sin ciuser -> Proxmox aplica la llave al usuario por defecto de la
        # imagen (debian, ubuntu, ...), que ya trae sudo sin contraseña. Solo lo
        # fijamos si se pide otro usuario explícitamente. Acceso = solo ssh-key
        # (las imágenes cloud no permiten root ni password por SSH).
        if username:
            cfg["ciuser"] = username
        if ssh_key:
            # Proxmox exige el valor de sshkeys URL-encoded.
            cfg["sshkeys"] = quote(ssh_key, safe="")
        await conn.post(f"nodes/{node}/qemu/{newid}/config", **cfg)

        # 3) Redimensionar disco si se pidió mayor que el de la imagen.
        try:
            await conn.put(f"nodes/{node}/qemu/{newid}/resize", disk="scsi0", size=f"{disk_gb}G")
        except Exception as e:  # noqa: BLE001 - falla si pides <= tamaño actual
            logger.warning("No se pudo redimensionar disco de %s: %s", newid, e)

        # 4) Arrancar.
        if start:
            await conn.post(f"nodes/{node}/qemu/{newid}/status/start")
    except Exception as exc:
        logger.error("Fallo creando VM %s; revirtiendo clon en Proxmox: %s", newid, exc)
        try:
            await conn.post(f"nodes/{node}/qemu/{newid}/status/stop")
        except Exception:  # noqa: BLE001
            pass
        try:
            await conn.delete(f"nodes/{node}/qemu/{newid}", purge=1)
        except Exception as cleanup_err:  # noqa: BLE001
            logger.error("No se pudo limpiar la VM huérfana %s: %s", newid, cleanup_err)
        raise VmError(f"No se pudo aprovisionar la VM: {exc}") from exc

    vm = VirtualMachine(
        project_id=project.id,
        network_id=network.id,
        name=name,
        vmid=newid,
        node=node,
        cores=cores,
        memory_mb=memory_mb,
        disk_gb=disk_gb,
        ip_address=ip_address,
        template_vmid=template_vmid,
        status="active",
    )
    db.add(vm)
    await db.flush()
    ip_alloc.vm_id = vm.id  # vincula la reserva IPAM a la VM
    await db.flush()
    await db.refresh(vm)
    logger.info("VM %s (vmid=%s) creada en %s para proyecto %s", name, newid, node, project.id)
    return vm


_POWER_ACTIONS = {"start", "stop", "shutdown", "reboot"}


async def power_action(db: AsyncSession, vm: VirtualMachine, action: str) -> None:
    if action not in _POWER_ACTIONS:
        raise VmError(f"Acción inválida: {action}")
    conn = await get_active_connector(db)
    await conn.post(f"nodes/{vm.node}/qemu/{vm.vmid}/status/{action}")


async def live_status(db: AsyncSession, vm: VirtualMachine) -> dict:
    """Estado en vivo desde Proxmox (no cacheado)."""
    conn = await get_active_connector(db)
    try:
        return await conn.get(f"nodes/{vm.node}/qemu/{vm.vmid}/status/current")
    except Exception as e:  # noqa: BLE001
        return {"status": "unknown", "error": str(e)}


async def delete_vm(db: AsyncSession, vm: VirtualMachine) -> None:
    conn = await get_active_connector(db)
    try:
        await conn.post(f"nodes/{vm.node}/qemu/{vm.vmid}/status/stop")
        await asyncio.sleep(2)
    except Exception:  # noqa: BLE001 - puede estar ya parada
        pass
    await conn.delete(f"nodes/{vm.node}/qemu/{vm.vmid}", purge=1, **{"destroy-unreferenced-disks": 1})
    await db.delete(vm)


async def delete_project_vms(db: AsyncSession, project_id) -> None:
    """Destruye en Proxmox todas las VMs de un proyecto (al borrar proyecto/org)."""
    vms = (
        await db.execute(select(VirtualMachine).where(VirtualMachine.project_id == project_id))
    ).scalars().all()
    for vm in vms:
        await delete_vm(db, vm)


async def delete_org_vms(db: AsyncSession, organization_id) -> None:
    projects = (
        await db.execute(select(Project.id).where(Project.organization_id == organization_id))
    ).scalars().all()
    for pid in projects:
        await delete_project_vms(db, pid)
