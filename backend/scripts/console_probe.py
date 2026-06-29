"""Prueba COMPLETA de la consola: POST crea sesión, ws hace RFB + VNC-Auth (DES
con el ticket) y comprueba el SecurityResult. Replica lo que hace noVNC.
Uso: python scripts/console_probe.py <token> <vm_uuid> <host:port>
"""
import asyncio
import sys

import requests
import websockets
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes


def _vnc_response(password: str, challenge: bytes) -> bytes:
    key = password.encode()[:8].ljust(8, b"\x00")
    # VNC invierte el orden de bits de cada byte de la clave.
    key = bytes(int(f"{b:08b}"[::-1], 2) for b in key)
    cipher = Cipher(algorithms.TripleDES(key * 3), modes.ECB())  # k1=k2=k3 => DES simple
    enc = cipher.encryptor()
    return enc.update(challenge) + enc.finalize()


async def main() -> None:
    token, vm_id, base = sys.argv[1], sys.argv[2], sys.argv[3]
    r = requests.post(
        f"http://{base}/api/v1/vms/{vm_id}/console",
        headers={"Authorization": f"Bearer {token}"}, timeout=10,
    )
    print("POST /console:", r.status_code)
    data = r.json()
    console_id, ticket = data["console_id"], data["ticket"]

    url = f"ws://{base}/api/v1/vms/{vm_id}/console/ws?console_id={console_id}"
    async with websockets.connect(url, open_timeout=10) as ws:
        ver = await asyncio.wait_for(ws.recv(), 10)
        print("version:", ver)
        await ws.send(b"RFB 003.008\n")
        sec = await asyncio.wait_for(ws.recv(), 10)
        sec = sec if isinstance(sec, bytes) else sec.encode()
        types = list(sec[1 : 1 + sec[0]])
        print("security types:", types)
        await ws.send(bytes([2]))  # elegimos VNC Auth
        challenge = await asyncio.wait_for(ws.recv(), 10)
        challenge = challenge if isinstance(challenge, bytes) else challenge.encode()
        await ws.send(_vnc_response(ticket, challenge))
        result = await asyncio.wait_for(ws.recv(), 10)
        result = result if isinstance(result, bytes) else result.encode()
        code = int.from_bytes(result[:4], "big")
        print("SecurityResult:", code, "=> AUTENTICADO" if code == 0 else "=> FALLO AUTH")


asyncio.run(main())
