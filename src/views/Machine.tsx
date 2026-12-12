import { useEffect, useState } from "react";
import { BallRow } from "../components/Balls";
import { formatDate } from "../lib/format";
import type { Archive } from "../lib/load";
import type { GeneratorOption } from "../lib/types";

const LEDGER = "draw-desk-predictions";

type SavedPrediction = {
  id: string;
  at: string;
  optionId: string;
  name: string;
  version: string;
  kind: "validated" | "experimental";
  numbers: number[];
  afterDraw: number;
};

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

function readLedger(): SavedPrediction[] {
  try {
    const raw = localStorage.getItem(LEDGER);
    return raw ? (JSON.parse(raw) as SavedPrediction[]) : [];
  } catch {
    return [];
  }
}

function writeLedger(rows: SavedPrediction[]) {
  try {
    localStorage.setItem(LEDGER, JSON.stringify(rows.slice(0, 40)));
  } catch {
    // The draw still shows if the browser will not store it.
  }
}

export function Machine({ archive }: { archive: Archive }) {
  const generators = archive.generators;
  const options = generators.options;
  const [optionId, setOptionId] = useState("uniform");
  const [numbers, setNumbers] = useState<number[] | null>(null);
  const [ledger, setLedger] = useState<SavedPrediction[]>([]);
  const selected = options.find((option) => option.id === optionId) ?? options[0];
  const experimental = selected.kind === "experimental";

  useEffect(() => {
    setLedger(readLedger());
  }, []);

  function generate() {
    const drawn = selected.deterministic ? selected.numbers : uniformSix();
    if (!drawn || (selected.deterministic && selected.source !== "trained-model")) return;
    setNumbers(drawn);
    const existing = readLedger();
    const already = selected.deterministic
      && existing.some(
        (row) => row.optionId === selected.id && row.afterDraw === generators.trainedThroughDraw && row.numbers.join() === drawn.join(),
      );
    if (already) return;
    const entry: SavedPrediction = {
      id: `${Date.now()}`,
      at: new Date().toISOString(),
      optionId: selected.id,
      name: selected.name,
      version: selected.version,
      kind: selected.kind,
      numbers: drawn,
      afterDraw: generators.trainedThroughDraw,
    };
    const next = [entry, ...existing];
    writeLedger(next);
    setLedger(next);
  }

  return (
    <section className="stack narrow">
      <article className="panel hero">
        <p className="kicker">{experimental ? "Experimental model" : "Validated baseline"}</p>
        <h2>Generate numbers</h2>
        <p className="lede">
          Uniform random remains the validated baseline. Hidden Markov, the ensemble, and the change-point model can each
          generate one experimental six. Their original and optimised versions are separate. None of them is a proven
          improvement, and the reserved draws stay locked.
        </p>
        <label className="field">
          <span>Generator</span>
          <select
            value={selected.id}
            onChange={(event) => {
              setOptionId(event.target.value);
              setNumbers(null);
            }}
          >
            <option value="uniform">Uniform random — validated baseline</option>
            <optgroup label="Original models, experimental">
              {options
                .filter((option) => option.version === "original")
                .map((option) => (
                  <option key={option.id} value={option.id}>
                    {option.name}
                    {option.highestScreeningMatch ? " — highest screening match rate, not proven" : ""}
                  </option>
                ))}
            </optgroup>
            <optgroup label="Optimised models, experimental">
              {options
                .filter((option) => option.version === "optimised")
                .map((option) => (
                  <option key={option.id} value={option.id}>
                    {option.name} — optimised
                  </option>
                ))}
            </optgroup>
          </select>
        </label>
        <ModelCard option={selected} />
        <div className="actions">
          <button type="button" className="btn btn-primary" onClick={generate}>
            Generate numbers
          </button>
        </div>
        {numbers && (
          <>
            <BallRow numbers={numbers} size="lg" />
            <p className="hint">
              One set of six.{" "}
              {selected.deterministic
                ? "This six is the trained model’s ranking. Another click does not shuffle it or record it twice."
                : "This six is a fresh uniform shuffle. Another click draws a different one."}
            </p>
          </>
        )}
        <p className="hint">{generators.note}</p>
        <Ledger rows={ledger} archive={archive} />
      </article>
    </section>
  );
}

function ModelCard({ option }: { option: GeneratorOption }) {
  const performance =
    option.version === "baseline"
      ? "Expected matches 0.735."
      : option.screeningMatches == null
        ? "Screening match rate was not measured for this version."
        : `Screening matches ${option.screeningMatches.toFixed(3)}${option.logLoss == null ? "" : `, log loss ${option.logLoss.toFixed(4)}`}${option.adjustedP == null ? "" : `, corrected p ${option.adjustedP.toFixed(3)}`}.`;
  return (
    <div className={option.kind === "validated" ? "verdict" : "verdict bad"}>
      <p>
        <strong>
          {option.name}, {option.version}.
        </strong>{" "}
        {option.kind === "validated" ? "Statistically validated baseline." : "Experimental prediction, not a validated edge."}
      </p>
      <p>{performance}</p>
      <p>{option.status}</p>
    </div>
  );
}

function Ledger({ rows, archive }: { rows: SavedPrediction[]; archive: Archive }) {
  if (!rows.length) {
    return <p className="hint">Generated sixes are stored in this browser and scored when an official draw after them arrives.</p>;
  }
  return (
    <>
      <h3>Recorded predictions</h3>
      {rows.slice(0, 8).map((row) => {
        const later = archive.toto.filter((draw) => draw.draw > row.afterDraw);
        const next = later[0];
        const matches = next ? row.numbers.filter((number) => next.numbers.includes(number)).length : null;
        return (
          <p key={row.id} className="hint">
            <strong>
              {row.name}, {row.version}.
            </strong>{" "}
            {row.numbers.join(", ")}. {row.kind === "experimental" ? "Experimental." : "Baseline shuffle."}{" "}
            {next
              ? `Draw ${next.draw} on ${formatDate(next.date)} matched ${matches} of these six.`
              : `Waiting for the official draw after ${row.afterDraw}.`}
          </p>
        );
      })}
    </>
  );
}
