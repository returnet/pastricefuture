from collections import Counter
from math import comb

from pipeline.accuracy_audit import upper
from pipeline.volume_confirmation import SIZE, prepare


def test_random_confirmation_freeze_and_sampling():
    frame, keys = prepare()
    assert len(keys) == len(set(keys)) == SIZE == 1920
    assert Counter(frame[k].paper for k in keys) == {
        "경성일보": 1085,
        "조선신문": 727,
        "매일신보": 108,
    }
    assert {frame[k].pub[:4] for k in keys} == {c.pub[:4] for c in frame.values()}
    assert sum(frame[k].value is None for k in keys) == 7
    assert len({frame[k].sha for k in keys}) == SIZE


def test_confirmation_boundary_with_no_rounding():
    total = 4963

    # 249 is the smallest number of failures at or above 5% of this frame.
    def numerator(hits):
        return sum(comb(249, i) * comb(total - 249, SIZE - i) for i in range(hits + 1))

    assert numerator(83) * 20 < comb(total, SIZE) <= numerator(84) * 20
    assert upper(total, SIZE, 83, 0.05) == 247
    assert upper(total, SIZE, 84, 0.05) == 250
