import numpy as np
import rasterio
from rasterio.transform import from_origin

from aurora_geointelligence.sentinel2_ingest import build_sentinel2_stack


def _asset(path, values, dtype="uint16", transform=None):
    values = np.asarray(values)
    with rasterio.open(
        path, "w", driver="GTiff", height=values.shape[0], width=values.shape[1],
        count=1, dtype=dtype, crs="EPSG:32623",
        transform=transform or from_origin(500000, 7800000, 10, 10),
    ) as ds:
        ds.write(values.astype(dtype), 1)
        ds.scales = (0.0001 if dtype != "uint8" else 1.0,)
        ds.offsets = (0.0,)
    return str(path)


def test_build_sentinel2_stack_preserves_grid_and_uses_scl_nearest(tmp_path):
    red = _asset(tmp_path / "B04.tif", np.full((32, 32), 2000, dtype=np.uint16))
    nir = _asset(tmp_path / "B08.tif", np.full((32, 32), 6000, dtype=np.uint16))
    scl = _asset(tmp_path / "SCL.tif", np.full((32, 32), 4, dtype=np.uint8), dtype="uint8")
    output = tmp_path / "stack.tif"
    report = build_sentinel2_stack(red, nir, scl, output, block_size=32)
    assert report["bands"] == ["B04_red", "B08_nir", "SCL"]
    assert report["resampling"]["SCL"] == "nearest"
    with rasterio.open(output) as ds:
        assert ds.count == 3
        assert ds.crs.to_string() == "EPSG:32623"
        assert ds.scales == (0.0001, 0.0001, 1.0)
        assert np.all(ds.read(3) == 4)


def test_build_sentinel2_stack_rejects_untrusted_remote_host(tmp_path):
    import pytest
    with pytest.raises(ValueError, match="domínio AWS S3"):
        build_sentinel2_stack(
            "https://example.com/red.tif", "https://example.com/nir.tif",
            "https://example.com/scl.tif", tmp_path / "stack.tif",
        )


def test_build_sentinel2_stack_rejects_private_or_untrusted_https_host(
    tmp_path, monkeypatch
):
    import pytest

    import aurora_geointelligence.sentinel2_ingest as ingest

    monkeypatch.setattr(
        ingest, "validate_public_https_url",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(ValueError("blocked")),
    )
    with pytest.raises(ValueError, match="domínio AWS S3"):
        build_sentinel2_stack(
            "https://bucket.s3.amazonaws.com/red.tif",
            "https://bucket.s3.amazonaws.com/nir.tif",
            "https://bucket.s3.amazonaws.com/scl.tif",
            tmp_path / "stack.tif",
        )
