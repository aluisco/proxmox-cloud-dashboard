"""Modelo de máquina virtual: registro de propiedad y specs pedidas.

Proxmox ejecuta la VM (fuente de verdad del estado en vivo). Aquí guardamos solo
lo que Proxmox no sabe: de qué proyecto/tenant es, a qué red está conectada, y
qué specs se pidieron. El estado real (running/stopped, RAM) se lee en vivo.
"""
import uuid
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from app.models.sdn import Network
    from app.models.tenant import Project


class VirtualMachine(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "virtual_machines"

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    network_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("networks.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    vmid: Mapped[int] = mapped_column(unique=True, nullable=False)   # VMID en Proxmox
    node: Mapped[str] = mapped_column(String(64), nullable=False)    # nodo de colocación

    cores: Mapped[int] = mapped_column(nullable=False)
    memory_mb: Mapped[int] = mapped_column(nullable=False)
    disk_gb: Mapped[int] = mapped_column(nullable=False)

    ip_address: Mapped[str | None] = mapped_column(String(39))
    template_vmid: Mapped[int | None] = mapped_column(nullable=True)
    # Estado del ciclo de vida nuestro (provisioning/active/error). El estado de
    # ejecución (running/stopped) se consulta en vivo a Proxmox.
    status: Mapped[str] = mapped_column(String(16), default="provisioning", nullable=False)

    project: Mapped["Project"] = relationship()
    network: Mapped["Network | None"] = relationship()
