import { useState } from "react";
import { BallRow } from "../components/Balls";
import type { Archive } from "../lib/load";

function randomBelow(limit: number): number {
  const max = 0x100000000;
  const cutoff = max - (max % limit);
  const buffer = new Uint32Array(1);
  let value = cutoff;
  while (value >= cutoff) {
    crypto.getRandomValues(buffer);
    value = buffer[0];
  }
  return value % limit;
}

function uniformSix(): number[] {
  const pool = Array.from({ length: 49 }, (_, index) => index + 1);
  for (let index = pool.length - 1; index > pool.length - 7; index -= 1) {
    const swap = randomBelow(index + 1);
    const held = pool[index];
    pool[index] = pool[swap];
    pool[swap] = held;
  }
  return pool.slice(pool.length - 6).sort((left, right) => left - right);
}

export function Machine({ archive }: { archive: Archive }) {
  const model = archive.model;
  const investigation = archive.investigation;
  const [numbers, setNumbers] = useState<number[] | null>(null);
  const uniform = investigation.defaultGenerator === "uniform";

  return (
    <section className="stack narrow">
      <article className="panel hero">
        <p className="kicker">{uniform ? "Uniform draw" : "Ensemble"}</p>
        <h2>Generate numbers</h2>
        <p className={model.primary.beatsRandom ? "verdict" : "verdict bad"}>{model.primary.sentence}</p>
        <p className="lede">
          {uniform
            ? "That test did not show a reliable edge, so this button shuffles six numbers from 1 to 49 with equal probability. Each click is a new shuffle. The model ranking stays on Analytics."
            : "The held-out test beat a uniform six, so this button uses the ensemble’s six highest scores."}
        </p>
        <div className="actions">
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => setNumbers(uniform ? uniformSix() : model.next.numbers)}
          >
            Generate numbers
          </button>
        </div>
        {numbers && <BallRow numbers={numbers} size="lg" />}
        <p className="hint">
          The pattern checks and the comparison of the old ranking with this shuffle are on <a href="#analytics">Analytics</a>.
          The old sliders are under <a href="#advanced">Advanced</a>.
        </p>
      </article>
    </section>
  );
}
