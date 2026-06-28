"""Provider: un clúster Proxmox registrado.

Guarda SOLO cómo conectar (endpoints + credencial cifrada). Los nodos, VMs y
estado NO se persisten aquí: se descubren en vivo y se cachean en Redis. El
nombre del clúster tampoco se hardcodea: se descubre vía /cluster/status.
"""
from sqlalchemy import String
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDMixin


class Provider(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "providers"

    # Etiqueta humana del provider (NO es el nombre del clúster Proxmox).
    name: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(String(1024))

    # Endpoints del clúster para failover (cualquiera sirve: están en clúster).
    hosts: Mapped[list[str]] = mapped_column(ARRAY(String), nullable=False)
    port: Mapped[int] = mapped_column(default=8006, nullable=False)

    # Autenticación. El secreto va cifrado con Fernet (ver app.core.crypto).
    username: Mapped[str] = mapped_column(String(255), nullable=False)
    auth_method: Mapped[str] = mapped_column(String(16), default="password", nullable=False)
    token_name: Mapped[str | None] = mapped_column(String(128))
    secret_encrypted: Mapped[str] = mapped_column(String(1024), nullable=False)

    verify_ssl: Mapped[bool] = mapped_column(default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)
