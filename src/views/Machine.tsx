import { useState } from "react";
import { BallRow } from "../components/Balls";
import { formatDate } from "../lib/format";
import type { Archive } from "../lib/load";

const BASE_RATE = 6 / 49;

export function Machine({ archive }: { archive: Archive }) {
  const model = archive.model;
  const [shown, setShown] = useState(false);
  const byNumber = new Map(model.next.scores.map((row) => [row.number, row.ensemble]));
  const chosen = model.next.numbers.map((number) => byNumber.get(number) ?? 0);
  const all = model.next.scores.map((row) => row.ensemble);

  return (
    <section className="stack narrow">
      <article className="panel hero">
        <p className="kicker">Random Forest and XGBoost</p>
        <h2>Generate numbers</h2>
        <p className={model.primary.beatsRandom ? "verdict" : "verdict bad"}>{model.primary.sentence}</p>
        <p className="lede">
          The blend was fit through draw {model.next.trainedThroughDraw} on {formatDate(model.next.trainedThroughDate)}.
          Validation gave Random Forest {Math.round(model.next.randomForestWeight * 100)}% of the weight and XGBoost{" "}
          {Math.round(model.next.xgboostWeight * 100)}%. The button returns that blend’s six highest scores.
        </p>
        <div className="actions">
          <button type="button" className="btn btn-primary" onClick={() => setShown(true)}>
            Generate numbers
          </button>
        </div>
        {shown && (
          <>
            <BallRow numbers={model.next.numbers} size="lg" />
            <p className="hint">
              These six score from {Math.min(...chosen).toFixed(3)} to {Math.max(...chosen).toFixed(3)}. Across all 49 numbers the
              scores run from {Math.min(...all).toFixed(3)} to {Math.max(...all).toFixed(3)}. The rate for any single number in a
              fair draw is {BASE_RATE.toFixed(3)}.
            </p>
          </>
        )}
        <p className="hint">
          Held-out draws, feature importance, and the weight search are on <a href="#analytics">Analytics</a>. The old sliders
          are under <a href="#advanced">Advanced</a>.
        </p>
      </article>
    </section>
  );
}
