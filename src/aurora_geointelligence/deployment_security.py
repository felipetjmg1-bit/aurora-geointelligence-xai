"""Fail-closed bind/authentication policy for the Gradio application."""
from __future__ import annotations

from collections.abc import Mapping


PUBLIC_BIND_ADDRESSES = {"0.0.0.0", "::", "[::]", "*"}


def resolve_deployment_auth(
    env: Mapping[str, str],
) -> tuple[str, tuple[str, str] | None]:
    """Return server bind and optional Gradio basic-auth credentials.

    Localhost is the safe default. Any wildcard/public bind requires both
    username and password to be injected through the deployment secret store.
    """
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
    if server_name.casefold() in PUBLIC_BIND_ADDRESSES and auth is None:
        raise ValueError(
            "Bind público exige autenticação: configure AURORA_AUTH_USERNAME "
            "e AURORA_AUTH_PASSWORD usando o gerenciador de segredos do ambiente."
        )
    return server_name, auth
