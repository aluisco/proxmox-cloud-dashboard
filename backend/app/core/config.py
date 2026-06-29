"""Configuración central de la aplicación, cargada desde variables de entorno."""
from functools import lru_cache

from pydantic import PostgresDsn, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    # Aplicación
    APP_NAME: str = "Proxmox Cloud Dashboard"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"

    # Base de datos
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    POSTGRES_USER: str = "pcd"
    POSTGRES_PASSWORD: str = "changeme"
    POSTGRES_DB: str = "proxmox_dashboard"

    # Redis (caché de inventario)
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    INVENTORY_POLL_SECONDS: int = 5

    # Seguridad
    SECRET_KEY: str = "CHANGE_ME"
    FERNET_KEY: str = "CHANGE_ME"  # clave maestra para cifrar secretos en DB
    # Sesión por inactividad: el frontend renueva mientras hay actividad y hace
    # logout tras INACTIVITY. El refresh token dura un poco más que el ciclo de
    # renovado para no morir en uso activo; si no se usa, caduca solo.
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_MINUTES: int = 35
    JWT_ALGORITHM: str = "HS256"

    # Bootstrap del provider admin
    BOOTSTRAP_ADMIN_EMAIL: str = "admin@example.com"
    BOOTSTRAP_ADMIN_PASSWORD: str = "ChangeMe123!"

    # Bootstrap del clúster Proxmox (sembrado como Provider en la DB)
    PROXMOX_SEED: bool = False
    PROXMOX_PROVIDER_NAME: str = "default"
    PROXMOX_HOSTS: str = ""          # CSV: "10.0.0.1,10.0.0.2"
    PROXMOX_PORT: int = 8006
    PROXMOX_USERNAME: str = "root@pam"
    PROXMOX_AUTH_METHOD: str = "password"   # password | token
    PROXMOX_PASSWORD: str = ""
    PROXMOX_TOKEN_NAME: str = ""
    PROXMOX_TOKEN_VALUE: str = ""
    PROXMOX_VERIFY_SSL: bool = False

    # SDN / EVPN (este-oeste; el borde Forti se trata aparte y más adelante)
    SDN_EVPN_CONTROLLER: str = "evpn1"   # controller EVPN global reutilizable
    SDN_EVPN_ASN: int = 65000
    # Rangos de VNI disjuntos -> unicidad global y handles <=8 chars.
    SDN_VRF_VNI_START: int = 10000       # zona/VRF: handle "z"+vni  (z10000..z99999)
    SDN_VRF_VNI_END: int = 99999
    SDN_L2_VNI_START: int = 100000       # vnet:     handle "v"+vni  (v100000..v9999999)
    SDN_L2_VNI_END: int = 9999999

    # VMs / cloud-init
    VM_DEFAULT_CIUSER: str = "tenant"
    VM_DEFAULT_CIPASSWORD: str = "ChangeMe123!"   # lab; en prod usar sshkeys

    # CORS
    CORS_ORIGINS: list[str] = ["http://localhost:5173", "http://localhost:3000"]

    @computed_field  # type: ignore[prop-decorator]
    @property
    def redis_url(self) -> str:
        return f"redis://{self.REDIS_HOST}:{self.REDIS_PORT}/0"

    @computed_field  # type: ignore[prop-decorator]
    @property
    def async_database_url(self) -> str:
        """URL para SQLAlchemy async (asyncpg)."""
        return (
            f"postgresql+asyncpg://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    @computed_field  # type: ignore[prop-decorator]
    @property
    def sync_database_url(self) -> str:
        """URL síncrona (psycopg) para Alembic."""
        return (
            f"postgresql+psycopg2://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
