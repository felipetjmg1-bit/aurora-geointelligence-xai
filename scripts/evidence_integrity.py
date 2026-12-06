"""Create and verify SHA-256 integrity manifests for Aurora evidence packages.

The manifest detects changes to listed files. It is not a digital signature and
must be authenticated separately when origin verification is required.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
import sys

SCHEMA_VERSION = "aurora-evidence-integrity/v1"
CHUNK_SIZE = 1024 * 1024


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(CHUNK_SIZE), b""):
            digest.update(chunk)
    return digest.hexdigest()


def collect_files(root: Path) -> list[Path]:
    if not root.is_dir():
        raise ValueError(f"Diretório de evidências não encontrado: {root}")
    files = []
    for path in root.rglob("*"):
        if path.is_symlink():
            raise ValueError(f"Links simbólicos não são aceitos: {path}")
        if path.is_file():
            files.append(path)
    return sorted(files, key=lambda item: item.relative_to(root).as_posix())


def create_manifest(root: Path, output: Path) -> dict:
    root = root.resolve()
    output = output.resolve()
    try:
        output.relative_to(root)
    except ValueError:
        pass
    else:
        raise ValueError("O manifesto deve ficar fora do diretório de evidências.")

    entries = []
    for path in collect_files(root):
        entries.append({
            "path": path.relative_to(root).as_posix(),
            "size_bytes": path.stat().st_size,
            "sha256": sha256_file(path),
        })
    if not entries:
        raise ValueError("Nenhum arquivo foi encontrado no diretório de evidências.")

    manifest = {
        "schema": SCHEMA_VERSION,
        "algorithm": "SHA-256",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "root_label": root.name,
        "files": entries,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\\n",
        encoding="utf-8",
    )
    return manifest


def verify_manifest(root: Path, manifest_path: Path) -> list[str]:
    root = root.resolve()
    payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    if payload.get("schema") != SCHEMA_VERSION or payload.get("algorithm") != "SHA-256":
        raise ValueError("Schema ou algoritmo do manifesto não suportado.")

    errors = []
    entries = payload.get("files")
    if not isinstance(entries, list) or not entries:
        raise ValueError("O manifesto não contém uma lista de arquivos válida.")

    seen = set()
    for entry in entries:
        relative = Path(entry.get("path", ""))
        if relative.is_absolute() or ".." in relative.parts or not entry.get("path"):
            errors.append(f"Caminho inválido no manifesto: {entry.get('path')!r}")
            continue
        normalized = relative.as_posix()
        if normalized in seen:
            errors.append(f"Entrada duplicada: {normalized}")
            continue
        seen.add(normalized)
        target = (root / relative).resolve()
        try:
            target.relative_to(root)
        except ValueError:
            errors.append(f"Caminho fora da raiz: {normalized}")
            continue
        if target.is_symlink() or not target.is_file():
            errors.append(f"Arquivo ausente ou inválido: {normalized}")
            continue
        actual_size = target.stat().st_size
        actual_hash = sha256_file(target)
        if actual_size != entry.get("size_bytes"):
            errors.append(f"Tamanho divergente: {normalized}")
        if actual_hash != entry.get("sha256"):
            errors.append(f"SHA-256 divergente: {normalized}")
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    create = subparsers.add_parser("create", help="Criar manifesto SHA-256")
    create.add_argument("--root", type=Path, required=True)
    create.add_argument("--output", type=Path, required=True)

    verify = subparsers.add_parser("verify", help="Verificar manifesto SHA-256")
    verify.add_argument("--root", type=Path, required=True)
    verify.add_argument("--manifest", type=Path, required=True)

    args = parser.parse_args(argv)
    try:
        if args.command == "create":
            manifest = create_manifest(args.root, args.output)
            print(f"Manifesto criado: {args.output} ({len(manifest['files'])} arquivos)")
            return 0
        errors = verify_manifest(args.root, args.manifest)
        if errors:
            for error in errors:
                print(f"ERRO: {error}", file=sys.stderr)
            return 1
        print(f"Integridade confirmada: {args.manifest}")
        return 0
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"ERRO: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
