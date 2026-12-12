import { useEffect, useMemo, useState } from "react";
import { BallRow } from "../components/Balls";
import { GROUP_LABELS, frequencyReport } from "../lib/engine";
import { digits, formatDate, sgd, weekday } from "../lib/format";
import type { Archive } from "../lib/load";
import type { TotoDraw } from "../lib/types";

const PAGE = 20;

export function Record({ archive }: { archive: Archive }) {
  const report = useMemo(() => frequencyReport(archive.toto), [archive.toto]);
  const [query, setQuery] = useState("");
  const [page, setPage] = useState(0);
  const filtered = useMemo(() => {
    const needle = query.trim();
    const rows = [...archive.toto].reverse();
    if (!needle) return rows;
    return rows.filter((draw) => matches(draw, needle));
  }, [archive.toto, query]);
  useEffect(() => setPage(0), [query]);
  const pages = Math.max(1, Math.ceil(filtered.length / PAGE));
  const safePage = Math.min(page, pages - 1);
  const visible = filtered.slice(safePage * PAGE, safePage * PAGE + PAGE);
  const highlight = /^\d{1,2}$/.test(query.trim()) ? Number(query.trim()) : undefined;
  const latest = archive.toto[archive.toto.length - 1];
  const low = Math.round(report.mean - 2 * report.sd);
  const high = Math.round(report.mean + 2 * report.sd);

  return (
    <section className="stack">
      <article className="panel hero">
        <p className="kicker">Latest TOTO · draw {latest.draw}</p>
        <h2>
          {weekday(latest.date)} {formatDate(latest.date)}
        </h2>
        <BallRow numbers={latest.numbers} additional={latest.additional} size="lg" />
        <p className="lede">
          Group 1 {sgd(latest.jackpot)}
          {latest.winners[0] > 0 ? `, won by ${digits(latest.winners[0])}` : latest.cascade ? ", cascaded" : ", not won"}. The
          gold ball is the additional number. This archive is every 6-out-of-49 draw from {formatDate(archive.toto[0].date)}{" "}
          (draw {archive.toto[0].draw}) through this one. Draws before October 2014 used 45 numbers, so they are a different game
          and are not mixed in.
        </p>
      </article>
      <DataAudit archive={archive} />
      <div className="statrow">
        <Stat label="Draws" value={digits(archive.toto.length)} />
        <Stat label="Expected hits" value={report.mean.toFixed(0)} detail="6/49 of the draws" />
        <Stat label="Usual band" value={`${low}–${high}`} detail="mean ± 2 sd" />
        <Stat label="Outside the band" value={String(report.outside)} detail="of 49 numbers" />
        <Stat label="Most seen" value={String(report.maxN)} detail={`${report.max} hits`} />
        <Stat label="Longest wait" value={String(report.longestN)} detail={`${report.longestGap} draws`} />
      </div>
      <article className="panel">
        <h2>How often each number was one of the six</h2>
        <p className="hint">
          A fair draw puts every number near {report.mean.toFixed(0)} hits. The usual band is {low}–{high}. Cells with a gold
          edge are outside it. Click a number to list its draws.
        </p>
        <div className="heat">
          {report.freq.slice(1).map((count, index) => {
            const n = index + 1;
            const t = Math.min(1, Math.max(0, (count - (report.mean - 2 * report.sd)) / (4 * report.sd)));
            const outside = Math.abs(count - report.mean) > 2 * report.sd;
            return (
              <button
                key={n}
                type="button"
                className={`heatcell ${outside ? "is-out" : ""} ${query === String(n) ? "on" : ""}`}
                style={{
                  background: `color-mix(in srgb, var(--seal) ${Math.round(t * 78)}%, white)`,
                  color: t > 0.62 ? "white" : "var(--ink)",
                }}
                onClick={() => setQuery(query === String(n) ? "" : String(n))}
              >
                <b>{n}</b>
                <span>{count}</span>
              </button>
            );
          })}
        </div>
      </article>
      <article className="panel">
        <div className="panel-bar">
          <h2>Draw record</h2>
          <label className="search">
            <span className="sr">Search draws</span>
            <input
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Number, draw, or date"
              inputMode="numeric"
            />
          </label>
        </div>
        <p className="hint">
          {digits(filtered.length)} draw{filtered.length === 1 ? "" : "s"}
          {highlight && highlight >= 1 && highlight <= 49
            ? `. ${highlight} was also the additional number ${report.additional[highlight]} times.`
            : ""}
        </p>
        <div className="table-wrap">
          <table className="draws">
            <thead>
              <tr>
                <th>Draw</th>
                <th>Date</th>
                <th>Winning numbers</th>
                <th>Group 1</th>
              </tr>
            </thead>
            <tbody>
              {visible.map((draw) => (
                <tr key={draw.draw}>
                  <td>{draw.draw}</td>
                  <td>
                    {weekday(draw.date)} {formatDate(draw.date)}
                    {draw.cascade ? <em className="tag">Cascade</em> : null}
                  </td>
                  <td>
                    <BallRow numbers={draw.numbers} additional={draw.additional} size="sm" hit={highlight} />
                  </td>
                  <td>
                    <details>
                      <summary>
                        {sgd(draw.jackpot)}
                        <span>{draw.winners[0] > 0 ? `${digits(draw.winners[0])} won` : "not won"}</span>
                      </summary>
                      <ul className="prize-list">
                        {GROUP_LABELS.slice(1).map((label, index) => (
                          <li key={label}>
                            <span>{label}</span>
                            <span>
                              {index < 4 && draw.winners[index] > 0 ? `${sgd(draw.shares[index])} · ` : ""}
                              {index >= 4 ? `${sgd([50, 25, 10][index - 4])} · ` : ""}
                              {digits(draw.winners[index])} winning
                            </span>
                          </li>
                        ))}
                      </ul>
                    </details>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="pager">
          <button type="button" className="btn" disabled={safePage === 0} onClick={() => setPage(safePage - 1)}>
            Newer
          </button>
          <span>
            Page {safePage + 1} of {pages}
          </span>
          <button type="button" className="btn" disabled={safePage >= pages - 1} onClick={() => setPage(safePage + 1)}>
            Older
          </button>
        </div>
      </article>
    </section>
  );
}

function DataAudit({ archive }: { archive: Archive }) {
  const { audit } = archive;
  return (
    <article className="panel">
      <p className="kicker">Phase 1 · data check</p>
      <h2>One TOTO database, split by format</h2>
      <div className="statrow">
        {audit.formats.map((item) => (
          <Stat key={item.format} label={item.format} value={digits(item.draws)} detail={item.draws ? `draws ${item.fromDraw}–${item.toDraw}` : "no file yet"} />
        ))}
        <Stat label="Errors" value={String(audit.errorCount)} detail={`${audit.issueCount} quality notes`} />
      </div>
      <p className="hint">{audit.icloud} 4D results are not in this database. A later official file can be added with <code>python3 -m research.import_csv</code> and is checked before it is stored.</p>
    </article>
  );
}

function Stat({ label, value, detail }: { label: string; value: string; detail?: string }) {
  return (
    <div className="stat">
      <span>{label}</span>
      <strong>{value}</strong>
      {detail ? <em>{detail}</em> : null}
    </div>
  );
}

function matches(draw: TotoDraw, needle: string): boolean {
  if (/^\d{1,2}$/.test(needle)) {
    const n = Number(needle);
    if (n >= 1 && n <= 49) return draw.numbers.includes(n) || draw.additional === n || draw.draw === n;
  }
  return String(draw.draw).includes(needle) || draw.date.includes(needle);
}
