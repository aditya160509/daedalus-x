"""Published World Finals field: sampling follows the percentiles."""

import numpy as np
import pytest

from daedalus import rivals


def test_sampled_field_follows_the_published_percentiles() -> None:
    field = rivals.sample_field(20_000, seed=1)
    assert np.median(field.other_best_total_s) == pytest.approx(1.249, abs=0.003)
    assert np.quantile(field.other_best_car_s, 0.9) == pytest.approx(1.119, abs=0.003)
    assert field.other_best_total_s.min() >= 1.141 and field.other_best_car_s.min() >= 1.023
    assert field.source == "estimated"
    assert [o.size for o in field.round_opponents_s] == [16, 8, 4, 2]
    with pytest.raises(ValueError, match="at least 3"):
        rivals.sample_field(2)
