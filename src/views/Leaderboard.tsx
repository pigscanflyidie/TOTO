import type { Archive } from "../lib/load";
import type { LeaderRow } from "../lib/types";

export function Leaderboard({ archive }: { archive: Archive }) {
  const board = archive.leaderboard;
  const benchmarks = board.rows.filter((row) => row.role === "benchmark");
  const experiments = board.rows
    .filter((row) => row.role === "experiment")
    .slice()
    .sort((left, right) => (left.adjustedP ?? 1) - (right.adjustedP ?? 1));

  return (
    <article className="panel">
      <p className="kicker">Experiment screen · draws {board.screening.fromDraw}–{board.screening.toDraw}</p>
      <h2>Leaderboard</h2>
      <p className={board.anySurvives ? "verdict" : "verdict bad"}>{board.conclusion}</p>
      <p className="hint">
        A uniform six averages {board.baseline.toFixed(3)}. On this window the standard error is {board.standardError.toFixed(3)}, so a
        gap of a few hundredths is noise. Adjusted p-values correct for the ten experiments together.{" "}
        {board.screening.note} {board.reserved.note}
      </p>
      <div className="table-wrap">
        <table className="rules">
          <thead>
            <tr>
              <th>Model</th>
              <th>Screening</th>
              <th>95% interval</th>
              <th>Adjusted p</th>
              <th>Earlier</th>
              <th>Locked test</th>
            </tr>
          </thead>
          <tbody>
            {benchmarks.map((row) => (
              <Row key={row.name} row={row} />
            ))}
            {experiments.map((row) => (
              <Row key={row.name} row={row} />
            ))}
          </tbody>
        </table>
      </div>
      <p className="hint">
        The earlier column is the fit window. Where it is far above the screening column, the fit did not travel. Experiments are
        ordered by adjusted p-value. The three benchmark rows keep the scores already published, including the locked test.
      </p>
      {experiments.map((row) => (
        <p key={row.name} className="hint">
          <strong>{row.name}.</strong> {row.hypothesis} {row.detail}
        </p>
      ))}
    </article>
  );
}

function Row({ row }: { row: LeaderRow }) {
  return (
    <tr>
      <td>{row.name}</td>
      <td>{row.screeningMatches.toFixed(3)}</td>
      <td>
        {row.ci95[0].toFixed(2)}–{row.ci95[1].toFixed(2)}
      </td>
      <td>{row.adjustedP == null ? "—" : formatP(row.adjustedP)}</td>
      <td>{row.earlierMatches.toFixed(3)}</td>
      <td>{row.lockedTest == null ? "Locked" : row.lockedTest.toFixed(3)}</td>
    </tr>
  );
}

function formatP(value: number): string {
  if (value < 0.001) return value.toFixed(5);
  return value.toFixed(3);
}
