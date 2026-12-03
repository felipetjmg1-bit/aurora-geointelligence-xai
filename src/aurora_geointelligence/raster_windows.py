"""Leitura geoespacial em janelas para rasters maiores que a memória disponível.

Este módulo fornece primitives CPU-first. Ele não substitui ainda o fluxo de
preview legado em core.py; a integração ponta a ponta será feita após medir
memória, tempo e equivalência dos resultados em fixtures representativas.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
from pathlib import Path
from typing import Iterator

import numpy as np
import rasterio
from rasterio.windows import Window


@dataclass(frozen=True)
class RasterWindow:
    """Bloco lido do raster, com shape H x W x bandas e NoData convertido em NaN."""

    window: Window
    data: np.ndarray
    transform: object


def sha256_file(path: str | Path, chunk_size: int = 64 * 1024) -> str:
    """Calcula SHA-256 em streaming, sem carregar o arquivo inteiro na memória."""
    if chunk_size < 1:
        raise ValueError("chunk_size deve ser maior que zero.")
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def iter_raster_windows(
    path: str | Path,
    block_size: int = 512,
    indexes: tuple[int, ...] | None = None,
) -> Iterator[RasterWindow]:
    """Itera por janelas espaciais, mantendo o uso de memória limitado ao bloco.

    Os índices de banda são 1-based, conforme a API do Rasterio. A janela de
    borda pode ser menor que block_size. Pixels NoData/masked tornam-se NaN.
    """
    if block_size < 1:
        raise ValueError("block_size deve ser maior que zero.")

    with rasterio.open(path) as dataset:
        selected = indexes or tuple(range(1, dataset.count + 1))
        if not selected or any(i < 1 or i > dataset.count for i in selected):
            raise ValueError(f"Selecione bandas entre 1 e {dataset.count}.")

        for row_off in range(0, dataset.height, block_size):
            height = min(block_size, dataset.height - row_off)
            for col_off in range(0, dataset.width, block_size):
                width = min(block_size, dataset.width - col_off)
                window = Window(col_off, row_off, width, height)
                masked = dataset.read(
                    indexes=list(selected),
                    window=window,
                    out_dtype="float32",
                    masked=True,
                )
                data = np.moveaxis(masked.filled(np.nan), 0, -1)
                yield RasterWindow(
                    window=window,
                    data=data,
                    transform=dataset.window_transform(window),
                )
