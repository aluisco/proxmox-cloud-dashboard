"""Cifrado simétrico de secretos en reposo (credenciales de Proxmox en la DB).

Usa Fernet (AES-128-CBC + HMAC). La clave maestra vive en .env (FERNET_KEY),
nunca en la base de datos. Así, un volcado de la DB no expone credenciales.
"""
from cryptography.fernet import Fernet

from app.core.config import settings

_fernet = Fernet(settings.FERNET_KEY.encode())


def encrypt(plaintext: str) -> str:
    return _fernet.encrypt(plaintext.encode()).decode()


def decrypt(token: str) -> str:
    return _fernet.decrypt(token.encode()).decode()
