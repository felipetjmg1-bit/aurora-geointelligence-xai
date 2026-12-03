"""Leitura geoespacial em janelas para rasters maiores que a memória disponível.

Este módulo fornece primitivas CPU-first para leitura em blocos, preservando
NoData, georreferência local de cada janela e uso de memória limitado ao bloco.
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


def resolve_window_layout(
    path: str | Path,
    block_size: int = 512,
    indexes: tuple[int, ...] | None = None,
) -> tuple[int, int, str]:
    """Resolve janelas alinhadas aos tiles nativos quando isso é vantajoso.

    GeoTIFFs tiled usam o tamanho nativo dos blocos quando ele cabe no limite
    solicitado. Rasters striped, blocos heterogêneos ou blocos maiores que o
    limite usam janelas regulares para evitar janelas de uma única linha ou
    blocos excessivamente grandes.
    """
    if block_size < 1:
        raise ValueError("block_size deve ser maior que zero.")
    with rasterio.open(path) as dataset:
        selected = tuple(range(1, dataset.count + 1)) if indexes is None else tuple(indexes)
        if not selected or any(i < 1 or i > dataset.count for i in selected):
            raise ValueError(f"Selecione bandas entre 1 e {dataset.count}.")
        shapes = {dataset.block_shapes[i - 1] for i in selected}
        if len(shapes) == 1:
            block_height, block_width = next(iter(shapes))
            if (
                block_height > 1 and block_width > 1
                and block_height <= block_size and block_width <= block_size
            ):
                return block_height, block_width, "native_geotiff_blocks"
    return block_size, block_size, "fixed_size_fallback"


def iter_raster_windows(
    path: str | Path,
    block_size: int = 512,
    indexes: tuple[int, ...] | None = None,
) -> Iterator[RasterWindow]:
    """Itera por janelas alinhadas aos blocos nativos quando apropriado.

    Os índices de banda são 1-based, conforme a API do Rasterio. Janelas de
    borda podem ser menores. Pixels NoData/masked tornam-se NaN.
    """
    if block_size < 1:
        raise ValueError("block_size deve ser maior que zero.")

    with rasterio.open(path) as dataset:
        selected = tuple(range(1, dataset.count + 1)) if indexes is None else tuple(indexes)
        if not selected or any(i < 1 or i > dataset.count for i in selected):
            raise ValueError(f"Selecione bandas entre 1 e {dataset.count}.")
        shapes = {dataset.block_shapes[i - 1] for i in selected}
        layout_height = layout_width = block_size
        if len(shapes) == 1:
            block_height, block_width = next(iter(shapes))
            if (
                block_height > 1 and block_width > 1
                and block_height <= block_size and block_width <= block_size
            ):
                layout_height, layout_width = block_height, block_width

        for row_off in range(0, dataset.height, layout_height):
            height = min(layout_height, dataset.height - row_off)
            for col_off in range(0, dataset.width, layout_width):
                width = min(layout_width, dataset.width - col_off)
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
