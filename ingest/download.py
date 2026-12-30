"""Download the public traces and check them against recorded SHA-256 values."""
from __future__ import annotations

import hashlib
import urllib.request

from common import SOURCE

BURST = "https://github.com/HPMLL/BurstGPT/releases/download/v2.0/BurstGPT_{}.csv"
MOON = ("https://raw.githubusercontent.com/kvcache-ai/Mooncake/main/"
        "FAST25-release/traces/{}_trace.jsonl")
FILES = {
    "BurstGPT_1.csv": (BURST.format(1),
        "4bb3783693d0a435686fbfc885615d2349bd067239079fa4b749f2e679e12122"),
    "BurstGPT_2.csv": (BURST.format(2),
        "44bf5942b03fca42c01a226a545ad3a750ec62688faecd67b6831c56a8928bf7"),
    "BurstGPT_3.csv": (BURST.format(3),
        "2299986a07388aa303ec2c41d1131e756db650a39ed6ef9dfe7cc3d7f9a43b8f"),
    "mooncake_conversation.jsonl": (MOON.format("conversation"),
        "b8cbb061a85206d729d91cdc2981f43c9e0d99209dce588d3af5f7934408b9df"),
    "mooncake_synthetic.jsonl": (MOON.format("synthetic"),
        "bd070915a98fc0ed264d7cfef2ce746002eb3076a695ec31ba2674c0111ec131"),
    "mooncake_toolagent.jsonl": (MOON.format("toolagent"),
        "48a2db1a13d3bc05e6330140c64f604ba366df20d3c9e128b5c35a01c1fa5f71"),
}


def digest(path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while block := fh.read(1 << 20):
            h.update(block)
    return h.hexdigest()


def main() -> None:
    SOURCE.mkdir(parents=True, exist_ok=True)
    for name, (url, expected) in FILES.items():
        path = SOURCE / name
        if not path.exists():
            print("downloading", name)
            urllib.request.urlretrieve(url, path)
        if digest(path) != expected:
            raise SystemExit(f"{name}: checksum differs from the recorded one")
        print("ok", name)


if __name__ == "__main__":
    main()
