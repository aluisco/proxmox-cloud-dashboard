"""Utilidades de llaves SSH: generar par y calcular fingerprint."""
import base64
import hashlib

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519, rsa

KEY_TYPES = ("ed25519", "rsa")


def generate_keypair(comment: str, key_type: str = "ed25519") -> tuple[str, str]:
    """Genera un par de llaves. Devuelve (public_openssh, private_openssh).

    - ed25519 (default): moderna, 256 bits (~128 bits de seguridad, ≈ RSA-3072).
    - rsa: 4096 bits, para máxima compatibilidad.
    La privada (formato OpenSSH) se entrega una sola vez; no se almacena.
    """
    if key_type == "rsa":
        priv = rsa.generate_private_key(public_exponent=65537, key_size=4096)
    else:
        priv = ed25519.Ed25519PrivateKey.generate()

    public = priv.public_key().public_bytes(
        serialization.Encoding.OpenSSH, serialization.PublicFormat.OpenSSH
    ).decode()
    if comment:
        public = f"{public} {comment}"
    private = priv.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.OpenSSH,
        serialization.NoEncryption(),
    ).decode()
    return public, private


def fingerprint(public_openssh: str) -> str | None:
    """Fingerprint SHA256 estilo ssh-keygen, o None si la clave no es válida."""
    parts = public_openssh.strip().split()
    if len(parts) < 2:
        return None
    try:
        raw = base64.b64decode(parts[1])
    except Exception:  # noqa: BLE001
        return None
    digest = hashlib.sha256(raw).digest()
    return "SHA256:" + base64.b64encode(digest).decode().rstrip("=")
