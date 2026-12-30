"""Fail-closed bind/authentication policy for the Gradio application."""
from __future__ import annotations

import ipaddress
from collections.abc import Mapping


def _is_loopback_address(server_name: str) -> bool:
    if server_name.casefold() == "localhost":
        return True
    candidate = server_name[1:-1] if server_name.startswith("[") and server_name.endswith("]") else server_name
    try:
        return ipaddress.ip_address(candidate).is_loopback
    except ValueError:
        # Hostnames other than localhost are treated as network-exposed.
        return False


def resolve_deployment_auth(
    env: Mapping[str, str],
) -> tuple[str, tuple[str, str] | None]:
    """Return server bind and optional Gradio basic-auth credentials.

    Localhost/loopback is the safe default. Any other bind address, including
    wildcard, LAN, public IPs and hostnames, requires injected credentials.
    """
    share_enabled = (env.get("GRADIO_SHARE") or "").strip().casefold() in {"1", "true", "yes", "on"}
    if share_enabled:
        raise ValueError("Links públicos do Gradio estão desabilitados por política de segurança.")

    server_name = (env.get("AURORA_SERVER_NAME") or "127.0.0.1").strip()
    if not server_name:
        raise ValueError("AURORA_SERVER_NAME não pode ficar vazio.")

    username = (env.get("AURORA_AUTH_USERNAME") or "").strip()
    password = env.get("AURORA_AUTH_PASSWORD") or ""
    if bool(username) != bool(password):
        raise ValueError(
            "Configure AURORA_AUTH_USERNAME e AURORA_AUTH_PASSWORD em conjunto."
        )
    if username and (not password.strip()):
        raise ValueError("AURORA_AUTH_PASSWORD não pode ficar vazia.")

    auth = (username, password) if username else None
    if not _is_loopback_address(server_name) and auth is None:
        raise ValueError(
            "Bind fora de localhost exige autenticação: configure "
            "AURORA_AUTH_USERNAME e AURORA_AUTH_PASSWORD usando o gerenciador "
            "de segredos do ambiente."
        )
    return server_name, auth
