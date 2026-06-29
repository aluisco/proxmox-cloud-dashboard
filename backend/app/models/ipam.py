"""IPAM: control de las IPs ocupadas por red.

Cada IP asignada (automática o manual) se registra aquí, con unicidad
(network_id, ip_address) que impide duplicados de verdad (no solo validación).
"""
import uuid
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from app.models.sdn import Network


class IpAllocation(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "ip_allocations"
    __table_args__ = (
        UniqueConstraint("network_id", "ip_address", name="uq_ip_per_network"),
    )

    network_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("networks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    ip_address: Mapped[str] = mapped_column(String(39), nullable=False)
    # VM dueña (si la hay). CASCADE: al borrar la VM se libera la IP (se borra esta fila).
    vm_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("virtual_machines.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )

    network: Mapped["Network"] = relationship()
