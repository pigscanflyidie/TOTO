import { useMemo, useState } from "react";
import { BallRow } from "../components/Balls";
import { formatDate } from "../lib/format";
import type { Archive } from "../lib/load";
import type { FeatureShare } from "../lib/types";
import { Findings } from "./Findings";

const LABELS: Record<string, string> = {
  number: "Which number it is",
  rate_5: "Hit rate over the last 5 draws",
  rate_10: "Hit rate over the last 10 draws",
  rate_30: "Hit rate over the last 30 draws",
  rate_50: "Hit rate over the last 50 draws",
  rate_100: "Hit rate over the last 100 draws",
  rate_all: "Hit rate over all earlier draws",
  gap: "Draws since it last appeared",
};

const PAGE = 12;

export function Analytics({ archive }: { archive: Archive }) {
  const model = archive.model;
  const [page, setPage] = useState(0);
  const records = useMemo(() => [...model.records].reverse(), [model.records]);
  const pages = Math.max(1, Math.ceil(records.length / PAGE));
  const visible = records.slice(page * PAGE, page * PAGE + PAGE);
  const names = ["randomForest", "xgboost", "ensemble"] as const;

  return (
    <section className="stack">
      <article className="panel hero">
        <p className="kicker">Held-out test · draws {model.split.test.fromDraw}–{model.split.test.toDraw}</p>
        <h2>{model.primary.beatsRandom ? "The held-out test beat a random six" : "The models do not beat a random six"}</h2>
        <p className={model.primary.beatsRandom ? "verdict" : "verdict bad"}>{model.primary.sentence}</p>
        <p className="lede">{model.chosen.selection}</p>
      </article>
      <Findings archive={archive} />

      <div className="statrow">
        <Stat label="Ensemble on the test" value={model.primary.meanMatches.toFixed(3)} detail={`${model.primary.draws} draws`} />
        <Stat label="Random six" value={model.baseline.expectedMatches.toFixed(3)} detail="exact expectation" />
        <Stat label="One-sided p-value" value={model.primary.pBetterThanRandom.toFixed(3)} detail="normal approximation" />
        <Stat label="Walk-forward" value={model.walkForward.meanMatches.toFixed(3)} detail={model.walkForward.beatsRandom ? "beats random" : "does not beat random"} />
        <Stat label="Same run on noise" value={model.synthetic.testMeanMatches.toFixed(3)} detail="synthetic draws" />
        <Stat label="Forest weight" value={`${Math.round(model.chosen.randomForestWeight * 100)}%`} detail={`XGBoost ${Math.round(model.chosen.xgboostWeight * 100)}%`} />
      </div>

      <article className="panel">
        <h2>Train, validation, test</h2>
        <p className="hint">
          Training is draws {model.split.train.fromDraw}–{model.split.train.toDraw} ({formatDate(model.split.train.fromDate)} to{" "}
          {formatDate(model.split.train.toDate)}). Validation is {model.split.validation.fromDraw}–{model.split.validation.toDraw}.
          The test starts at {model.split.test.fromDraw} and was not used to pick a depth or a weight. A higher training score
          than the test score is overfitting. Log loss for a flat {((6 / 49) * 100).toFixed(1)}% guess on the test is{" "}
          {model.baseline.logLoss.toFixed(4)}.
        </p>
        <div className="table-wrap">
          <table className="rules">
            <thead>
              <tr>
                <th>Model</th>
                <th>Train matches</th>
                <th>Validation matches</th>
                <th>Test matches</th>
                <th>Test log loss</th>
              </tr>
            </thead>
            <tbody>
              {names.map((name) => (
                <tr key={name}>
                  <td>{title(name)}</td>
                  <td>{model.holdout.train[name].meanMatches.toFixed(3)}</td>
                  <td>{model.holdout.validation[name].meanMatches.toFixed(3)}</td>
                  <td>{model.holdout.test[name].meanMatches.toFixed(3)}</td>
                  <td>{model.holdout.test[name].logLoss.toFixed(4)}</td>
                </tr>
              ))}
              <tr>
                <td>Uniform random</td>
                <td>{model.baseline.expectedMatches.toFixed(3)}</td>
                <td>{model.baseline.expectedMatches.toFixed(3)}</td>
                <td>{model.baseline.expectedMatches.toFixed(3)}</td>
                <td>{model.baseline.logLoss.toFixed(4)}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p className="hint">
          Test 95% interval for the ensemble mean: {model.primary.ci95[0].toFixed(3)} to {model.primary.ci95[1].toFixed(3)}.
          Random Forest used depth {model.chosen.randomForestDepth} and XGBoost used depth {model.chosen.xgboostDepth}, with{" "}
          {model.chosen.trees} trees each. scikit-learn {model.libraries.scikitLearn}, XGBoost {model.libraries.xgboost}.
        </p>
      </article>

      <div className="split">
        <article className="panel">
          <h2>What the forest used</h2>
          <Shares rows={model.importance.randomForest} />
        </article>
        <article className="panel">
          <h2>What XGBoost used</h2>
          <Shares rows={model.importance.xgboost} />
        </article>
      </div>

      <article className="panel">
        <h2>XGBoost loss while it trained</h2>
        <LossChart train={model.xgboostLoss.train} validation={model.xgboostLoss.validation} baseline={model.baseline.logLoss} />
        <p className="hint">Green is the training draws. Red is validation. Gold is the log loss of scoring every number at 6/49.</p>
      </article>

      <article className="panel">
        <h2>Do higher scores happen more often?</h2>
        <p className="hint">Five equal groups of the ensemble’s test scores, from lower to higher. A useful score rises with the observed hit rate.</p>
        <div className="table-wrap">
          <table className="rules">
            <thead>
              <tr>
                <th>Mean score</th>
                <th>Observed hit rate</th>
                <th>Scores in the group</th>
              </tr>
            </thead>
            <tbody>
              {model.calibration.map((row) => (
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

      <article className="panel">
        <h2>Walk-forward blocks</h2>
        <p className="hint">{model.walkForward.note}</p>
        <div className="table-wrap">
          <table className="rules">
            <thead>
              <tr>
                <th>Draws</th>
                <th>Dates</th>
                <th>Mean matches</th>
                <th>Forest weight</th>
              </tr>
            </thead>
            <tbody>
              {model.walkForward.blocks.map((block) => (
                <tr key={block.fromDraw}>
                  <td>
                    {block.fromDraw}–{block.toDraw}
                  </td>
                  <td>
                    {formatDate(block.fromDate)} – {formatDate(block.toDate)}
                  </td>
                  <td>{block.meanMatches.toFixed(3)}</td>
                  <td>{Math.round(block.randomForestWeight * 100)}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </article>

      <article className="panel">
        <h2>How many numbers matched</h2>
        <p className="hint">
          Ensemble tickets on the {model.primary.draws} test draws, beside the count a uniform ticket would produce. {model.synthetic.note} That
          run averaged {model.synthetic.testMeanMatches.toFixed(3)} matches, one-sided p {model.synthetic.pBetterThanRandom.toFixed(3)}.
        </p>
        {model.primary.histogram.map((count, hits) => (
          <div className="bar-row" key={hits}>
            <span>{hits} matched</span>
            <div className="bar">
              <span style={{ width: `${(count / model.primary.draws) * 100}%` }} />
            </div>
            <b>
              {count} / {Math.round(model.baseline.histogram[hits] * model.primary.draws)}
            </b>
          </div>
        ))}
      </article>

      <article className="panel">
        <h2>What the held-out model picked</h2>
        <p className="hint">
          Each row is the six highest scores from the model trained through draw {model.split.validation.toDraw}. It did not see
          these draws while it trained. This is a retrospective test, not a ticket saved on the day. {model.next.note}
        </p>
        {visible.map((record) => (
          <div className="board-block" key={record.draw}>
            <div className="board-label">
              Draw {record.draw} · {formatDate(record.date)} · {record.matches} matched
            </div>
            <BallRow numbers={record.picks} />
            <p className="hint">Winning six: {record.actual.join(" ")}</p>
          </div>
        ))}
        <div className="pager">
          <button type="button" className="btn" disabled={page === 0} onClick={() => setPage((value) => value - 1)}>
            Previous
          </button>
          <span className="hint">
            Page {page + 1} of {pages}
          </span>
          <button type="button" className="btn" disabled={page >= pages - 1} onClick={() => setPage((value) => value + 1)}>
            Next
          </button>
        </div>
      </article>
    </section>
  );
}

function Stat({ label, value, detail }: { label: string; value: string; detail?: string }) {
  return (
    <div className="stat">
      <span>{label}</span>
      <strong>{value}</strong>
      {detail && <em>{detail}</em>}
    </div>
  );
}

function Shares({ rows }: { rows: FeatureShare[] }) {
  return (
    <div>
      {rows.map((row) => (
        <div className="bar-row" key={row.feature}>
          <span>{LABELS[row.feature] ?? row.feature}</span>
          <div className="bar">
            <span style={{ width: `${row.share * 100}%` }} />
          </div>
          <b>{Math.round(row.share * 100)}%</b>
        </div>
      ))}
    </div>
  );
}

function LossChart({ train, validation, baseline }: { train: number[]; validation: number[]; baseline: number }) {
  const width = 640;
  const height = 180;
  const pad = 16;
  const series = [...train, ...validation, baseline];
  const min = Math.min(...series);
  const max = Math.max(...series);
  const span = max - min || 1;
  const x = (index: number, count: number) => pad + (index / Math.max(1, count - 1)) * (width - pad * 2);
  const y = (value: number) => pad + (1 - (value - min) / span) * (height - pad * 2);
  const path = (values: number[]) => values.map((value, index) => `${index ? "L" : "M"}${x(index, values.length).toFixed(1)},${y(value).toFixed(1)}`).join(" ");
  const base = y(baseline);
  return (
    <svg className="chart" viewBox={`0 0 ${width} ${height}`} role="img" aria-label="XGBoost training and validation log loss">
      <line x1={pad} x2={width - pad} y1={base} y2={base} stroke="#a67c3d" strokeDasharray="4 4" />
      <path d={path(train)} fill="none" stroke="#1d4334" strokeWidth="2" />
      <path d={path(validation)} fill="none" stroke="#b43322" strokeWidth="2" />
    </svg>
  );
}

function title(name: "randomForest" | "xgboost" | "ensemble"): string {
  if (name === "randomForest") return "Random Forest";
  if (name === "xgboost") return "XGBoost";
  return "Ensemble";
}
