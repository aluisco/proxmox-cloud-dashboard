"""Modelos SDN (este-oeste): mapeo tenant→zona EVPN y red→VNet en Proxmox.

Guardamos solo lo que Proxmox NO sabe: a qué tenant pertenece cada zona/VNet y
los handles cortos asignados. La config de red real vive en el SDN de Proxmox.
NO hay aquí ningún campo del FortiGate: el borde norte-sur se trata por separado.
"""
import uuid
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from app.models.tenant import Organization, Project


class SdnZone(Base, UUIDMixin, TimestampMixin):
    """Zona EVPN (= VRF) de un tenant. 1:1 con la organización.

    Aislamiento L3: dos tenants pueden usar las mismas IPs sin colisión porque
    cada zona es una VRF distinta.
    """

    __tablename__ = "sdn_zones"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    # Handle en Proxmox (<=8 chars), p.ej. "z10000".
    proxmox_zone: Mapped[str] = mapped_column(String(8), unique=True, nullable=False)
    # VNI de la VRF (L3). Único globalmente (rango VRF disjunto del de las VNets).
    vrf_vni: Mapped[int] = mapped_column(unique=True, nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="pending", nullable=False)

    organization: Mapped["Organization"] = relationship()
    networks: Mapped[list["Network"]] = relationship(
        back_populates="zone", cascade="all, delete-orphan"
    )


class Network(Base, UUIDMixin, TimestampMixin):
    """Una red del tenant = una VNet (segmento L2/VXLAN) dentro de su zona EVPN."""

    __tablename__ = "networks"
    __table_args__ = (
        UniqueConstraint("project_id", "name", name="uq_network_project_name"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    zone_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sdn_zones.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    # Handle de la VNet en Proxmox (<=8 chars), p.ej. "v100000".
    proxmox_vnet: Mapped[str] = mapped_column(String(8), unique=True, nullable=False)
    # VNI L2 (VXLAN tag). Único globalmente.
    vni: Mapped[int] = mapped_column(unique=True, nullable=False)
    cidr: Mapped[str] = mapped_column(String(43), nullable=False)      # p.ej. 10.20.0.0/24
    gateway: Mapped[str] = mapped_column(String(39), nullable=False)   # gateway anycast
    status: Mapped[str] = mapped_column(String(16), default="pending", nullable=False)

    project: Mapped["Project"] = relationship()
    zone: Mapped["SdnZone"] = relationship(back_populates="networks")
