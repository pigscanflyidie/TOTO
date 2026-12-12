import { useMemo, useState } from "react";
import { DigitRow } from "../components/Balls";
import { digitWeights, indexFourD, payout } from "../lib/engine";
import { digits, formatDate, sgd, weekday } from "../lib/format";
import type { Archive } from "../lib/load";
import type { PrizeHit } from "../lib/types";

const HIT_LABEL: Record<PrizeHit, string> = {
  first: "1st",
  second: "2nd",
  third: "3rd",
  starter: "starter",
  consolation: "consolation",
};

export function FourD({ archive }: { archive: Archive }) {
  const index = useMemo(() => indexFourD(archive.fourd), [archive.fourd]);
  const weights = useMemo(() => digitWeights(archive.fourd, 0, 1e9), [archive.fourd]);
  const [query, setQuery] = useState("");
  const latest = archive.fourd[archive.fourd.length - 1];
  const number = query.replace(/\D/g, "").slice(0, 4);
  const padded = number.length === 4 ? number : "";
  const hits = padded ? [...(index.get(padded) ?? [])].reverse() : [];
  const ranked = useMemo(() => {
    const rows = [...index.entries()].map(([num, list]) => ({
      num,
      draws: list.length,
      firsts: list.filter((hit) => hit.hits.includes("first")).length,
    }));
    return {
      any: [...rows].sort((a, b) => b.draws - a.draws || b.firsts - a.firsts).slice(0, 8),
      first: [...rows].sort((a, b) => b.firsts - a.firsts || b.draws - a.draws).slice(0, 8),
    };
  }, [index]);
  const maxDigit = Math.max(...weights.flat());

  return (
    <section className="stack">
      <article className="panel hero">
        <p className="kicker">Latest 4D · draw {latest.draw}</p>
        <h2>
          {weekday(latest.date)} {formatDate(latest.date)}
        </h2>
        <div className="poster">
          <PrizeLine label="1st" value={latest.first} tone="turf" />
          <PrizeLine label="2nd" value={latest.second} tone="gold" />
          <PrizeLine label="3rd" value={latest.third} tone="ink" />
        </div>
        <div className="chip-block">
          <h3>Starters</h3>
          <div className="chips">
            {latest.starters.map((num, index) => (
              <button key={`${num}-${index}`} type="button" className="chip" onClick={() => setQuery(num)}>
                {num}
              </button>
            ))}
          </div>
          <h3>Consolation</h3>
          <div className="chips">
            {latest.consolations.map((num, index) => (
              <button key={`${num}-${index}`} type="button" className="chip" onClick={() => setQuery(num)}>
                {num}
              </button>
            ))}
          </div>
        </div>
        <p className="lede">
          {digits(archive.fourd.length)} draws, from {formatDate(archive.fourd[0].date)} (draw 1) through this one. Current rules
          draw 10 starters and 10 consolations. A few early draws published a different starter count, and those lists are kept
          as published.
        </p>
      </article>
      <article className="panel">
        <div className="panel-bar">
          <h2>Has this number won?</h2>
          <label className="search">
            <span className="sr">4D number</span>
            <input
              value={number}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="0000–9999"
              inputMode="numeric"
              maxLength={4}
            />
          </label>
        </div>
        {padded === "" ? (
          <p className="hint">Enter four digits. 0838 is not the same number as 838.</p>
        ) : hits.length === 0 ? (
          <p className="empty">
            {padded} has no prize in {digits(archive.fourd.length)} draws.
          </p>
        ) : (
          <>
            <p className="lede">
              {padded} won a prize in {digits(hits.length)} draw{hits.length === 1 ? "" : "s"}.
            </p>
            <ul className="hit-list">
              {hits.map((hit) => (
                <li key={hit.draw.draw}>
                  <span>
                    {weekday(hit.draw.date)} {formatDate(hit.draw.date)} · draw {hit.draw.draw}
                  </span>
                  <span>{hit.hits.map((item) => HIT_LABEL[item]).join(" + ")}</span>
                  <span>Big {sgd(payout(hit.hits, "big"))}</span>
                </li>
              ))}
            </ul>
          </>
        )}
      </article>
      <div className="split tight">
        <article className="panel">
          <h2>Digits by place, all prizes</h2>
          <p className="hint">Each column is one place, thousands to ones. Darker means that digit showed up more often.</p>
          <div className="digit-heat">
            {["Thou", "Hund", "Tens", "Ones"].map((label, pos) => (
              <div key={label}>
                <h3>{label}</h3>
                {weights[pos].map((weight, digit) => (
                  <div key={digit} className="digit-bar">
                    <span>{digit}</span>
                    <span className="bar">
                      <span style={{ width: `${(weight / maxDigit) * 100}%` }} />
                    </span>
                  </div>
                ))}
              </div>
            ))}
          </div>
        </article>
        <article className="panel">
          <h2>Numbers that keep appearing</h2>
          <h3>Any prize</h3>
          <ol className="rank">
            {ranked.any.map((row) => (
              <li key={row.num}>
                <button type="button" onClick={() => setQuery(row.num)}>
                  {row.num}
                </button>
                <span>{row.draws} draws</span>
              </li>
            ))}
          </ol>
          <h3>First prize</h3>
          <ol className="rank">
            {ranked.first.map((row) => (
              <li key={`first-${row.num}`}>
                <button type="button" onClick={() => setQuery(row.num)}>
                  {row.num}
                </button>
                <span>{row.firsts} first prizes</span>
              </li>
            ))}
          </ol>
        </article>
      </div>
    </section>
  );
}

function PrizeLine({ label, value, tone }: { label: string; value: string; tone: "turf" | "gold" | "ink" }) {
  return (
    <div className="prize-line">
      <span className="prize-label">{label}</span>
      <DigitRow value={value} tone={tone} />
    </div>
  );
}
