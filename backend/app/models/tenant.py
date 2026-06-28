"""Modelos del núcleo multitenant: Organización (tenant) y Proyecto."""
import uuid
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from app.models.rbac import RoleAssignment


class Organization(Base, UUIDMixin, TimestampMixin):
    """Un tenant aislado. Es la frontera principal de la multitenencia.

    Todo recurso (proyectos, VMs, redes) cuelga de una organización, y la
    autorización garantiza que un usuario nunca vea datos de otra org.
    """

    __tablename__ = "organizations"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(63), unique=True, nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(String(1024))
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)

    # Cuotas agregadas del tenant (límites duros). Las VMs reales se contabilizan
    # contra estos valores. NULL = sin límite.
    quota_vcpus: Mapped[int | None] = mapped_column(nullable=True)
    quota_memory_mb: Mapped[int | None] = mapped_column(nullable=True)
    quota_disk_gb: Mapped[int | None] = mapped_column(nullable=True)

    projects: Mapped[list["Project"]] = relationship(
        back_populates="organization",
        cascade="all, delete-orphan",
    )
    role_assignments: Mapped[list["RoleAssignment"]] = relationship(
        back_populates="organization",
        cascade="all, delete-orphan",
    )


class Project(Base, UUIDMixin, TimestampMixin):
    """Unidad dentro de un tenant (equivalente a un vDC / proyecto).

    Permite a una org segmentar sus recursos (p. ej. prod / staging) y delegar
    administración por proyecto.
    """

    __tablename__ = "projects"
    __table_args__ = (
        UniqueConstraint("organization_id", "slug", name="uq_project_org_slug"),
    )

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(63), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(String(1024))
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    organization: Mapped["Organization"] = relationship(back_populates="projects")
    role_assignments: Mapped[list["RoleAssignment"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
    )
