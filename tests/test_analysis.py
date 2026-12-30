import pytest

import cache_sim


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
