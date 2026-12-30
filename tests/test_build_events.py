import hashlib
import json

import duckdb

import build_events


def messages(root):
    return duckdb.connect().execute(
        f"select event_id, arrival_ms, payload from '{root}/events/wave_*.parquet'").fetchall()


def test_every_request_is_sent_and_only_faults_add_messages(built):
    summary, root = built
    extra = summary["faults"]["duplicate"] + summary["faults"]["conflict"]
    assert summary["requests"] == 40_000
    assert summary["messages"] == 40_000 + extra == len(messages(root))
    assert len({m[0] for m in messages(root)}) == 40_000


def test_same_seed_gives_same_events(built, small_source, tmp_path):
    _, root = built
    build_events.build(small_source, tmp_path / "e", tmp_path / "k")
    def digest(folder):
        rows = sorted(duckdb.connect().execute(
            f"select * from '{folder}/wave_*.parquet'").fetchall())
        return hashlib.sha256(repr(rows).encode()).hexdigest()
    assert digest(tmp_path / "e") == digest(root / "events")


def test_nothing_arrives_before_it_happens(built):
    _, root = built
    early = duckdb.connect().execute(
        f"select count(*) from '{root}/key/answer_key.parquet' where arrival < event_time")
    assert early.fetchone()[0] == 0


def test_maintenance_holds_events_until_the_window_ends(built):
    summary, root = built
    assert summary["maintenance_windows"] == 1
    low, high = duckdb.connect().execute(
        f"select min(strftime(arrival, '%H:%M')), max(strftime(arrival, '%H:%M')) "
        f"from '{root}/key/answer_key.parquet' where held").fetchone()
    assert (low, high) >= ("11:00", "11:01") and high <= "11:02"


def test_payloads_follow_the_contract(built):
    _, root = built
    con = duckdb.connect()
    faults = dict(con.execute(
        f"select event_id, fault from '{root}/key/answer_key.parquet'").fetchall())
    fields = {"event_id", "schema_version", "event_time", "team", "session_id", "workload",
              "model", "input_tokens", "output_tokens", "latency_s", "status"}
    broken = 0
    for event_id, _, payload in messages(root):
        try:
            body = json.loads(payload)
        except json.JSONDecodeError:
            assert faults[event_id] == "truncated"
            broken += 1
            continue
        missing = fields - body.keys()
        assert missing == ({"event_time"} if faults[event_id] == "missing_time" else set())
    assert broken > 0


def test_control_totals_equal_the_source(built, small_source):
    _, root = built
    con = duckdb.connect()
    want = con.execute(f"""select count(*), sum("Request tokens") from
        '{small_source}/BurstGPT_1.csv'""").fetchone()
    have = con.execute(f"""select sum(requests), sum(input_tokens) from
        '{root}/events/control_totals.csv'""").fetchone()
    assert want == have
