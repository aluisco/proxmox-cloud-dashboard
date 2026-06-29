"""Catálogo de permisos y roles del sistema.

El RBAC es propio (NO usa las ACLs de Proxmox). Un permiso es una cadena
`recurso.acción`. Los roles agrupan permisos. Las asignaciones (RoleAssignment)
conceden un rol a un usuario en un *scope* concreto (sistema, organización o
proyecto). La autorización resuelve de abajo hacia arriba: proyecto -> org ->
sistema, de modo que un permiso concedido en un scope superior aplica también a
los inferiores.
"""
from enum import StrEnum


class Scope(StrEnum):
    """Niveles donde puede concederse un rol."""

    SYSTEM = "system"          # provider / operador de la plataforma
    ORGANIZATION = "org"       # tenant
    PROJECT = "project"        # unidad dentro del tenant (tipo vDC)


class Permission(StrEnum):
    """Catálogo central de permisos. Una sola fuente de verdad."""

    # --- Plataforma (solo scope SYSTEM) ---
    SYSTEM_MANAGE = "system.manage"                 # config global
    PROVIDER_MANAGE = "provider.manage"             # conexiones a los Proxmox
    ORG_CREATE = "org.create"                       # alta de tenants
    ORG_DELETE = "org.delete"

    # --- Organización (tenant) ---
    ORG_READ = "org.read"
    ORG_UPDATE = "org.update"
    ORG_MANAGE_MEMBERS = "org.manage_members"
    ORG_MANAGE_ROLES = "org.manage_roles"
    ORG_MANAGE_QUOTA = "org.manage_quota"

    # --- Proyectos ---
    PROJECT_CREATE = "project.create"
    PROJECT_READ = "project.read"
    PROJECT_UPDATE = "project.update"
    PROJECT_DELETE = "project.delete"

    # --- Máquinas virtuales ---
    VM_CREATE = "vm.create"
    VM_READ = "vm.read"
    VM_UPDATE = "vm.update"
    VM_DELETE = "vm.delete"
    VM_POWER = "vm.power"           # start/stop/reset
    VM_CONSOLE = "vm.console"       # noVNC / spice
    VM_CLONE = "vm.clone"
    VM_SNAPSHOT = "vm.snapshot"

    # --- Redes (SDN) ---
    NETWORK_READ = "network.read"
    NETWORK_CREATE = "network.create"
    NETWORK_UPDATE = "network.update"
    NETWORK_DELETE = "network.delete"

    # --- Almacenamiento / discos ---
    DISK_MANAGE = "disk.manage"

    # --- Catálogo / plantillas ---
    TEMPLATE_READ = "template.read"
    TEMPLATE_MANAGE = "template.manage"

    # --- Llaves SSH (por proyecto) ---
    SSHKEY_READ = "sshkey.read"
    SSHKEY_MANAGE = "sshkey.manage"

    # --- Auditoría ---
    AUDIT_READ = "audit.read"


# Roles del sistema (sembrados al inicializar). Cada rol -> set de permisos.
# Los roles SYSTEM solo se asignan en scope SYSTEM; los demás en org/proyecto.
SYSTEM_ROLE_DEFINITIONS: dict[str, dict] = {
    "provider_admin": {
        "description": "Administrador de la plataforma. Acceso total.",
        "scope": Scope.SYSTEM,
        "permissions": [p.value for p in Permission],  # todos
    },
    "org_admin": {
        "description": "Administra un tenant completo: miembros, proyectos, recursos.",
        "scope": Scope.ORGANIZATION,
        "permissions": [
            Permission.ORG_READ, Permission.ORG_UPDATE,
            Permission.ORG_MANAGE_MEMBERS, Permission.ORG_MANAGE_ROLES,
            Permission.PROJECT_CREATE, Permission.PROJECT_READ,
            Permission.PROJECT_UPDATE, Permission.PROJECT_DELETE,
            Permission.VM_CREATE, Permission.VM_READ, Permission.VM_UPDATE,
            Permission.VM_DELETE, Permission.VM_POWER, Permission.VM_CONSOLE,
            Permission.VM_CLONE, Permission.VM_SNAPSHOT,
            Permission.NETWORK_READ, Permission.NETWORK_CREATE,
            Permission.NETWORK_UPDATE, Permission.NETWORK_DELETE,
            Permission.DISK_MANAGE,
            Permission.TEMPLATE_READ,
            Permission.SSHKEY_READ, Permission.SSHKEY_MANAGE,
            Permission.AUDIT_READ,
        ],
    },
    "project_admin": {
        "description": "Administra un proyecto: recursos y red dentro del mismo.",
        "scope": Scope.PROJECT,
        "permissions": [
            Permission.PROJECT_READ, Permission.PROJECT_UPDATE,
            Permission.VM_CREATE, Permission.VM_READ, Permission.VM_UPDATE,
            Permission.VM_DELETE, Permission.VM_POWER, Permission.VM_CONSOLE,
            Permission.VM_CLONE, Permission.VM_SNAPSHOT,
            Permission.NETWORK_READ, Permission.NETWORK_CREATE,
            Permission.NETWORK_UPDATE, Permission.NETWORK_DELETE,
            Permission.DISK_MANAGE, Permission.TEMPLATE_READ,
            Permission.SSHKEY_READ, Permission.SSHKEY_MANAGE,
        ],
    },
    "project_member": {
        "description": "Opera recursos del proyecto sin gestionar la red.",
        "scope": Scope.PROJECT,
        "permissions": [
            Permission.PROJECT_READ,
            Permission.VM_CREATE, Permission.VM_READ, Permission.VM_UPDATE,
            Permission.VM_POWER, Permission.VM_CONSOLE, Permission.VM_SNAPSHOT,
            Permission.NETWORK_READ, Permission.TEMPLATE_READ,
            Permission.SSHKEY_READ, Permission.SSHKEY_MANAGE,
        ],
    },
    "project_viewer": {
        "description": "Solo lectura sobre los recursos del proyecto.",
        "scope": Scope.PROJECT,
        "permissions": [
            Permission.PROJECT_READ, Permission.VM_READ,
            Permission.NETWORK_READ, Permission.TEMPLATE_READ,
            Permission.SSHKEY_READ,
        ],
    },
}
