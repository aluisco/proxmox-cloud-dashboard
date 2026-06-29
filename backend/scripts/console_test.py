"""Prueba el relay de consola: conecta al ws y lee el saludo RFB del VNC de QEMU.
Uso: python scripts/console_test.py <access_token> <vm_uuid>
"""
import asyncio
import sys

import websockets


async def main() -> None:
    token, vm_id = sys.argv[1], sys.argv[2]
    base = sys.argv[3] if len(sys.argv) > 3 else "localhost:8000"
    url = f"ws://{base}/api/v1/vms/{vm_id}/console/ws?token={token}"
    # Sin subprotocols: replica lo que hace el navegador con noVNC.
    print("URL:", base)
    async with websockets.connect(url, open_timeout=10) as ws:
        data = await asyncio.wait_for(ws.recv(), timeout=10)
        raw = data if isinstance(data, bytes) else data.encode()
        print("PRIMEROS BYTES:", raw[:16])
        print("ES_RFB:", raw[:3] == b"RFB")


asyncio.run(main())
