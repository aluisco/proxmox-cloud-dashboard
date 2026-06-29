"""Llaves SSH públicas del tenant para inyectar en VMs vía cloud-init.

Guardamos solo la clave PÚBLICA. Si se genera un par, la privada se devuelve
una única vez al usuario y nunca se almacena.
"""
import uuid
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from app.models.tenant import Project


class SshKey(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "ssh_keys"
    __table_args__ = (
        UniqueConstraint("project_id", "name", name="uq_sshkey_project_name"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    public_key: Mapped[str] = mapped_column(Text, nullable=False)
    fingerprint: Mapped[str | None] = mapped_column(String(128))

    project: Mapped["Project"] = relationship()
