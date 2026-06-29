"""Conector hacia un clúster Proxmox (proxmoxer) con failover de endpoints.

proxmoxer es síncrono (usa requests), así que toda llamada se ejecuta en un
hilo aparte con asyncio.to_thread para no bloquear el event loop.
"""
import asyncio
import logging
from typing import Any

from proxmoxer import ProxmoxAPI

from app.core.crypto import decrypt
from app.models.provider import Provider

logger = logging.getLogger(__name__)


class ProxmoxConnectionError(Exception):
    """No se pudo conectar a ningún endpoint del clúster."""


class ProxmoxConnector:
    """Envuelve un Provider. Prueba los hosts en orden hasta que uno responde."""

    def __init__(self, provider: Provider):
        self.provider = provider
        self._secret = decrypt(provider.secret_encrypted)

    def _build(self, host: str) -> ProxmoxAPI:
        p = self.provider
        common = dict(
            host=host,
            port=p.port,
            user=p.username,
            verify_ssl=p.verify_ssl,
            timeout=10,
        )
        if p.auth_method == "token":
            return ProxmoxAPI(token_name=p.token_name, token_value=self._secret, **common)
        return ProxmoxAPI(password=self._secret, **common)

    def _connect_sync(self) -> ProxmoxAPI:
        last_err: Exception | None = None
        for host in self.provider.hosts:
            try:
                api = self._build(host)
                api.version.get()  # valida la conexión
                return api
            except Exception as e:  # noqa: BLE001 - probamos el siguiente host
                last_err = e
                logger.warning("Proxmox host %s no responde: %s", host, e)
        raise ProxmoxConnectionError(
            f"Ningún endpoint respondió para provider '{self.provider.name}': {last_err}"
        )

    async def _client(self) -> ProxmoxAPI:
        return await asyncio.to_thread(self._connect_sync)

    # ---- Operaciones de lectura cluster-wide (para el poller) ----

    async def cluster_resources(self) -> list[dict[str, Any]]:
        api = await self._client()
        return await asyncio.to_thread(lambda: api.cluster.resources.get())

    async def cluster_status(self) -> list[dict[str, Any]]:
        api = await self._client()
        return await asyncio.to_thread(lambda: api.cluster.status.get())

    async def version(self) -> dict[str, Any]:
        api = await self._client()
        return await asyncio.to_thread(lambda: api.version.get())

    # ---- Acceso genérico por ruta (forma proxmoxer: api(path).metodo) ----

    async def get(self, path: str, **params: Any) -> Any:
        api = await self._client()
        return await asyncio.to_thread(lambda: api(path).get(**params))

    async def post(self, path: str, **data: Any) -> Any:
        api = await self._client()
        return await asyncio.to_thread(lambda: api(path).post(**data))

    async def put(self, path: str, **data: Any) -> Any:
        api = await self._client()
        return await asyncio.to_thread(lambda: api(path).put(**data))

    async def delete(self, path: str, **params: Any) -> Any:
        api = await self._client()
        return await asyncio.to_thread(lambda: api(path).delete(**params))
