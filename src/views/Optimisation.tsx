import type { Archive } from "../lib/load";

export function Optimisation({ archive }: { archive: Archive }) {
  const study = archive.optimisation;
  const flat = study.models[0]?.flatLogLoss ?? 0;

  return (
    <article className="panel">
      <p className="kicker">Optimisation · primary metric is log loss</p>
      <h2>Hidden Markov, change point, ensemble</h2>
      <p className={study.independentAdvantage ? "verdict" : "verdict bad"}>{study.conclusion}</p>
      <p className="hint">
        {study.primaryMetricNote} A configuration had to beat a flat 6/49 by {study.rules.minimumLogLossGain.toFixed(4)} on
        walk-forward log loss, and its fit-window loss could not be more than {study.rules.maximumOverfitGap.toFixed(3)} better
        than that walk-forward loss. Settings were chosen on earlier draws only. Draws {study.reserved.fromDraw}–{study.reserved.toDraw} were not scored.
      </p>
      <div className="table-wrap">
        <table className="rules">
          <thead>
            <tr>
              <th>Model</th>
              <th>Status</th>
              <th>Walk-forward log loss</th>
              <th>Flat 6/49</th>
              <th>Fit-window log loss</th>
              <th>Published screen</th>
            </tr>
          </thead>
          <tbody>
            {study.models.map((model) => {
              const benchmark = study.benchmarks.find((row) => row.name === model.name);
              return (
                <tr key={model.name}>
                  <td>{model.name}</td>
                  <td>{model.status}</td>
                  <td>{model.walkForwardLogLoss.toFixed(5)}</td>
                  <td>{model.flatLogLoss.toFixed(5)}</td>
                  <td>{model.inSampleLogLoss.toFixed(5)}</td>
                  <td>{benchmark ? `${benchmark.publishedMatches.toFixed(3)} matches, loss ${benchmark.publishedLogLoss.toFixed(4)}` : "—"}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      {study.benchmarks
        .filter((row) => row.recomputed)
        .map((row) => (
          <p key={row.name} className="hint">
            The original {row.name} screen, already published, has a 95% interval of {row.recomputed!.ci95[0].toFixed(2)}–{row.recomputed!.ci95[1].toFixed(2)} around {row.recomputed!.matches.toFixed(3)} matches. Its Brier score is {row.recomputed!.brier.toFixed(4)}. Log loss {row.recomputed!.logLoss.toFixed(4)} is worse than the flat rate near {flat.toFixed(4)}.
          </p>
        ))}
      {study.models.map((model) => (
        <p key={model.name} className="hint">
          <strong>{model.name}.</strong> {model.reason} Settings: {formatParameters(model.parameters)}.{" "}
          {model.screen ? `One screening score was taken: ${model.screen.matches.toFixed(3)} matches, log loss ${model.screen.logLoss.toFixed(4)}.` : "The screening window was not scored."}
        </p>
      ))}
      <h3>Does a frequency shift stay put?</h3>
      <p className="hint">
        On the draws before the screen, {study.changePointSensitivity.filter((row) => row.shiftUsed).length === study.changePointSensitivity.length ? "every split detects a shift" : `${study.changePointSensitivity.filter((row) => row.shiftUsed).length} of ${study.changePointSensitivity.length} splits detect a shift`}. That is a description of the past.
        The change-point ticket built from it still had a worse walk-forward log loss ({study.models.find((model) => model.name === "Change point")?.walkForwardLogLoss.toFixed(5)}) than the flat rate ({flat.toFixed(5)}).
      </p>
      <div className="table-wrap">
        <table className="rules">
          <thead>
            <tr>
              <th>Split</th>
              <th>p-value</th>
              <th>Shift used</th>
            </tr>
          </thead>
          <tbody>
            {study.changePointSensitivity.map((row) => (
              <tr key={row.fraction}>
                <td>{Math.round(row.fraction * 100)}%</td>
                <td>{row.pValue < 0.001 ? row.pValue.toExponential(1) : row.pValue.toFixed(3)}</td>
                <td>{row.shiftUsed ? "Yes" : "No"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <h3>Hidden Markov stability</h3>
      <p className="hint">Three chronological blocks for the least-bad hidden Markov settings. The last block was not used to choose them.</p>
      <div className="table-wrap">
        <table className="rules">
          <thead>
            <tr>
              <th>Draws</th>
              <th>Log loss</th>
              <th>Matches</th>
              <th>95% interval</th>
              <th>Used to choose</th>
            </tr>
          </thead>
          <tbody>
            {study.stability.map((row) => (
              <tr key={row.fromDraw}>
                <td>
                  {row.fromDraw}–{row.toDraw}
                </td>
                <td>{row.logLoss.toFixed(5)}</td>
                <td>{row.matches.toFixed(3)}</td>
                <td>
                  {row.ci95[0].toFixed(2)}–{row.ci95[1].toFixed(2)}
                </td>
                <td>{row.usedForSelection ? "Yes" : "No"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="hint">
        Before forcing the 49 probabilities to sum to six, the original hidden Markov margins missed that total by{" "}
        {study.sumToSix.meanAbsoluteErrorBefore.toFixed(3)} on average. After the projection the miss is{" "}
        {study.sumToSix.meanAbsoluteErrorAfter.toExponential(1)}.{" "}
        {study.calibration.applied ? study.calibration.note : "Probability calibration was not fit, because no configuration was accepted."}
      </p>
      <h3>Forecasts recorded before the next draw</h3>
      <p className="hint">
        After draw {study.forecast.recordedAfterDraw}. {study.forecast.note}
      </p>
      {study.forecast.rows.map((row) => (
        <p key={row.name} className="hint">
          <strong>{row.name}.</strong> {row.numbers ? `${row.numbers.join(", ")}.` : ""} {row.note}
        </p>
      ))}
    </article>
  );
}

function formatParameters(parameters: Record<string, number | string | number[]>): string {
  return Object.entries(parameters)
    .map(([key, value]) => {
      if (Array.isArray(value)) {
        return `${key} ${value.map((item) => Number(item).toFixed(2)).join(", ")}`;
      }
      if (typeof value === "number") {
        return `${key} ${Number.isInteger(value) ? String(value) : value.toFixed(2)}`;
      }
      return `${key} ${value}`;
    })
    .join("; ");
}
