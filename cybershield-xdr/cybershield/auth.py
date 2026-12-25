"""Per-install HMAC token and one-time login-link helpers.

The token is stored in a file under %PROGRAMDATA%\\CyberShield\\.token
(Windows) or /Library/Application Support/CyberShield/.token (macOS).
Permissions are set by the installer; this module only reads and writes
the file content.

The master token is NEVER logged or included in any config file committed
to version control.
"""
from __future__ import annotations
import hmac as _hmac
import secrets
import time
from pathlib import Path


class AuthManager:

    @staticmethod
    def generate_and_save(token_path: Path) -> str:
        """Generate a 32-byte random token and write it to *token_path*.
        Called once at install time.  The installer sets OS permissions."""
        tok = secrets.token_hex(32)
        token_path.parent.mkdir(parents=True, exist_ok=True)
        token_path.write_text(tok, encoding="ascii")
        return tok

    @staticmethod
    def load(token_path: Path) -> str:
        """Read and return the master token (strips whitespace)."""
        return token_path.read_text(encoding="ascii").strip()

    @staticmethod
    def sign(payload: str, token: str) -> str:
        """Return the HMAC-SHA256 hex digest of *payload* under *token*."""
        return _hmac.new(
            token.encode("ascii"),
            payload.encode("utf-8"),
            "sha256",
        ).hexdigest()

    @staticmethod
    def verify(payload: str, sig: str, token: str) -> bool:
        """Constant-time comparison to prevent timing attacks."""
        expected = AuthManager.sign(payload, token)
        return _hmac.compare_digest(expected, sig)

    @staticmethod
    def make_one_time_link(base_url: str, token: str) -> tuple[str, str]:
        """Return *(url, nonce)*.

        The URL encodes a short-lived signed nonce.  The dashboard validates
        the nonce + timestamp + HMAC and marks the nonce used so each link
        works exactly once.

        The caller is responsible for keeping *nonce* and ensuring it is
        passed to the dashboard's used-nonce registry.
        """
        nonce = secrets.token_hex(16)
        ts = str(int(time.time()))
        sig = AuthManager.sign(f"{nonce}:{ts}", token)
        url = f"{base_url}/auth/login?nonce={nonce}&ts={ts}&sig={sig}"
        return url, nonce
