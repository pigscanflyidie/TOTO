#!/usr/bin/env python3
"""Write a single index.html of the current 6-out-of-49 TOTO record.

The page is self-contained. It is the file that gets committed to main so the
record can be opened without the rest of the desk.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "src" / "data" / "toto.json"
META = ROOT / "src" / "data" / "meta.json"

PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Draw Desk · TOTO record</title>
<style>
  :root { --turf:#143026; --paper:#f4efe6; --card:#fffcf7; --ink:#1c1814; --muted:#5f584e; --line:#e3d8c8; --gold:#a67c3d; }
  * { box-sizing: border-box; }
  body { margin: 0; background: var(--paper); color: var(--ink); font: 16px/1.5 Outfit, "Avenir Next", "Segoe UI", sans-serif; }
  header { background: var(--turf); color: #f6f1e7; }
  .wrap { max-width: 980px; margin: 0 auto; padding: 18px 20px 28px; }
  h1 { font: 600 1.7rem/1.1 Georgia, Palatino, serif; margin: 0; }
  .sub { margin: 4px 0 0; color: #d9cbb6; font-size: 0.92rem; }
  .card { background: var(--card); border: 1px solid var(--line); border-radius: 16px; padding: 18px 18px 8px; margin-top: 18px; }
  .kicker { margin: 0; color: var(--gold); font-size: 0.78rem; letter-spacing: 0.08em; text-transform: uppercase; }
  h2 { font: 560 1.45rem/1.2 Georgia, Palatino, serif; margin: 0.2rem 0 0.6rem; }
  .balls { display: flex; flex-wrap: wrap; gap: 8px; margin: 8px 0 12px; }
  .ball { width: 42px; height: 42px; border-radius: 50%; display: grid; place-items: center; background: #f3ecdf; color: #1c1814; font-weight: 650; border: 1px solid #ddd1c0; }
  .ball.extra { background: #f3e2c2; border-color: var(--gold); }
  label { display: block; font-size: 0.85rem; color: var(--muted); margin-bottom: 6px; }
  input { width: 100%; max-width: 360px; border: 1px solid var(--line); background: #fff; border-radius: 10px; padding: 10px 12px; font: inherit; }
  table { width: 100%; border-collapse: collapse; margin-top: 14px; }
  th, td { text-align: left; padding: 8px 6px; border-bottom: 1px solid var(--line); vertical-align: middle; }
  th { color: var(--muted); font-size: 0.78rem; letter-spacing: 0.04em; text-transform: uppercase; font-weight: 600; }
  .mini { display: inline-grid; place-items: center; width: 28px; height: 28px; margin-right: 4px; border-radius: 50%; background: #f3ecdf; font-size: 0.82rem; font-weight: 650; }
  .mini.extra { background: #f3e2c2; }
  .pager { display: flex; gap: 8px; align-items: center; margin: 12px 0 18px; }
  button { font: inherit; background: var(--turf); color: #f6f1e7; border: 0; border-radius: 999px; padding: 8px 14px; cursor: pointer; }
  button:disabled { opacity: 0.4; cursor: default; }
  .note { color: var(--muted); font-size: 0.92rem; }
  a { color: var(--turf); }
</style>
</head>
<body>
<header><div class="wrap"><h1>Draw Desk</h1><p class="sub">Singapore TOTO, 6 out of 49. This file is the record on GitHub main.</p></div></header>
<main class="wrap">
  <section class="card" id="latest"></section>
  <section class="card">
    <label for="q">Find a draw number, a date, or one of the six</label>
    <input id="q" type="search" placeholder="4242 or 16" autocomplete="off">
    <p class="note" id="count"></p>
    <table>
      <thead><tr><th>Draw</th><th>Date</th><th>Numbers</th><th>Group 1</th></tr></thead>
      <tbody id="rows"></tbody>
    </table>
    <div class="pager">
      <button type="button" id="prev">Previous</button>
      <span class="note" id="page"></span>
      <button type="button" id="next">Next</button>
    </div>
    <p class="note">Updated through the draw named above. This file changes when a new copy is committed to main. It does not refresh on its own. Weighting past results does not change the odds. This page is not Singapore Pools and it does not sell tickets. The full desk is at <a href="https://draw-desk.apps.grok.bot">draw-desk.apps.grok.bot</a>.</p>
  </section>
</main>
<script id="data" type="application/json">__DATA__</script>
<script>
const draws = JSON.parse(document.getElementById("data").textContent);
const PAGE = 25;
const money = new Intl.NumberFormat("en-SG", { style: "currency", currency: "SGD", maximumFractionDigits: 0 });
const when = new Intl.DateTimeFormat("en-SG", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
let query = "";
let page = 0;
function balls(numbers, additional, mini) {
  const cls = mini ? "mini" : "ball";
  return numbers.map((n) => `<span class="${cls}">${n}</span>`).join("") + `<span class="${cls} extra">${additional}</span>`;
}
function filtered() {
  const needle = query.trim();
  if (!needle) return draws;
  return draws.filter((draw) => String(draw.draw).includes(needle) || draw.date.includes(needle) || draw.numbers.some((n) => String(n) === needle));
}
function renderLatest() {
  const draw = draws[0];
  document.getElementById("latest").innerHTML = `<p class="kicker">Latest TOTO · draw ${draw.draw}</p><h2>${when.format(new Date(draw.date + "T00:00:00Z"))}</h2><div class="balls">${balls(draw.numbers, draw.additional, false)}</div><p>Group 1 ${money.format(draw.jackpot)}. Gold is the additional number. ${draws.length.toLocaleString("en-SG")} draws, from draw ${draws[draws.length - 1].draw} on ${when.format(new Date(draws[draws.length - 1].date + "T00:00:00Z"))}.</p>`;
}
function render() {
  const rows = filtered();
  const pages = Math.max(1, Math.ceil(rows.length / PAGE));
  page = Math.min(page, pages - 1);
  const slice = rows.slice(page * PAGE, page * PAGE + PAGE);
  document.getElementById("rows").innerHTML = slice.map((draw) => `<tr><td>${draw.draw}</td><td>${when.format(new Date(draw.date + "T00:00:00Z"))}</td><td>${balls(draw.numbers, draw.additional, true)}</td><td>${money.format(draw.jackpot)}</td></tr>`).join("");
  document.getElementById("count").textContent = `${rows.length.toLocaleString("en-SG")} draws`;
  document.getElementById("page").textContent = `Page ${page + 1} of ${pages}`;
  document.getElementById("prev").disabled = page === 0;
  document.getElementById("next").disabled = page >= pages - 1;
}
document.getElementById("q").addEventListener("input", (event) => { query = event.target.value; page = 0; render(); });
document.getElementById("prev").addEventListener("click", () => { page -= 1; render(); });
document.getElementById("next").addEventListener("click", () => { page += 1; render(); });
renderLatest();
render();
</script>
</body>
</html>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Write the single-file TOTO record page.")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    raw = json.loads(SOURCE.read_text(encoding="utf-8"))
    meta = json.loads(META.read_text(encoding="utf-8"))["toto"]
    rows = [
        {"draw": item[0], "date": item[1], "numbers": item[2], "additional": item[3], "jackpot": item[4]}
        for item in reversed(raw)
    ]
    if rows[0]["draw"] != meta["toDraw"] or rows[-1]["draw"] != meta["fromDraw"]:
        raise SystemExit("page bounds do not match the TOTO archive")
    payload = json.dumps(rows, separators=(",", ":"))
    if "</script>" in payload:
        raise SystemExit("draw data cannot be embedded safely")
    args.out.write_text(PAGE.replace("__DATA__", payload), encoding="utf-8")
    print(f"Wrote {args.out} with {len(rows)} draws, latest {rows[0]['draw']}")


if __name__ == "__main__":
    main()
