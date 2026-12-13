import numpy as np

from cases.validation_case_01.fetch_stac_scene import apply_scl_mask


def test_scl_mask_removes_cloud_shadow_and_invalid_classes():
    scl = np.array([[4, 5, 6], [3, 8, 9]], dtype=np.float32)
    bands = [np.ones((2, 3), dtype=np.float32) for _ in range(5)]
    masked, metadata = apply_scl_mask(bands, scl)
    assert metadata["applied"] is True
    assert metadata["masked_pixels"] == 3
    assert metadata["valid_pixels_after_mask"] == 3
    for band in masked:
        assert np.isfinite(band[0]).all()
        assert np.isnan(band[1]).all()


def test_scl_mask_marks_missing_scl_pixels_invalid():
    scl = np.array([[4, np.nan], [6, 3]], dtype=np.float32)
    bands = [np.ones((2, 2), dtype=np.float32)]
    masked, metadata = apply_scl_mask(bands, scl)
    assert metadata["masked_pixels"] == 2
    assert np.isnan(masked[0][0, 1])
    assert np.isnan(masked[0][1, 1])
