from pipeline.volume_disputes import resolve


def test_ties_require_independent_agreement_and_prior_support():
    row = {"reference": "", "a": "31000", "b": "22000", "c": "22000", "d": "31000"}
    assert resolve(row, 31000, 31000) == 31000
    assert resolve(row, 31000, 22000) is None
    assert resolve(row, 22000, None) is None
    assert resolve(row, 37000, 37000) is None
    assert resolve(dict(row, reference="31000"), 22000, 22000) is None
    assert resolve(dict(row, reference="31000"), None, 22000) == 31000


def test_full_frame_and_supplementary_outputs(tmp_path, monkeypatch):
    from pipeline import volume_audit, volume_confirmation, volume_disputes
    from pipeline.accuracy import ledger

    monkeypatch.setattr(volume_audit, "OUT", tmp_path)
    monkeypatch.setattr(volume_disputes, "OUT", tmp_path)
    base = volume_confirmation.complete()
    after = volume_disputes.run()
    assert base["different"] == 106 and base["unresolved"] == 155
    assert base["n"] == after["n"] == 4963
    assert after["controls"] == 120 and after["rechecked"] == 138
    assert after["unresolved"] == 92
    assert after["different"] == 121
    assert after["resolved_but_transcription_missing"] == 1
    assert after["posthoc_random"]["upper95"] == 236 / 4963
    assert after["posthoc_random"]["unresolved"] == 33
    assert after["posthoc_random"]["different"] == 46
    assert (
        after["different"] + after["unresolved"]
        == 261 - after["recovered_agreement"] + after["controls_disputed"]
    )
    old = list(ledger(tmp_path / "volume-verified.csv"))
    new = list(ledger(tmp_path / "volume-disputes.csv"))
    for a, b in zip(old, new, strict=True):
        assert a["id"] == b["id"] and a["comparison"] == b["comparison"]
        assert a["outcome"] == b["primary"] and a["reference"] == b["prior_reference"]
        if b["outcome"] == "same" and b["primary"] != "same":
            assert b["e"] == b["f"] == a["comparison"]
            assert sum(b[k] == b["e"] for k in "abcd") >= 2
