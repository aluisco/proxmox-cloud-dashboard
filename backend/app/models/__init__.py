"""Importa todos los modelos para que Alembic los detecte vía Base.metadata."""
from app.models.base import Base
from app.models.provider import Provider
from app.models.rbac import Role, RoleAssignment
from app.models.tenant import Organization, Project
from app.models.user import User

__all__ = [
    "Base",
    "Organization",
    "Project",
    "Provider",
    "Role",
    "RoleAssignment",
    "User",
]
