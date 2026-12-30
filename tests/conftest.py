"""A small source in the published file layout, so tests need no download, Kafka or cloud."""
import random

import pytest


@pytest.fixture(scope="session")
def small_source(tmp_path_factory):
    folder = tmp_path_factory.mktemp("source")
    rng = random.Random(1)
    head = "Timestamp,Model,Request tokens,Response tokens,Total tokens,Log Type\n"
    rows = []
    for i in range(40_000):
        ts = 86_400 * 4 + i * 5
        a, b = rng.randint(1, 900), rng.choice([0, 5, 80, 300])
        a = 0 if b == 0 else a
        rows.append(f"{ts},{rng.choice(['ChatGPT', 'GPT-4'])},{a},{b},{a + b},API log\n")
    (folder / "BurstGPT_1.csv").write_text(head + "".join(rows))
    return folder


@pytest.fixture(scope="session")
def built(small_source, tmp_path_factory):
    import build_events
    root = tmp_path_factory.mktemp("built")
    summary = build_events.build(small_source, root / "events", root / "key")
    return summary, root
