#!/usr/bin/env python3
"""Download the public Singapore Pools result archives and write compact JSON.

TOTO (6 out of 49, the current matrix) comes from Liddat's draw file, which
starts at draw 2995 on 9 Oct 2014. Draws after that file's last row are taken
from TheEverestLab/TOTO-SG-Data, which republishes the Singapore Pools feed.

4D comes from Liddat's file back to draw 1 on 31 May 1986, with the same
feed supplying any newer draws.
"""

from __future__ import annotations

import csv
import io
import json
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "src" / "data"
RAW = ROOT / ".data-raw"

TOTO_CSV = "https://liddat.com/lottery/toto/toto-results.csv"
FOURD_CSV = "https://liddat.com/lottery/4d/4d-results.csv"
EVEREST_TOTO = "https://raw.githubusercontent.com/TheEverestLab/TOTO-SG-Data/main/toto/draws-all.json"
EVEREST_4D = "https://raw.githubusercontent.com/TheEverestLab/TOTO-SG-Data/main/4d/draws-all.json"

UA = {"User-Agent": "draw-desk/1.0 (history archive; educational)"}


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as res:
        return res.read()


def load(name: str, url: str) -> bytes:
    RAW.mkdir(parents=True, exist_ok=True)
    path = RAW / name
    if not path.exists() or path.stat().st_size < 1000:
        path.write_bytes(fetch(url))
    return path.read_bytes()


def blank_int(value: str) -> int:
    value = (value or "").strip()
    return int(value) if value else 0


def toto_from_liddat(text: str) -> list[dict]:
    rows = []
    for row in csv.DictReader(io.StringIO(text)):
        numbers = [int(row[f"n{i}"]) for i in range(1, 7)]
        additional = int(row["additional"])
        draw = int(row["draw"])
        if sorted(numbers) != numbers:
            numbers = sorted(numbers)
        if len(set(numbers)) != 6 or not all(1 <= n <= 49 for n in numbers):
            raise SystemExit(f"bad TOTO numbers in draw {draw}")
        if not 1 <= additional <= 49 or additional in numbers:
            raise SystemExit(f"bad additional in draw {draw}")
        winners = [blank_int(row[f"group{g}_winners"]) for g in range(1, 8)]
        shares = []
        for g in range(1, 5):
            winners_g = winners[g - 1]
            share = blank_int(row[f"group{g}_share"])
            shares.append(share if winners_g else 0)
        rows.append(
            {
                "draw": draw,
                "date": row["date"],
                "numbers": numbers,
                "additional": additional,
                "jackpot": blank_int(row["group1_prize"]),
                "shares": shares,
                "winners": winners,
                "cascade": 1 if (row.get("kind") or "").strip() == "cascade" else 0,
            }
        )
    rows.sort(key=lambda r: r["draw"])
    return rows


def toto_from_everest(payload: dict) -> dict[int, dict]:
    out = {}
    for draw in payload["draws"]:
        numbers = sorted(int(n) for n in draw["winningNumbers"])
        additional = int(draw["additionalNumber"])
        number = int(draw["drawNumber"])
        prizes = {int(p["group"]): p for p in draw.get("prizes", [])}
        winners = [int(prizes.get(g, {}).get("numberOfWinners") or 0) for g in range(1, 8)]
        shares = []
        for g in range(1, 5):
            prize = prizes.get(g, {})
            share = int(prize.get("shareAmount") or 0)
            shares.append(share if winners[g - 1] else 0)
        out[number] = {
            "draw": number,
            "date": draw["drawDate"],
            "numbers": numbers,
            "additional": additional,
            "jackpot": int(draw.get("jackpotAmount") or 0),
            "shares": shares,
            "winners": winners,
            "cascade": 0,
        }
    return out


def fourd_from_liddat(text: str) -> list[dict]:
    rows = []
    for row in csv.DictReader(io.StringIO(text)):
        def four(value: str) -> str:
            value = value.strip()
            if len(value) > 4 or not value.isdigit():
                raise SystemExit(f"bad 4D number {value!r} in draw {row['draw']}")
            return value.zfill(4)

        starters = [four(row[f"starter{i}"]) for i in range(1, 15) if row[f"starter{i}"].strip()]
        consolations = [four(row[f"consolation{i}"]) for i in range(1, 11) if row[f"consolation{i}"].strip()]
        rows.append(
            {
                "draw": int(row["draw"]),
                "date": row["date"],
                "first": four(row["first"]),
                "second": four(row["second"]),
                "third": four(row["third"]),
                "starters": starters,
                "consolations": consolations,
            }
        )
    rows.sort(key=lambda r: r["draw"])
    return rows


def fourd_from_everest(payload: dict) -> dict[int, dict]:
    out = {}
    for draw in payload["draws"]:
        number = int(draw["drawNumber"])
        out[number] = {
            "draw": number,
            "date": draw["drawDate"],
            "first": str(draw["firstPrize"]).zfill(4),
            "second": str(draw["secondPrize"]).zfill(4),
            "third": str(draw["thirdPrize"]).zfill(4),
            "starters": [str(n).zfill(4) for n in draw["starterPrizes"]],
            "consolations": [str(n).zfill(4) for n in draw["consolationPrizes"]],
        }
    return out


def same_toto(a: dict, b: dict) -> bool:
    return a["date"] == b["date"] and a["numbers"] == b["numbers"] and a["additional"] == b["additional"]


def same_prize_list(kept: list[str], feed: list[str]) -> bool:
    """The results feed drops a repeated listing of the same prize number."""
    if kept == feed:
        return True
    return sorted(set(kept)) == sorted(feed) == sorted(set(feed))


def same_fourd(a: dict, b: dict) -> bool:
    return (
        a["date"] == b["date"]
        and a["first"] == b["first"]
        and a["second"] == b["second"]
        and a["third"] == b["third"]
        and same_prize_list(a["starters"], b["starters"])
        and same_prize_list(a["consolations"], b["consolations"])
    )


def merge_toto(base: list[dict], extra: dict[int, dict]) -> list[dict]:
    by_draw = {row["draw"]: row for row in base}
    checked = 0
    for number, row in extra.items():
        if number in by_draw:
            if not same_toto(by_draw[number], row):
                raise SystemExit(f"TOTO draw {number} disagrees between Liddat and the results feed")
            checked += 1
    if checked < 100:
        raise SystemExit(f"only {checked} overlapping TOTO draws, refusing to merge")
    merged = list(base)
    last = base[-1]["draw"]
    for number in sorted(extra):
        if number > last:
            merged.append(extra[number])
    return merged


def merge_fourd(base: list[dict], extra: dict[int, dict]) -> list[dict]:
    by_draw = {row["draw"]: row for row in base}
    checked = 0
    for number, row in extra.items():
        if number in by_draw:
            if not same_fourd(by_draw[number], row):
                raise SystemExit(f"4D draw {number} disagrees between Liddat and the results feed")
            checked += 1
    if checked < 100:
        raise SystemExit(f"only {checked} overlapping 4D draws, refusing to merge")
    merged = list(base)
    last = base[-1]["draw"]
    for number in sorted(extra):
        if number > last:
            merged.append(extra[number])
    return merged


def toto_tuple(row: dict) -> list:
    return [
        row["draw"],
        row["date"],
        row["numbers"],
        row["additional"],
        row["jackpot"],
        row["shares"],
        row["winners"],
        row["cascade"],
    ]


def fourd_tuple(row: dict) -> list:
    return [
        row["draw"],
        row["date"],
        row["first"],
        row["second"],
        row["third"],
        row["starters"],
        row["consolations"],
    ]


def main() -> None:
    toto_csv = load("toto-results.csv", TOTO_CSV).decode()
    fourd_csv = load("4d-results.csv", FOURD_CSV).decode()
    everest_toto = json.loads(load("everest-toto.json", EVEREST_TOTO))
    everest_4d = json.loads(load("everest-4d.json", EVEREST_4D))

    toto = merge_toto(toto_from_liddat(toto_csv), toto_from_everest(everest_toto))
    fourd = merge_fourd(fourd_from_liddat(fourd_csv), fourd_from_everest(everest_4d))

    for prev, row in zip(toto, toto[1:]):
        if row["draw"] != prev["draw"] + 1:
            raise SystemExit(f"TOTO draw gap between {prev['draw']} and {row['draw']}")
        if row["date"] < prev["date"]:
            raise SystemExit(f"TOTO dates go backwards at {row['draw']}")
    for prev, row in zip(fourd, fourd[1:]):
        if row["draw"] != prev["draw"] + 1:
            raise SystemExit(f"4D draw gap between {prev['draw']} and {row['draw']}")
        if row["date"] < prev["date"]:
            raise SystemExit(f"4D dates go backwards at {row['draw']}")

    next_toto = everest_toto.get("nextDraw") or {}
    next_4d = everest_4d.get("nextDraw") or {}
    meta = {
        "toto": {
            "fromDraw": toto[0]["draw"],
            "toDraw": toto[-1]["draw"],
            "fromDate": toto[0]["date"],
            "toDate": toto[-1]["date"],
            "count": len(toto),
            "feedUpdated": everest_toto.get("lastUpdated"),
            "next": {
                "label": next_toto.get("nextDrawDate"),
                "time": next_toto.get("nextDrawTime"),
                "jackpot": next_toto.get("nextDrawEstimatedJackpot"),
            },
            "sources": [TOTO_CSV, EVEREST_TOTO],
        },
        "fourd": {
            "fromDraw": fourd[0]["draw"],
            "toDraw": fourd[-1]["draw"],
            "fromDate": fourd[0]["date"],
            "toDate": fourd[-1]["date"],
            "count": len(fourd),
            "feedUpdated": everest_4d.get("lastUpdated"),
            "next": {
                "label": next_4d.get("nextDrawDate"),
                "time": next_4d.get("nextDrawTime"),
            },
            "sources": [FOURD_CSV, EVEREST_4D],
        },
    }

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "toto.json").write_text(json.dumps([toto_tuple(row) for row in toto], separators=(",", ":")))
    (OUT / "fourd.json").write_text(json.dumps([fourd_tuple(row) for row in fourd], separators=(",", ":")))
    (OUT / "meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(
        f"TOTO {meta['toto']['fromDraw']}–{meta['toto']['toDraw']} "
        f"({meta['toto']['fromDate']} to {meta['toto']['toDate']}, {meta['toto']['count']} draws)"
    )
    print(
        f"4D {meta['fourd']['fromDraw']}–{meta['fourd']['toDraw']} "
        f"({meta['fourd']['fromDate']} to {meta['fourd']['toDate']}, {meta['fourd']['count']} draws)"
    )


if __name__ == "__main__":
    main()
