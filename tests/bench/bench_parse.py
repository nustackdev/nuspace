"""What parsing a path or a selector costs, the first time and from the cache.

Run: .venv/bin/python tests/bench/bench_parse.py
"""

from __future__ import annotations

from timeit import repeat

from nuspace.lang.path import parse_path
from nuspace.lang.selector import parse_selector


PATHS = ["/", "/team/ideas", "../../team/ideas/2026/drafts/first"]
SELECTORS = [
    "*",
    ".web",
    ".board > status",
    "draft.web[icon=bot]",
    r'> .board.wide #h1 > draft.web[icon][title="Notes \"v1.2\""] *',
]
CALLS = 20_000


def ns(parse, text):
    """The best of five runs, in nanoseconds per call."""
    return min(repeat(lambda: parse(text), number=CALLS, repeat=5)) / CALLS * 1e9


def main():
    print(f"{'first':>9} {'cached':>9}")
    for parse, texts in ((parse_path, PATHS), (parse_selector, SELECTORS)):
        for text in texts:
            print(f"{ns(parse.__wrapped__, text):6.0f} ns {ns(parse, text):6.0f} ns  {text}")


if __name__ == "__main__":
    main()
