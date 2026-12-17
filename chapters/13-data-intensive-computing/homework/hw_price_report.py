"""Build a point-in-time price report from quotes in integer ticks."""

from collections.abc import Iterable

Quote = tuple[str, int, int, int, int]
ROWS: list[Quote] = [
    ("A", 55, 56, 1, 100),
    ("A", 59, 61, 2, 110),
    ("B", 58, 60, 2, 104),
    ("B", 58, 59, 1, 103),
    ("C", 54, 55, 1, 200),
]


def latest(rows: Iterable[Quote], cutoff: int, max_age: int) -> dict[str, int]:
    """Return the latest eligible price per symbol, including both boundaries."""
    raise NotImplementedError


def summarize(prices: Iterable[int]) -> tuple[int, float | None, float | None]:
    """Return count, mean and population variance."""
    raise NotImplementedError


if __name__ == "__main__":
    prices = latest(ROWS, 60, 5)
    assert prices == {"A": 100, "B": 104}
    assert summarize(prices.values()) == (2, 102, 4)
    assert summarize([]) == (0, None, None)
    assert latest(ROWS, 61, 5) == {"A": 110, "B": 104}
