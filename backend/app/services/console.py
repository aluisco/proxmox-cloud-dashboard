"""Sesión de consola VNC: abre vncproxy en Proxmox y da los datos para el relay.

El backend es el único que habla con Proxmox. Para la consola, pide a Proxmox
una sesión vncproxy (ticket + puerto) y luego el router reenvía el WebSocket
entre el navegador (noVNC) y Proxmox. Soporta auth por contraseña (la cookie
PVEAuthCookie es necesaria para el vncwebsocket).
"""
import asyncio
import ssl
from dataclasses import dataclass

import requests
import urllib3

from app.core.crypto import decrypt
from app.models.provider import Provider
from app.services.proxmox import ProxmoxConnector

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


class ConsoleError(Exception):
    pass


@dataclass
class VncSession:
    node_ip: str
    port: int
    auth_cookie: str   # PVEAuthCookie (ticket de sesión)
    vncticket: str     # ticket específico de la sesión VNC
    proxmox_port: int


async def node_ip(conn: ProxmoxConnector, node_name: str) -> str:
    status = await conn.cluster_status()
    for item in status:
        if item.get("type") == "node" and item.get("name") == node_name:
            ip = item.get("ip")
            if ip:
                return ip
    raise ConsoleError(f"No se pudo resolver la IP del nodo {node_name}")


async def open_vnc(provider: Provider, ip: str, node: str, vmid: int) -> VncSession:
    """Autentica y abre vncproxy (websocket=1) en el nodo que ejecuta la VM."""
    if provider.auth_method != "password":
        raise ConsoleError("La consola requiere auth por contraseña en el provider")
    secret = decrypt(provider.secret_encrypted)
    base = f"https://{ip}:{provider.port}/api2/json"

    def _do() -> VncSession:
        s = requests.Session()
        s.verify = False
        auth = s.post(
            f"{base}/access/ticket",
            data={"username": provider.username, "password": secret},
            timeout=10,
        ).json()["data"]
        ticket = auth["ticket"]
        csrf = auth["CSRFPreventionToken"]
        resp = s.post(
            f"{base}/nodes/{node}/qemu/{vmid}/vncproxy",
            data={"websocket": 1},
            headers={"Cookie": f"PVEAuthCookie={ticket}", "CSRFPreventionToken": csrf},
            timeout=10,
        )
        if resp.status_code != 200:
            raise ConsoleError(f"vncproxy falló: {resp.status_code} {resp.text}")
        d = resp.json()["data"]
        return VncSession(
            node_ip=ip, port=int(d["port"]),
            auth_cookie=ticket, vncticket=d["ticket"],
            proxmox_port=provider.port,
        )

    return await asyncio.to_thread(_do)


def ssl_context() -> ssl.SSLContext:
    """Contexto TLS que no verifica el cert autofirmado de Proxmox."""
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    return ctx
