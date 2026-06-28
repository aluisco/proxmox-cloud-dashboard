"""Modelo de usuario.

Un usuario es una identidad global. Puede pertenecer a una organización
(usuario de tenant) o a ninguna (operador de la plataforma / provider).
Sus capacidades reales vienen de las RoleAssignment, no de banderas.
"""
import uuid
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from app.models.rbac import RoleAssignment
    from app.models.tenant import Organization


class User(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(320), unique=True, nullable=False, index=True)
    full_name: Mapped[str | None] = mapped_column(String(255))
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)

    # Atajo: marca a los operadores de la plataforma. La autorización real sigue
    # pasando por permisos, pero esto simplifica el bootstrap y algunas guardas.
    is_superuser: Mapped[bool] = mapped_column(default=False, nullable=False)

    # Org "de pertenencia" del usuario. NULL para providers/superusers.
    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )

    organization: Mapped["Organization | None"] = relationship()
    role_assignments: Mapped[list["RoleAssignment"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
        foreign_keys="RoleAssignment.user_id",
    )
