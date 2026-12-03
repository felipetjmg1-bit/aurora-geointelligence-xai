"""Gera um GeoTIFF sintético determinístico para validação de engenharia."""
from pathlib import Path
import argparse
import numpy as np
import rasterio
from rasterio.transform import from_origin

def generate(output: str | Path = "aurora_synthetic_4band_masked_256.tif") -> Path:
    height = width = 256
    rows, cols = np.indices((height, width))
    zone = np.where(cols < 85, 0, np.where(cols < 170, 1, 2))
    bands = np.stack([
        0.12 + 0.0008 * rows + 0.015 * np.sin(cols / 11),
        np.where(zone == 0, 0.18, np.where(zone == 1, 0.32, 0.24)) + 0.0002 * rows,
        np.where(zone == 0, 0.42, np.where(zone == 1, 0.21, 0.36)) + 0.00015 * cols,
        np.where(zone == 0, 0.55, np.where(zone == 1, 0.28, 0.48)) + 0.0001 * rows,
    ]).astype("float32")
    mask = np.full((height, width), 255, dtype=np.uint8)
    mask[40:82, 30:92] = 0
    mask[(rows > 130) & (np.abs(cols - (rows - 100)) < 5)] = 0
    profile = dict(driver="GTiff", height=height, width=width, count=4,
                   dtype="float32", crs="EPSG:4326",
                   transform=from_origin(-48.0, -15.0, 0.0001, 0.0001),
                   compress="deflate", predictor=3, tiled=True,
                   blockxsize=256, blockysize=256)
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(output, "w", **profile) as dst:
        dst.write(bands)
        dst.write_mask(mask)
        for i, name in enumerate(("blue_synthetic", "green_synthetic",
                                  "red_synthetic", "nir_synthetic"), 1):
            dst.set_band_description(i, name)
    return output

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="aurora_synthetic_4band_masked_256.tif")
    args = parser.parse_args()
    print(generate(args.output))
