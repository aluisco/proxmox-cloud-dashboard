"""Aprovisionamiento y gestión de VMs del tenant."""
import uuid

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession, ensure_permission
from app.core.permissions import Permission
from app.models.sdn import Network
from app.models.sshkey import SshKey
from app.models.tenant import Project
from app.models.vm import VirtualMachine
from app.schemas.vm import (
    TemplateOut,
    VmCreate,
    VmOut,
    VmPowerRequest,
    VmStatusOut,
)
from app.services import vm as vm_service
from app.services.sdn import get_active_connector

router = APIRouter(prefix="/vms", tags=["vms"])


@router.get("/templates", response_model=list[TemplateOut])
async def list_templates(user: CurrentUser, db: DbSession) -> list[TemplateOut]:
    """Plantillas (imágenes) disponibles en el clúster para desplegar."""
    conn = await get_active_connector(db)
    resources = await conn.cluster_resources()
    return [
        TemplateOut(vmid=int(r["vmid"]), name=r.get("name", str(r["vmid"])), node=r["node"])
        for r in resources
        if r.get("type") == "qemu" and r.get("template") == 1
    ]


@router.get("", response_model=list[VmOut])
async def list_vms(
    project_id: uuid.UUID, user: CurrentUser, db: DbSession
) -> list[VirtualMachine]:
    await ensure_permission(db, user, Permission.VM_READ, project_id=project_id)
    result = await db.execute(
        select(VirtualMachine)
        .where(VirtualMachine.project_id == project_id)
        .order_by(VirtualMachine.name)
    )
    return list(result.scalars().all())


@router.post("", response_model=VmOut, status_code=status.HTTP_201_CREATED)
async def create_vm(payload: VmCreate, user: CurrentUser, db: DbSession) -> VirtualMachine:
    project = await db.get(Project, payload.project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Proyecto no encontrado")
    await ensure_permission(db, user, Permission.VM_CREATE, project_id=project.id)

    network = await db.get(Network, payload.network_id)
    if network is None or network.project_id != project.id:
        raise HTTPException(
            status_code=400,
            detail="Red inválida: la VM debe ir en una red de este proyecto",
        )

    # Reunir las claves públicas: las seleccionadas (del proyecto) + la suelta.
    keys: list[str] = []
    if payload.ssh_key_ids:
        result = await db.execute(
            select(SshKey).where(
                SshKey.id.in_(payload.ssh_key_ids),
                SshKey.project_id == project.id,
            )
        )
        keys.extend(k.public_key for k in result.scalars().all())
    if payload.ssh_key:
        keys.append(payload.ssh_key.strip())
    ssh_key_blob = "\n".join(keys) if keys else None

    try:
        return await vm_service.create_vm(
            db, project,
            name=payload.name, template_vmid=payload.template_vmid,
            cores=payload.cores, memory_mb=payload.memory_mb, disk_gb=payload.disk_gb,
            network=network, ip_address=payload.ip_address,
            username=payload.username,
            ssh_key=ssh_key_blob, start=payload.start,
        )
    except vm_service.VmError as e:
        raise HTTPException(status_code=400, detail=str(e))


async def _get_vm_for_action(
    db: DbSession, user: CurrentUser, vm_id: uuid.UUID, permission: Permission
) -> VirtualMachine:
    vm = await db.get(VirtualMachine, vm_id)
    if vm is None:
        raise HTTPException(status_code=404, detail="VM no encontrada")
    await ensure_permission(db, user, permission, project_id=vm.project_id)
    return vm


@router.get("/{vm_id}/status", response_model=VmStatusOut)
async def vm_status(vm_id: uuid.UUID, user: CurrentUser, db: DbSession) -> VmStatusOut:
    vm = await _get_vm_for_action(db, user, vm_id, Permission.VM_READ)
    data = await vm_service.live_status(db, vm)
    return VmStatusOut(
        vmid=vm.vmid,
        status=data.get("status", "unknown"),
        uptime=data.get("uptime"),
        raw=data,
    )


@router.post("/{vm_id}/power", response_model=VmStatusOut)
async def vm_power(
    vm_id: uuid.UUID, payload: VmPowerRequest, user: CurrentUser, db: DbSession
) -> VmStatusOut:
    vm = await _get_vm_for_action(db, user, vm_id, Permission.VM_POWER)
    try:
        await vm_service.power_action(db, vm, payload.action)
    except vm_service.VmError as e:
        raise HTTPException(status_code=400, detail=str(e))
    data = await vm_service.live_status(db, vm)
    return VmStatusOut(vmid=vm.vmid, status=data.get("status", "unknown"), raw=data)


@router.delete("/{vm_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_vm(vm_id: uuid.UUID, user: CurrentUser, db: DbSession) -> None:
    vm = await _get_vm_for_action(db, user, vm_id, Permission.VM_DELETE)
    try:
        await vm_service.delete_vm(db, vm)
    except vm_service.VmError as e:
        raise HTTPException(status_code=400, detail=str(e))
