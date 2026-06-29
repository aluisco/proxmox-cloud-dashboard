"""Importa todos los modelos para que Alembic los detecte vía Base.metadata."""
from app.models.base import Base
from app.models.ipam import IpAllocation
from app.models.provider import Provider
from app.models.rbac import Role, RoleAssignment
from app.models.sdn import Network, SdnZone
from app.models.sshkey import SshKey
from app.models.tenant import Organization, Project
from app.models.user import User
from app.models.vm import VirtualMachine

__all__ = [
    "Base",
    "IpAllocation",
    "Network",
    "Organization",
    "Project",
    "Provider",
    "Role",
    "RoleAssignment",
    "SdnZone",
    "SshKey",
    "User",
    "VirtualMachine",
]
