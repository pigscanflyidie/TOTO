import { formatDate } from "../lib/format";
import type { Archive } from "../lib/load";
import { Leaderboard } from "./Leaderboard";
import { Optimisation } from "./Optimisation";

const MODEL: Record<string, string> = {
  randomForest: "Random Forest",
  xgboost: "XGBoost",
};

export function Findings({ archive }: { archive: Archive }) {
  const study = archive.investigation;
  const spectrum = study.patterns.strongestSpectrum;
  const forestAblation = study.limitations.ablation.filter((row) => row.model === "randomForest");

  return (
    <>
      <Optimisation archive={archive} />
      <Leaderboard archive={archive} />
      <article className="panel">
        <p className="kicker">This round</p>
        <h2>What changed, and what did not</h2>
        <p className={study.advantageFound ? "verdict" : "verdict bad"}>{study.conclusion}</p>
        <div className="table-wrap">
          <table className="rules">
            <thead>
              <tr>
                <th></th>
                <th>Before</th>
                <th>Now</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td>Generate</td>
                <td>{study.comparison.existingDefault}</td>
                <td>{study.comparison.updatedDefault}</td>
              </tr>
              <tr>
                <td>Random Forest, reserved test</td>
                <td>{study.comparison.randomForestTest.toFixed(3)}</td>
                <td>{study.comparison.randomForestTest.toFixed(3)}</td>
              </tr>
              <tr>
                <td>XGBoost, reserved test</td>
                <td>{study.comparison.xgboostTest.toFixed(3)}</td>
                <td>{study.comparison.xgboostTest.toFixed(3)}</td>
              </tr>
              <tr>
                <td>Ensemble, reserved test</td>
                <td>{study.comparison.ensembleTest.toFixed(3)}</td>
                <td>{study.comparison.ensembleTest.toFixed(3)}</td>
              </tr>
              <tr>
                <td>Uniform six</td>
                <td>{study.comparison.uniform.toFixed(3)}</td>
                <td>{study.comparison.uniform.toFixed(3)}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p className="hint">
          Draws {study.reserved.fromDraw}–{study.reserved.toDraw} ({formatDate(study.reserved.fromDate)} to{" "}
          {formatDate(study.reserved.toDate)}) stay reserved. {study.reserved.note}
        </p>
      </article>

      <article className="panel">
        <h2>Do the patterns beat a fair shuffle?</h2>
        <p className="hint">
          Eight tests were named before looking at their p-values. The adjusted column is Benjamini-Hochberg across those
          eight. A test counts only if that adjusted value is under 0.05. {study.patterns.note}
        </p>
        <div className="table-wrap">
          <table className="rules">
            <thead>
              <tr>
                <th>Test</th>
                <th>Raw p</th>
                <th>Adjusted p</th>
                <th>Survives</th>
              </tr>
            </thead>
            <tbody>
              {study.patterns.family.map((item) => (
                <tr key={item.name}>
                  <td>{item.name}</td>
                  <td>{formatP(item.rawP)}</td>
                  <td>{formatP(item.adjustedP)}</td>
                  <td>{item.survives ? "Yes" : "No"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="hint">
          The surviving peak is number {spectrum.number}, one cycle every {spectrum.periodDraws?.toFixed(0)} draws, holding{" "}
          {(spectrum.share * 100).toFixed(1)}% of that number’s spectral power. Number {spectrum.number} was drawn on{" "}
          {spectrum.mondayHits} and {spectrum.thursdayHits}.
          Frequency entropy is {study.patterns.entropyBits.toFixed(3)} bits against {study.patterns.uniformEntropyBits.toFixed(3)}{" "}
          for a flat distribution. The number-frequency chi-square is {study.patterns.frequencyChiSquare.statistic.toFixed(1)}{" "}
          (Monte Carlo p {formatP(study.patterns.frequencyChiSquare.monteCarloP)}).
        </p>
        <h3>Most repeated pairs and triplets</h3>
        <p className="hint">
          A pair is expected {study.patterns.pairExpected.toFixed(1)} times. A triplet is expected {study.patterns.tripletExpected.toFixed(2)}{" "}
          times. The corrected p-values use a Bonferroni factor of 1,176 pairs or 18,424 triplets.
        </p>
        <div className="table-wrap">
          <table className="rules">
            <thead>
              <tr>
                <th>Numbers</th>
                <th>Count</th>
                <th>Raw p</th>
                <th>Corrected p</th>
              </tr>
            </thead>
            <tbody>
              {study.patterns.pairs.map((row) => (
                <tr key={row.numbers.join("-")}>
                  <td>{row.numbers.join(", ")}</td>
                  <td>{row.count}</td>
                  <td>{formatP(row.rawP)}</td>
                  <td>{formatP(row.bonferroniP)}</td>
                </tr>
              ))}
              {study.patterns.triplets.map((row) => (
                <tr key={`t-${row.numbers.join("-")}`}>
                  <td>{row.numbers.join(", ")}</td>
                  <td>{row.count}</td>
                  <td>{formatP(row.rawP)}</td>
                  <td>{formatP(row.bonferroniP)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </article>

      <article className="panel">
        <h2>Where the models fall short</h2>
        <p className="hint">
          Ensemble matches were {study.limitations.trainMatches.toFixed(3)} in training, {study.limitations.validationMatches.toFixed(3)}{" "}
          in validation, and {study.limitations.testMatches.toFixed(3)} on the reserved test. The training figure is the one that
          does not travel. A flat 6/49 score has validation log loss {study.limitations.constantValidationLogLoss.toFixed(4)}.
          The validation standard error of a match rate is {study.limitations.matchStandardError.toFixed(3)}. Leakage check{" "}
          {study.limitations.leakageCheckPassed ? "passed" : "failed"}: features for a draw stay the same when later draws are
          replaced. {study.limitations.note}
        </p>
        <h3>Dropping one feature</h3>
        <div className="table-wrap">
          <table className="rules">
            <thead>
              <tr>
                <th>Random Forest</th>
                <th>Validation log loss</th>
                <th>Change</th>
                <th>Validation matches</th>
              </tr>
            </thead>
            <tbody>
              {forestAblation.map((row) => (
                <tr key={row.feature}>
                  <td>{row.feature}</td>
                  <td>{row.validationLogLoss.toFixed(4)}</td>
                  <td>{row.deltaLogLoss.toFixed(5)}</td>
                  <td>{row.validationMatches.toFixed(3)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <h3>Training window and tree depth</h3>
        <div className="table-wrap">
          <table className="rules">
            <thead>
              <tr>
                <th>Model</th>
                <th>Setting</th>
                <th>Validation log loss</th>
                <th>Validation matches</th>
              </tr>
            </thead>
            <tbody>
              {study.limitations.windows.map((row) => (
                <tr key={`${row.model}-w-${row.trainingDraws}`}>
                  <td>{MODEL[row.model] ?? row.model}</td>
                  <td>{row.trainingDraws} training draws</td>
                  <td>{row.validationLogLoss.toFixed(4)}</td>
                  <td>{row.validationMatches.toFixed(3)}</td>
                </tr>
              ))}
              {study.limitations.complexity.map((row) => (
                <tr key={`${row.model}-d-${row.depth}`}>
                  <td>{MODEL[row.model] ?? row.model}</td>
                  <td>depth {row.depth}</td>
                  <td>{row.validationLogLoss.toFixed(4)}</td>
                  <td>{row.validationMatches.toFixed(3)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <h3>Stability before the reserved draws</h3>
        <div className="table-wrap">
          <table className="rules">
            <thead>
              <tr>
                <th>Draws</th>
                <th>Mean matches</th>
                <th>Log loss</th>
              </tr>
            </thead>
            <tbody>
              {study.limitations.stability.map((row) => (
                <tr key={row.fromDraw}>
                  <td>
                    {row.fromDraw}–{row.toDraw}
                  </td>
                  <td>{row.meanMatches.toFixed(3)}</td>
                  <td>{row.logLoss.toFixed(4)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <h3>Validation calibration</h3>
        <p className="hint">Equal groups of Random Forest scores on the validation draws, low to high. A useful score would rise with the hit rate.</p>
        <div className="table-wrap">
          <table className="rules">
            <thead>
              <tr>
                <th>Mean score</th>
                <th>Observed hit rate</th>
                <th>Count</th>
              </tr>
            </thead>
            <tbody>
              {study.limitations.calibration.map((row) => (
                <tr key={row.meanScore}>
                  <td>{row.meanScore.toFixed(3)}</td>
                  <td>{row.observedRate.toFixed(3)}</td>
                  <td>{row.count.toLocaleString("en-SG")}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </article>
    </>
  );
}

function formatP(value: number): string {
  if (value < 0.001) return value.toFixed(5);
  return value.toFixed(3);
}
