"""Poller de inventario: refresca el caché Redis con el estado del clúster.

Idea clave (rendimiento): el frontend NUNCA consulta Proxmox por request. Un
bucle en segundo plano hace 1-2 llamadas cluster-wide cada N segundos y vuelca
un snapshot a Redis. Las lecturas salen del caché (~0 ms). Proxmox sigue siendo
la fuente de verdad; el caché solo es una copia caliente que no diverge.
"""
import asyncio
import json
import logging
import time
import uuid
from typing import Any

from sqlalchemy import select

from app.core.config import settings
from app.core.redis_client import redis_client
from app.core.database import AsyncSessionLocal
from app.models.provider import Provider
from app.services.proxmox import ProxmoxConnector

logger = logging.getLogger(__name__)

_CACHE_PREFIX = "inventory:"


def _cache_key(provider_id: uuid.UUID) -> str:
    return f"{_CACHE_PREFIX}{provider_id}"


def _cluster_name(status: list[dict[str, Any]]) -> str | None:
    """Descubre el nombre del clúster del propio Proxmox (no hardcodeado)."""
    for item in status:
        if item.get("type") == "cluster":
            return item.get("name")
    return None


async def refresh_provider(provider: Provider) -> dict[str, Any]:
    """Consulta un provider y guarda su snapshot en Redis. Devuelve el snapshot."""
    connector = ProxmoxConnector(provider)
    snapshot: dict[str, Any] = {
        "provider_id": str(provider.id),
        "provider_name": provider.name,
        "fetched_at": time.time(),
    }
    try:
        resources = await connector.cluster_resources()
        status = await connector.cluster_status()
        snapshot.update(
            {
                "ok": True,
                "cluster_name": _cluster_name(status),
                "resources": resources,
                "status": status,
                "nodes": [r for r in resources if r.get("type") == "node"],
                "error": None,
            }
        )
    except Exception as e:  # noqa: BLE001
        logger.error("Fallo al refrescar provider %s: %s", provider.name, e)
        snapshot.update({"ok": False, "error": str(e)})

    await redis_client.set(_cache_key(provider.id), json.dumps(snapshot))
    return snapshot


async def get_cached_inventory(provider_id: uuid.UUID) -> dict[str, Any] | None:
    raw = await redis_client.get(_cache_key(provider_id))
    return json.loads(raw) if raw else None


async def _poll_once() -> None:
    async with AsyncSessionLocal() as db:
        result = await db.execute(select(Provider).where(Provider.is_active.is_(True)))
        providers = list(result.scalars().all())
    for provider in providers:
        await refresh_provider(provider)


async def poller_loop() -> None:
    """Bucle infinito; se lanza como tarea en el lifespan de la app."""
    interval = settings.INVENTORY_POLL_SECONDS
    logger.info("Poller de inventario iniciado (cada %ss)", interval)
    while True:
        try:
            await _poll_once()
        except Exception as e:  # noqa: BLE001 - nunca matar el bucle
            logger.error("Error en ciclo del poller: %s", e)
        await asyncio.sleep(interval)
