"""Authentication for the BRAIN API.

Credentials never live in code or in a plaintext dotfile. They are read from the
macOS Keychain (``security find-generic-password``). The login is HTTP Basic auth
to ``POST /authentication`` which returns ``201`` and sets a session JWT cookie
that authorises every subsequent request. The token lasts ~4h, so we transparently
re-authenticate when it ages out.

Verified live 2026-06-17: AUTH returns 201 with ``{"user":{"id":...},"token":{"expiry":14400.0}}``.
"""
from __future__ import annotations

import subprocess
import time

import requests

from . import config


class BrainAuthError(RuntimeError):
    pass


def _credentials() -> tuple[str, str]:
    """Resolve (email, password), cloud-portable.

    Order: environment variables (BRAIN_EMAIL / BRAIN_PASSWORD) first — this is how the
    cloud/VPS deployment supplies creds via a secret — then the macOS Keychain for local dev.
    Never hard-coded.
    """
    import os
    email = os.environ.get("BRAIN_EMAIL", config.KEYCHAIN_ACCOUNT)
    pwd = os.environ.get("BRAIN_PASSWORD")
    if pwd:
        return email, pwd
    # local fallback: macOS Keychain
    try:
        out = subprocess.run(
            ["security", "find-generic-password",
             "-a", config.KEYCHAIN_ACCOUNT, "-s", config.KEYCHAIN_SERVICE, "-w"],
            capture_output=True, text=True, check=True,
        )
        return email, out.stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError) as e:  # pragma: no cover
        raise BrainAuthError(
            "BRAIN credentials not found. Set env vars BRAIN_EMAIL / BRAIN_PASSWORD "
            "(cloud), or store in Keychain (local):\n"
            f'  security add-generic-password -a "{config.KEYCHAIN_ACCOUNT}" '
            f'-s "{config.KEYCHAIN_SERVICE}" -w "<password>" -U'
        ) from e


class BrainSession:
    """A ``requests.Session`` that keeps itself authenticated.

    Use it like a normal session — ``sess.get(...)`` / ``sess.post(...)`` — and it
    will re-login automatically when the token is near expiry. All callers should go
    through :class:`brain.client.BrainClient`, which wraps this.
    """

    def __init__(self, email: str | None = None):
        self.email = email or config.KEYCHAIN_ACCOUNT
        self._session = requests.Session()
        self._authed_at = 0.0

    # -- internals -----------------------------------------------------------
    def _login(self) -> None:
        email, pwd = _credentials()
        self.email = email
        self._session.auth = (email, pwd)
        r = self._session.post(f"{config.API_BASE}/authentication")
        # Some accounts return 201 directly; others issue a biometric/persona ("inquiry")
        # challenge that must be completed once in a browser.
        if r.status_code == 201:
            self._authed_at = time.time()
            self._session.auth = None  # rely on the session cookie now
            return
        # Persona/biometric flow (Brainiac / WQ-Brain): the body carries an 'inquiry' id.
        inquiry = None
        try:
            inquiry = r.json().get("inquiry")
        except Exception:
            pass
        if inquiry or (r.status_code == 401 and "persona" in r.headers.get("WWW-Authenticate", "").lower()):
            url = f"{config.API_BASE}/authentication"
            persona = f"{url}/persona?inquiry={inquiry}" if inquiry else f"{url}/persona"
            raise BrainAuthError(
                "BRAIN requires biometric/persona verification. Open this URL in a browser, "
                f"complete the check, then retry:\n  {persona}"
            )
        raise BrainAuthError(f"Authentication failed: HTTP {r.status_code} {r.text[:200]}")

    def _fresh(self) -> bool:
        return (time.time() - self._authed_at) < (config.TOKEN_TTL_SECONDS - config.TOKEN_REFRESH_MARGIN)

    def ensure(self) -> requests.Session:
        """Return a live, authenticated session, logging in if needed."""
        if not self._fresh():
            self._login()
        return self._session

    # -- thin verb helpers ---------------------------------------------------
    def get(self, path: str, **kw):
        return self.ensure().get(_url(path), **kw)

    def post(self, path: str, **kw):
        return self.ensure().post(_url(path), **kw)


def _url(path: str) -> str:
    if path.startswith("http"):
        return path
    return f"{config.API_BASE}{path}"
