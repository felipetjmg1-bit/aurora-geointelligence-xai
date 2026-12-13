"""Physical normalized-difference spectral indices."""
import numpy as np

def normalized_difference(a, b):
    a, b = np.asarray(a, dtype=np.float32), np.asarray(b, dtype=np.float32)
    if a.shape != b.shape:
        raise ValueError("Bandas devem possuir dimensões idênticas.")
    den = a + b
    out = np.full(a.shape, np.nan, dtype=np.float32)
    valid = np.isfinite(a) & np.isfinite(b) & (np.abs(den) > 1e-8)
    np.divide(a - b, den, out=out, where=valid)
    return np.clip(out, -1.0, 1.0)

def calculate_indices(bands):
    required = {"red", "green", "nir", "swir1", "swir2"}
    missing = required.difference(bands)
    if missing:
        raise ValueError(f"Bandas ausentes: {sorted(missing)}")
    return {"NDVI": normalized_difference(bands["nir"], bands["red"]), "NDWI": normalized_difference(bands["green"], bands["nir"]), "NBR": normalized_difference(bands["nir"], bands["swir2"])}
