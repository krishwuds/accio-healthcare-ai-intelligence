from pipeline.signal_processor import dedupe_signals, score_signal, rank_signals


def test_score_signal_prefers_official_recent_signal():
    signal = {"source": "fda", "title": "FDA clearance for clinical AI diagnostic", "url": "https://www.fda.gov/example"}
    assert score_signal(signal) >= 0.5


def test_dedupe_signals_removes_same_url():
    signals = [
        {"source": "arxiv", "title": "Healthcare AI", "url": "https://arxiv.org/abs/1"},
        {"source": "arxiv", "title": "Healthcare AI duplicate", "url": "https://arxiv.org/abs/1"},
    ]
    assert len(dedupe_signals(signals)) == 1


def test_rank_signals_adds_quality_score():
    ranked = rank_signals([{"source": "fda", "title": "FDA clinical AI clearance", "url": "https://www.fda.gov/a"}])
    assert ranked and "quality_score" in ranked[0]
