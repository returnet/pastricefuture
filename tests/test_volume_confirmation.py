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

    # Verify both sides of the post-hoc interval by integer arithmetic too.
    def scaled_tail(total_errors, observed):
        return (
            sum(
                comb(total_errors, i) * comb(total - total_errors, SIZE - i)
                for i in range(observed + 1)
            )
            * 20
        )

    assert scaled_tail(236, 79) >= comb(total, SIZE) > scaled_tail(237, 79)
    assert scaled_tail(274, 93) >= comb(total, SIZE) > scaled_tail(275, 93)
    assert upper(total, SIZE, 83, 0.05) == 247
    assert upper(total, SIZE, 84, 0.05) == 250


def test_confirmation_was_locked_before_the_balance():
    from pipeline.accuracy import ledger
    from pipeline.volume_audit import evaluate
    from pipeline.volume_loop import RECORDS

    frame, keys = prepare()
    stats, rows = evaluate(
        frame, list(ledger(RECORDS / "volume-confirmation.csv")), keys=keys
    )
    assert (stats["agree"], stats["different"], stats["unresolved"]) == (1827, 40, 53)
    assert stats["upper95"] == 274 / 4963
    assert sum(r["context_no"] != "" for r in rows) == 288
    _, remaining = prepare(remaining=True)
    assert not set(remaining).intersection(keys)
    assert len(remaining) == 3043
    assert len({frame[i].sha for i in keys + remaining}) == 4963


def test_every_final_reading_reuses_the_locked_comparison():
    from pipeline.accuracy import ledger
    from pipeline.volume_audit import evaluate
    from pipeline.volume_loop import RECORDS

    frame, keys = prepare(remaining=True)
    rest = {k: frame[k] for k in keys}
    report, rows = evaluate(
        rest, list(ledger(RECORDS / "volume-balance.csv")), keys=keys
    )
    assert len(rows) == report["n"] == report["population"] == 3043
    assert report["rate"] == report["upper95"]
    assert all(r["comparison"] == frame[r["id"]].value for r in rows)
