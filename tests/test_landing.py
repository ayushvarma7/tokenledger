import gzip
import json

import check_landing
import land


def rows(start, count):
    return [(o, 1_700_000_000_000 + o, b'{"event_id":"x"}') for o in range(start, start + count)]


def test_file_name_carries_the_offsets_and_content_round_trips(tmp_path):
    path = land.write(tmp_path, 2, rows(100, 5))
    assert path.name == "p2-000000000100-000000000104.jsonl.gz"
    with gzip.open(path) as fh:
        lines = [json.loads(x) for x in fh]
    assert [x["offset"] for x in lines] == [100, 101, 102, 103, 104]
    assert lines[0]["payload"] == '{"event_id":"x"}'
    assert not list(tmp_path.glob(".*.tmp"))


def test_unfinished_files_are_not_progress(tmp_path):
    land.write(tmp_path, 0, rows(0, 3))
    (tmp_path / ".p0-000000000003-000000000005.jsonl.gz.tmp").write_bytes(b"half")
    assert land.landed(tmp_path) == {0: [(0, 2)]}


def test_gaps_and_overlaps_are_reported():
    assert land.check_contiguous({0: [(0, 9), (10, 19)]}) == []
    assert "gap" in land.check_contiguous({0: [(0, 9), (11, 19)]})[0]
    assert "overlap" in land.check_contiguous({0: [(0, 9), (9, 19)]})[0]
    assert "gap" in land.check_contiguous({1: [(5, 9)]})[0]


def test_cloud_check_agrees():
    good = ["p0-000000000000-000000000009.jsonl.gz", "p0-000000000010-000000000019.jsonl.gz"]
    assert check_landing.problems(good, {"0": 19}) == []
    assert check_landing.problems(good[1:], {"0": 19})
    assert check_landing.problems([], {"0": 19})
    assert check_landing.problems([*good, "notes.txt"], {"0": 19})


def test_a_contiguous_but_unfinished_delivery_is_refused():
    first = ["p0-000000000000-000000000009.jsonl.gz"]
    assert "marker says 19" in check_landing.problems(first, {"0": 19})[0]
    assert check_landing.problems(first, {"0": 9, "1": 9}) == ["partition 1: no files"]


def test_files_from_a_killed_run_are_queued_by_the_next_one(tmp_path):
    land.write(tmp_path, 0, rows(0, 3))
    assert land.record(tmp_path, {}) == ["p0-000000000000-000000000002.jsonl.gz"]
    land.write(tmp_path, 0, rows(3, 2))  # landed, then killed before record()
    land.write(tmp_path, 0, rows(5, 2))
    assert land.record(tmp_path, {}) == ["p0-000000000003-000000000004.jsonl.gz",
                                         "p0-000000000005-000000000006.jsonl.gz"]
    assert land.record(tmp_path, {}) == []
