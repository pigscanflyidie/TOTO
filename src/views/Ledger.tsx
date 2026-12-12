import { useMemo } from "react";
import { EXPECTED_MATCHES, GROUP_WAYS, TICKETS, walkForward4d, walkForwardToto } from "../lib/engine";
import { digits } from "../lib/format";
import type { Archive } from "../lib/load";

export function Ledger({ archive }: { archive: Archive }) {
  const toto = useMemo(() => walkForwardToto(archive.toto), [archive.toto]);
  const fourd = useMemo(() => walkForward4d(archive.fourd), [archive.fourd]);
  const anyRate = GROUP_WAYS.slice(1).reduce((sum, ways) => sum + ways, 0) / TICKETS;
  const group7 = GROUP_WAYS[7] / TICKETS;

  return (
    <section className="stack">
      <article className="panel hero">
        <p className="kicker">Measured learning</p>
        <h2>The record is asked to predict the next draw, then scored</h2>
        <p className="lede">
          For each TOTO draw after a 250-draw warmup, the desk forgets the future, picks the six highest weights, and only then
          looks at the result. A uniform ticket matches {EXPECTED_MATCHES.toFixed(2)} numbers on average and wins any prize about{" "}
          {digits(Math.round(anyRate * toto[0].tested))} times in {digits(toto[0].tested)} draws. Group 7 alone is about{" "}
          {digits(Math.round(group7 * toto[0].tested))} of those.
        </p>
      </article>
      <div className="report-grid">
        {toto.map((report) => (
          <article className="panel" key={report.id}>
            <h2>{report.label}</h2>
            <p className="hint">{report.detail}</p>
            <p className="figure">
              {report.meanMatches.toFixed(2)}
              <span>numbers matched, on average</span>
            </p>
            <dl className="compare">
              <div>
                <dt>Uniform average</dt>
                <dd>{EXPECTED_MATCHES.toFixed(2)}</dd>
              </div>
              <div>
                <dt>Any prize</dt>
                <dd>
                  {report.anyPrize} <em>vs {Math.round(anyRate * report.tested)} expected</em>
                </dd>
              </div>
              <div>
                <dt>Group 7</dt>
                <dd>
                  {report.groups[7]} <em>vs {Math.round(group7 * report.tested)} expected</em>
                </dd>
              </div>
              <div>
                <dt>Draws tested</dt>
                <dd>{digits(report.tested)}</dd>
              </div>
            </dl>
          </article>
        ))}
      </div>
      <article className="panel">
        <h2>4D digits, same test</h2>
        <p className="lede">
          A digit drawn uniformly matches the next first prize in 0.40 places on average. Exact four-digit hits expected in{" "}
          {digits(fourd.tested)} draws: about {(fourd.tested / 10000).toFixed(1)}.
        </p>
        <div className="statrow">
          <div className="stat">
            <span>Last 80 draws, all prizes</span>
            <strong>{fourd.trailingMean.toFixed(2)}</strong>
            <em>
              {fourd.trailingExact} exact · expected {fourd.expectedDigits.toFixed(2)}
            </em>
          </div>
          <div className="stat">
            <span>All past first prizes</span>
            <strong>{fourd.firstPrizeMean.toFixed(2)}</strong>
            <em>
              {fourd.firstPrizeExact} exact · {digits(fourd.tested)} draws tested
            </em>
          </div>
        </div>
        <p className="hint">
          A gap of about 0.05 numbers, on this many TOTO draws, is the noise of a uniform shuffle. The machine will still print a
          weighted board. The measurement is what that board is worth.
        </p>
      </article>
    </section>
  );
}
