"""Consola noVNC: REST crea la sesión (vncproxy) y el WebSocket reenvía el VNC.

Flujo:
1. POST /vms/{id}/console  -> autoriza (VM_CONSOLE), abre vncproxy en Proxmox,
   guarda la sesión en Redis (TTL corto) y devuelve {console_id, ticket}.
   El `ticket` es la contraseña VNC que noVNC necesita (RFB VNC-Auth).
2. WS /vms/{id}/console/ws?console_id=...  -> recupera la sesión (un solo uso),
   conecta al vncwebsocket de Proxmox y reenvía bytes. Sin JWT en la URL.
"""
import asyncio
import json
import logging
import secrets
import uuid
from urllib.parse import quote

import websockets
from fastapi import APIRouter, HTTPException, WebSocket, status
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession, ensure_permission
from app.core.permissions import Permission
from app.core.redis_client import redis_client
from app.models.provider import Provider
from app.models.vm import VirtualMachine
from app.services import console as console_service
from app.services.proxmox import ProxmoxConnector

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/vms", tags=["console"])

_SESSION_TTL = 120  # segundos para usar el console_id


def _key(console_id: str) -> str:
    return f"console:{console_id}"


@router.post("/{vm_id}/console")
async def create_console(vm_id: uuid.UUID, user: CurrentUser, db: DbSession) -> dict:
    vm = await db.get(VirtualMachine, vm_id)
    if vm is None:
        raise HTTPException(status_code=404, detail="VM no encontrada")
    await ensure_permission(db, user, Permission.VM_CONSOLE, project_id=vm.project_id)

    provider = (
        await db.execute(select(Provider).where(Provider.is_active.is_(True)).limit(1))
    ).scalar_one_or_none()
    if provider is None:
        raise HTTPException(status_code=502, detail="Sin provider activo")

    try:
        conn = ProxmoxConnector(provider)
        ip = await console_service.node_ip(conn, vm.node)
        session = await console_service.open_vnc(provider, ip, vm.node, vm.vmid)
    except Exception as e:  # noqa: BLE001
        logger.warning("No se pudo abrir vncproxy: %s", e)
        raise HTTPException(status_code=502, detail="No se pudo abrir la consola")

    console_id = secrets.token_urlsafe(32)
    await redis_client.set(
        _key(console_id),
        json.dumps({
            "node": vm.node, "vmid": vm.vmid,
            "node_ip": session.node_ip, "port": session.port,
            "vncticket": session.vncticket, "auth_cookie": session.auth_cookie,
            "proxmox_port": session.proxmox_port,
        }),
        ex=_SESSION_TTL,
    )
    # El ticket es la contraseña VNC para noVNC; el console_id abre el ws.
    return {"console_id": console_id, "ticket": session.vncticket}


async def _relay(client: WebSocket, upstream) -> None:
    async def c2u() -> None:
        try:
            while True:
                await upstream.send(await client.receive_bytes())
        except Exception:  # noqa: BLE001
            pass

    async def u2c() -> None:
        try:
            async for data in upstream:
                await client.send_bytes(data if isinstance(data, bytes) else data.encode())
        except Exception:  # noqa: BLE001
            pass

    t1 = asyncio.create_task(c2u())
    t2 = asyncio.create_task(u2c())
    _, pending = await asyncio.wait({t1, t2}, return_when=asyncio.FIRST_COMPLETED)
    for t in pending:
        t.cancel()


@router.websocket("/{vm_id}/console/ws")
async def console_ws(websocket: WebSocket, vm_id: uuid.UUID, console_id: str | None = None) -> None:
    raw = await redis_client.get(_key(console_id)) if console_id else None
    if not raw:
        await websocket.close(code=4401)
        return
    await redis_client.delete(_key(console_id))  # un solo uso
    s = json.loads(raw)

    requested = websocket.scope.get("subprotocols") or []
    await websocket.accept(subprotocol="binary" if "binary" in requested else None)

    url = (
        f"wss://{s['node_ip']}:{s['proxmox_port']}/api2/json"
        f"/nodes/{s['node']}/qemu/{s['vmid']}/vncwebsocket"
        f"?port={s['port']}&vncticket={quote(s['vncticket'], safe='')}"
    )
    try:
        async with websockets.connect(
            url,
            extra_headers=[("Cookie", f"PVEAuthCookie={s['auth_cookie']}")],
            subprotocols=["binary"],
            ssl=console_service.ssl_context(),
            max_size=None,
            open_timeout=10,
        ) as upstream:
            await _relay(websocket, upstream)
    except Exception as e:  # noqa: BLE001
        logger.warning("Fallo en el relay de consola: %s", e)
    finally:
        try:
            await websocket.close()
        except Exception:  # noqa: BLE001
            pass
