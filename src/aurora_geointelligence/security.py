"""Input, URL and report privacy controls for Aurora's local/Gradio workflows."""
from __future__ import annotations
import ipaddress
import os
import socket
import tempfile
import time
from pathlib import Path
from urllib.parse import urlsplit

SUPPORTED_RASTER_EXTENSIONS = {".tif", ".tiff"}
SUPPORTED_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".tif", ".tiff"}
SENSITIVE_METADATA_KEYS = {
    "email", "e-mail", "phone", "telefone", "cpf", "cnpj", "name", "nome",
    "address", "endereco", "user", "username", "author", "owner", "contact",
    "contact_person", "personal_id", "serial_number", "device_id", "gps",
    "latitude", "longitude", "filepath", "file_path", "path", "home", "file_name", "filename", "href", "url", "uri", "asset_hrefs",
}

def max_upload_bytes() -> int:
    raw = os.getenv("AURORA_MAX_UPLOAD_MB", "100")
    try:
        mb = int(raw)
    except (TypeError, ValueError) as exc:
        raise ValueError("AURORA_MAX_UPLOAD_MB deve ser um inteiro positivo.") from exc
    if mb < 1 or mb > 4096:
        raise ValueError("AURORA_MAX_UPLOAD_MB deve estar entre 1 e 4096.")
    return mb * 1024 * 1024

def validate_upload(path: str | os.PathLike, *, raster_only: bool = False) -> Path:
    candidate = Path(path)
    if not candidate.is_file() or candidate.is_symlink():
        raise ValueError("Arquivo de entrada inexistente ou inválido.")
    allowed = SUPPORTED_RASTER_EXTENSIONS if raster_only else SUPPORTED_IMAGE_EXTENSIONS
    if candidate.suffix.lower() not in allowed:
        raise ValueError("Extensão não permitida para esta operação.")
    size = candidate.stat().st_size
    if size <= 0:
        raise ValueError("O arquivo enviado está vazio.")
    if size > max_upload_bytes():
        raise ValueError("O arquivo excede AURORA_MAX_UPLOAD_MB.")
    return candidate.resolve()

def _allowed_hosts() -> tuple[str, ...]:
    raw = os.getenv("AURORA_STAC_ALLOWED_HOSTS",
        "earth-search.aws.element84.com,.s3.amazonaws.com,.amazonaws.com")
    return tuple(item.strip().lower() for item in raw.split(",") if item.strip())

def _host_allowed(host: str, allowed: tuple[str, ...]) -> bool:
    host = host.rstrip(".").lower()
    for entry in allowed:
        entry = entry.rstrip(".")
        if entry.startswith("."):
            if host.endswith(entry) and host != entry[1:]:
                return True
        elif host == entry:
            return True
    return False

def validate_public_https_url(url: str, *, allowed_hosts: tuple[str, ...] | None = None) -> str:
    """Validate HTTPS host allowlist and reject DNS answers that are not globally routable."""
    try:
        parsed = urlsplit(str(url).strip())
        host, port = parsed.hostname, parsed.port
    except ValueError as exc:
        raise ValueError("URL inválida.") from exc
    if parsed.scheme.lower() != "https" or not host:
        raise ValueError("Somente URLs HTTPS públicas são aceitas.")
    if parsed.username or parsed.password or parsed.fragment:
        raise ValueError("URL com credenciais ou fragmento não é permitida.")
    if port not in (None, 443):
        raise ValueError("Somente HTTPS na porta padrão 443 é permitido.")
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        raise ValueError("Endereços IP literais não são permitidos.")
    allowed = allowed_hosts if allowed_hosts is not None else _allowed_hosts()
    if not _host_allowed(host, allowed):
        raise ValueError("Host fora da lista permitida para fontes STAC/assets.")
    try:
        addresses = {item[4][0] for item in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)}
    except OSError as exc:
        raise ValueError("Não foi possível resolver o host da URL.") from exc
    if not addresses:
        raise ValueError("Host sem endereço DNS válido.")
    for address in addresses:
        if not ipaddress.ip_address(address).is_global:
            raise ValueError("URL resolve para endereço de rede não pública.")
    return parsed.geturl()

def sanitize_report_metadata(value, *, enabled: bool = False):
    """Recursively redact likely personal or local-identifying metadata when requested."""
    if not enabled:
        return value
    if isinstance(value, dict):
        result = {}
        for key, item in value.items():
            normalized = str(key).strip().lower().replace("-", "_").replace(" ", "_")
            sensitive = normalized in SENSITIVE_METADATA_KEYS or any(
                token in normalized for token in ("email", "telefone", "phone", "cpf", "cnpj", "address", "filepath")
            )
            result[str(key)] = "[REDACTED]" if sensitive else sanitize_report_metadata(item, enabled=True)
        return result
    if isinstance(value, (list, tuple)):
        return [sanitize_report_metadata(item, enabled=True) for item in value]
    return value

def cleanup_expired_temp_files(*, directory=None,
    prefixes=("aurora_", "aurora-analysis-"), max_age_seconds=86400, now=None) -> int:
    """Remove stale Aurora-owned temporary files without recursion or symlink traversal."""
    root = Path(directory or tempfile.gettempdir()).resolve()
    current = time.time() if now is None else float(now)
    removed = 0
    if not root.is_dir() or max_age_seconds < 0:
        return removed
    for candidate in root.iterdir():
        if candidate.is_symlink() or not candidate.is_file() or not candidate.name.startswith(prefixes):
            continue
        try:
            if current - candidate.stat().st_mtime >= max_age_seconds:
                candidate.unlink()
                removed += 1
        except OSError:
            continue
    return removed

def governance_notice() -> str:
    return ("Governança/LGPD: use dados com autorização e finalidade definida; minimize dados pessoais, "
        "controle acesso e retenção e documente a base legal. Execução local/Gradio não constitui, "
        "por si só, conformidade LGPD.")
