"""Windowed assembly of Sentinel-2 COG assets into a co-registered stack."""
from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from typing import Any

import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.vrt import WarpedVRT
from rasterio.windows import Window

from .security import validate_public_https_url

REMOTE_ASSET_HOSTS = (".s3.amazonaws.com", ".amazonaws.com")


def _validate_asset_href(href: str) -> None:
    value = str(href)
    if value.lower().startswith("https://"):
        try:
            validate_public_https_url(value, allowed_hosts=REMOTE_ASSET_HOSTS)
        except ValueError as exc:
            raise ValueError(
                "Assets remotos devem usar HTTPS em domínio AWS S3 público confiável."
            ) from exc
        return
    path = Path(value)
    if path.is_symlink() or not path.is_file():
        raise ValueError(
            "Asset deve ser um caminho local existente e regular ou URL HTTPS AWS S3."
        )


def _file_sha256(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_sentinel2_stack(
    red_href: str,
    nir_href: str,
    scl_href: str,
    output_path: str | Path,
    *,
    block_size: int = 512,
) -> dict[str, Any]:
    """Build a three-band B04/B08/SCL stack on the red asset's grid.

    Reflectance assets use bilinear resampling; categorical SCL uses nearest.
    Remote COGs are read through Rasterio/GDAL range requests, window by window.
    """
    for href in (red_href, nir_href, scl_href):
        _validate_asset_href(href)
    if not 32 <= block_size <= 4096:
        raise ValueError("block_size deve estar entre 32 e 4096.")
    output = Path(output_path)
    local_inputs = [
        Path(href).resolve()
        for href in (red_href, nir_href, scl_href)
        if not str(href).lower().startswith("https://")
    ]
    if output.resolve() in local_inputs:
        raise ValueError("O arquivo de saída não pode sobrescrever um asset de entrada.")
    output.parent.mkdir(parents=True, exist_ok=True)

    with rasterio.Env(
        AWS_NO_SIGN_REQUEST="YES",
        GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",
        GDAL_HTTP_TIMEOUT="30",
        GDAL_HTTP_MAX_RETRY="2",
        GDAL_HTTP_RETRY_DELAY="1",
    ):
        with (
            rasterio.open(red_href) as red,
            rasterio.open(nir_href) as nir,
            rasterio.open(scl_href) as scl,
        ):
            if any(ds.count != 1 for ds in (red, nir, scl)):
                raise ValueError("Cada asset de entrada deve conter exatamente uma banda.")
            if any(ds.crs is None for ds in (red, nir, scl)):
                raise ValueError("Todos os assets precisam declarar CRS.")
            profile = red.profile.copy()
            profile.update(
                driver="GTiff",
                count=3,
                dtype="float32",
                nodata=np.nan,
                compress="deflate",
                tiled=True,
                blockxsize=256,
                blockysize=256,
            )
            with (
                WarpedVRT(
                    nir,
                    crs=red.crs,
                    transform=red.transform,
                    width=red.width,
                    height=red.height,
                    resampling=Resampling.bilinear,
                    dtype="float32",
                ) as nir_vrt,
                WarpedVRT(
                    scl,
                    crs=red.crs,
                    transform=red.transform,
                    width=red.width,
                    height=red.height,
                    resampling=Resampling.nearest,
                    dtype="float32",
                ) as scl_vrt,
                rasterio.open(output, "w", **profile) as dst,
            ):
                for row in range(0, red.height, block_size):
                    for col in range(0, red.width, block_size):
                        window = Window(
                            col,
                            row,
                            min(block_size, red.width - col),
                            min(block_size, red.height - row),
                        )
                        red_block = red.read(
                            1, window=window, masked=True, out_dtype="float32"
                        )
                        nir_block = nir_vrt.read(
                            1, window=window, masked=True, out_dtype="float32"
                        )
                        scl_block = scl_vrt.read(
                            1, window=window, masked=True, out_dtype="float32"
                        )
                        for band, block in (
                            (1, red_block),
                            (2, nir_block),
                            (3, scl_block),
                        ):
                            values = block.filled(np.nan).astype(np.float32)
                            dst.write(values, band, window=window)
                dst.scales = (
                    float(red.scales[0]),
                    float(nir.scales[0]),
                    1.0,
                )
                dst.offsets = (
                    float(red.offsets[0]),
                    float(nir.offsets[0]),
                    0.0,
                )
                dst.set_band_description(1, "B04_red")
                dst.set_band_description(2, "B08_nir")
                dst.set_band_description(3, "SCL_nearest")
                dst.update_tags(
                    source="Element84 Earth Search Sentinel-2 L2A assets",
                    resampling_red="native red grid",
                    resampling_nir="bilinear",
                    resampling_scl="nearest",
                )
    return {
        "stack_path": str(output),
        "stack_sha256": _file_sha256(output),
        "width": red.width,
        "height": red.height,
        "crs": str(red.crs),
        "transform": list(red.transform),
        "bands": ["B04_red", "B08_nir", "SCL"],
        "resampling": {
            "B04": "native red grid",
            "B08": "bilinear",
            "SCL": "nearest",
        },
        "asset_hrefs": {
            "red": red_href,
            "nir": nir_href,
            "scl": scl_href,
        },
        "limitations": [
            "Remote assets are read from public AWS S3 HTTPS endpoints using GDAL range requests.",
            "The red asset defines the target grid; confirm that this is appropriate for the study.",
            "Radiometric scale/offset metadata is preserved for red and NIR; verify source product metadata.",
            "This operation does not perform atmospheric correction or scientific quality assessment.",
        ],
    }
