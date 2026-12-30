from datetime import date, timedelta

import pytest

import cache_sim
import forecast


def req(tokens, ids):
    return {"input_length": tokens, "hash_ids": ids}


def test_only_an_unbroken_prefix_counts():
    out = cache_sim.simulate([req(1536, [1, 2, 3]), req(1536, [1, 9, 3])], None)
    assert out["read_tokens"] == 512


def test_reads_never_exceed_the_request():
    out = cache_sim.simulate([req(600, [1, 2]), req(600, [1, 2])], None)
    assert out["read_tokens"] == 600


def test_oldest_blocks_leave_a_full_cache():
    calls = [req(512, [1]), req(512, [2]), req(512, [1])]
    assert cache_sim.simulate(calls, 1)["read_tokens"] == 0
    assert cache_sim.simulate(calls, 2)["read_tokens"] == 512


def test_break_even():
    assert cache_sim.input_cost(cache_sim.break_even()) == pytest.approx(1.0)
    assert cache_sim.input_cost(0.0) == 1.25


def test_forecast_never_crosses_a_gap_or_sees_the_future():
    first = date(2024, 1, 1)
    days = [(first + timedelta(d), 1.0 if d < 21 else 100.0) for d in range(28)]
    days += [(first + timedelta(d), 7.0) for d in range(40, 61)]
    parts = forecast.segments(days)
    assert [len(p) for p in parts] == [28, 21]
    rows = forecast.backtest(parts)
    jump = next(r for r in rows if r["origin"] == first + timedelta(21))
    assert jump["actual"] == 700 and all(jump[m] == pytest.approx(7) for m in forecast.METHODS)
    assert rows[-1]["origin"] == first + timedelta(54) and rows[-1]["last week again"] == 49
