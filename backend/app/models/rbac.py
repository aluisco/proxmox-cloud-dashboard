"""Modelos del RBAC: Role y RoleAssignment.

- Role: un conjunto nombrado de permisos, válido en cierto scope. Los roles del
  sistema (is_system=True) se siembran al inicializar; una org puede definir
  roles propios (organization_id != NULL).
- RoleAssignment: concede un Role a un User en un scope concreto. Para scope
  ORGANIZATION se rellena organization_id; para PROJECT, project_id (y la org se
  deriva del proyecto); para SYSTEM ambos quedan NULL.
"""
import uuid
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import ARRAY, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.permissions import Scope
from app.models.base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from app.models.tenant import Organization, Project
    from app.models.user import User


class Role(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "roles"
    __table_args__ = (
        UniqueConstraint("organization_id", "name", name="uq_role_org_name"),
    )

    name: Mapped[str] = mapped_column(String(63), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(String(512))
    scope: Mapped[Scope] = mapped_column(String(16), nullable=False)
    is_system: Mapped[bool] = mapped_column(default=False, nullable=False)

    # Lista de permisos (valores del enum Permission).
    permissions: Mapped[list[str]] = mapped_column(
        ARRAY(String), nullable=False, default=list
    )

    # NULL = rol global del sistema; si está, es un rol propio de la org.
    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )

    assignments: Mapped[list["RoleAssignment"]] = relationship(
        back_populates="role",
        cascade="all, delete-orphan",
    )


class RoleAssignment(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "role_assignments"
    __table_args__ = (
        UniqueConstraint(
            "user_id", "role_id", "organization_id", "project_id",
            name="uq_assignment_unique",
        ),
    )

    scope: Mapped[Scope] = mapped_column(String(16), nullable=False)

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    role_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("roles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )

    user: Mapped["User"] = relationship(
        back_populates="role_assignments", foreign_keys=[user_id]
    )
    role: Mapped["Role"] = relationship(back_populates="assignments")
    organization: Mapped["Organization | None"] = relationship(
        back_populates="role_assignments"
    )
    project: Mapped["Project | None"] = relationship(
        back_populates="role_assignments"
    )
