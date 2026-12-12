"""Published Singapore Pools TOTO formats.

Dates follow Singapore Pools milestones and the contemporary reports of those
changes. June 1988 is the month Singapore Pools publishes for the move to
6-out-of-42; the milestone list does not give the day, so this boundary uses
1 June 1988.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Format:
    format_id: str
    main_count: int
    pool_size: int
    additional_required: bool
    starts_on: str
    ends_on: str | None
    notes: str


FORMATS: tuple[Format, ...] = (
    Format(
        "5/49",
        5,
        49,
        False,
        "1986-05-19",
        "1988-05-31",
        "Computerised TOTO from 19 May 1986. Five main numbers from 1 to 49.",
    ),
    Format(
        "6/42",
        6,
        42,
        False,
        "1988-06-01",
        "1997-06-30",
        "From June 1988. Six main numbers from 1 to 42. Additional number is stored when a source file includes it.",
    ),
    Format(
        "6/45",
        6,
        45,
        False,
        "1997-07-01",
        "2014-10-06",
        "From 1 July 1997. Six main numbers from 1 to 45. Additional number is stored when a source file includes it.",
    ),
    Format(
        "6/49",
        6,
        49,
        True,
        "2014-10-07",
        None,
        "Current format from 7 October 2014. Six unique main numbers from 1 to 49, plus one additional number.",
    ),
)


def format_for_date(draw_date: str) -> Format | None:
    for item in FORMATS:
        if draw_date < item.starts_on:
            continue
        if item.ends_on is not None and draw_date > item.ends_on:
            continue
        return item
    return None
