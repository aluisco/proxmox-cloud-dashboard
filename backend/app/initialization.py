"""Inicialización al arranque: crea tablas y siembra datos base.

Para el laboratorio usamos create_all (rápido de iterar). Cuando el esquema se
estabilice migramos a Alembic. La siembra es idempotente: se puede ejecutar en
cada arranque sin duplicar.
"""
import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.crypto import encrypt
from app.core.database import AsyncSessionLocal, engine
from app.core.permissions import SYSTEM_ROLE_DEFINITIONS, Scope
from app.core.security import hash_password
from app.models.base import Base
from app.models.provider import Provider
from app.models.rbac import Role, RoleAssignment
from app.models.user import User

logger = logging.getLogger(__name__)


async def create_tables() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def _seed_system_roles(db: AsyncSession) -> dict[str, Role]:
    roles: dict[str, Role] = {}
    for name, definition in SYSTEM_ROLE_DEFINITIONS.items():
        result = await db.execute(
            select(Role).where(Role.name == name, Role.organization_id.is_(None))
        )
        role = result.scalar_one_or_none()
        if role is None:
            role = Role(
                name=name,
                description=definition["description"],
                scope=definition["scope"],
                is_system=True,
                permissions=list(definition["permissions"]),
                organization_id=None,
            )
            db.add(role)
            logger.info("Rol de sistema creado: %s", name)
        else:
            # Mantener permisos al día si cambia el catálogo.
            role.permissions = list(definition["permissions"])
        roles[name] = role
    await db.flush()
    return roles


async def _seed_admin(db: AsyncSession, roles: dict[str, Role]) -> None:
    result = await db.execute(
        select(User).where(User.email == settings.BOOTSTRAP_ADMIN_EMAIL)
    )
    admin = result.scalar_one_or_none()
    if admin is None:
        admin = User(
            email=settings.BOOTSTRAP_ADMIN_EMAIL,
            full_name="Platform Admin",
            hashed_password=hash_password(settings.BOOTSTRAP_ADMIN_PASSWORD),
            is_active=True,
            is_superuser=True,
            organization_id=None,
        )
        db.add(admin)
        await db.flush()
        logger.info("Admin de bootstrap creado: %s", admin.email)

    # Asignación provider_admin en scope SYSTEM (idempotente).
    provider_admin = roles["provider_admin"]
    existing = await db.execute(
        select(RoleAssignment).where(
            RoleAssignment.user_id == admin.id,
            RoleAssignment.role_id == provider_admin.id,
            RoleAssignment.scope == Scope.SYSTEM,
        )
    )
    if existing.scalar_one_or_none() is None:
        db.add(
            RoleAssignment(
                user_id=admin.id,
                role_id=provider_admin.id,
                scope=Scope.SYSTEM,
            )
        )


async def _seed_provider(db: AsyncSession) -> None:
    if not settings.PROXMOX_SEED:
        return
    result = await db.execute(
        select(Provider).where(Provider.name == settings.PROXMOX_PROVIDER_NAME)
    )
    if result.scalar_one_or_none() is not None:
        return

    hosts = [h.strip() for h in settings.PROXMOX_HOSTS.split(",") if h.strip()]
    if not hosts:
        logger.warning("PROXMOX_SEED=true pero PROXMOX_HOSTS está vacío; se omite.")
        return

    secret = (
        settings.PROXMOX_TOKEN_VALUE
        if settings.PROXMOX_AUTH_METHOD == "token"
        else settings.PROXMOX_PASSWORD
    )
    db.add(
        Provider(
            name=settings.PROXMOX_PROVIDER_NAME,
            description="Sembrado desde variables de entorno",
            hosts=hosts,
            port=settings.PROXMOX_PORT,
            username=settings.PROXMOX_USERNAME,
            auth_method=settings.PROXMOX_AUTH_METHOD,
            token_name=settings.PROXMOX_TOKEN_NAME or None,
            secret_encrypted=encrypt(secret),
            verify_ssl=settings.PROXMOX_VERIFY_SSL,
        )
    )
    logger.info("Provider sembrado: %s (%s)", settings.PROXMOX_PROVIDER_NAME, hosts)


async def init_db() -> None:
    await create_tables()
    async with AsyncSessionLocal() as db:
        roles = await _seed_system_roles(db)
        await _seed_admin(db, roles)
        await _seed_provider(db)
        await db.commit()
    logger.info("Inicialización completada.")
