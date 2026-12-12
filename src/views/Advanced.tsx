import { useMemo, useState } from "react";
import { BallRow, DigitRow } from "../components/Balls";
import {
  DEFAULT_LENS,
  ENTRIES,
  TICKETS,
  buildPairs,
  digitWeights,
  entrySpec,
  gradeBoard,
  indexFourD,
  jackpotCover,
  modeNumber,
  mulberry32,
  payout,
  quickFourD,
  quickPick,
  sampleBoard,
  sampleFourD,
  scoreNumbers,
  steadiestBoard,
  strongestPair,
} from "../lib/engine";
import { clock, digits, formatDate, oneIn, sgd } from "../lib/format";
import type { Archive } from "../lib/load";
import type { EntryId, Lens } from "../lib/types";

export function Advanced({ archive }: { archive: Archive }) {
  const [game, setGame] = useState<"toto" | "fourd">("toto");
  return (
    <section className="stack">
      <article className="panel">
        <p className="kicker">Advanced settings</p>
        <h2>Manual weights, off the main page</h2>
        <p className="lede">
          These sliders do not train the models. Recent hits, the long-run rate, and the wait since a number last appeared are
          inputs a model can use. The fit, not a slider, decides whether they help. The older walk-forward of these sliders is
          on <a href="#ledger">Measured learning</a>.
        </p>
      </article>
      <div className="split">
      <div className="game-switch" role="tablist" aria-label="Game">
        <button type="button" role="tab" aria-selected={game === "toto"} onClick={() => setGame("toto")}>
          TOTO
        </button>
        <button type="button" role="tab" aria-selected={game === "fourd"} onClick={() => setGame("fourd")}>
          4D
        </button>
      </div>
      {game === "toto" ? <TotoMachine archive={archive} /> : <FourMachine archive={archive} />}
      </div>
    </section>
  );
}

function TotoMachine({ archive }: { archive: Archive }) {
  const [lens, setLens] = useState<Lens>(DEFAULT_LENS);
  const [entry, setEntry] = useState<EntryId>("ordinary");
  const [shape, setShape] = useState(true);
  const [boardCount, setBoardCount] = useState(1);
  const [slip, setSlip] = useState<number[][]>([]);
  const [mode, setMode] = useState<"weighted" | "steady" | "quick">("weighted");
  const [picked, setPicked] = useState<number[]>([]);
  const spec = entrySpec(entry);
  const scores = useMemo(() => scoreNumbers(archive.toto, archive.toto.length, lens), [archive.toto, lens]);
  const pairs = useMemo(
    () => buildPairs(archive.toto, archive.toto.length, lens.window),
    [archive.toto, lens.window],
  );
  const byNumber = useMemo(() => new Map(scores.map((score) => [score.n, score])), [scores]);
  const graded = useMemo(
    () => slip.map((board) => gradeBoard(archive.toto, board, entry)),
    [archive.toto, slip, entry],
  );
  const customGrade = useMemo(
    () => (picked.length === spec.pick ? gradeBoard(archive.toto, picked, entry) : null),
    [archive.toto, picked, spec.pick, entry],
  );

  function generate(nextMode: "weighted" | "steady" | "quick") {
    const count = entry === "ordinary" && nextMode !== "steady" ? boardCount : 1;
    const rng = mulberry32((Date.now() ^ Math.floor(Math.random() * 0xffffffff)) >>> 0);
    const next: number[][] = [];
    const seen = new Set<string>();
    let guard = 0;
    while (next.length < count && guard < 30) {
      guard += 1;
      const board =
        nextMode === "quick"
          ? quickPick(spec.pick, rng)
          : nextMode === "steady"
            ? steadiestBoard(scores, spec.pick, pairs, lens.pairs)
            : sampleBoard(scores, spec.pick, pairs, lens.pairs, rng, shape);
      const key = board.join(",");
      if (seen.has(key)) {
        if (nextMode === "steady") break;
        continue;
      }
      seen.add(key);
      next.push(board);
    }
    setMode(nextMode);
    setSlip(next);
  }

  function toggle(n: number) {
    setPicked((current) => {
      if (current.includes(n)) return current.filter((value) => value !== n);
      if (current.length >= spec.pick) return current;
      return [...current, n].sort((a, b) => a - b);
    });
  }

  const next = archive.meta.toto.next;
  const windowLabel = lens.window === 0 ? `all ${digits(archive.toto.length)} draws` : `the last ${lens.window} draws`;

  return (
    <>
      <div className="panel">
        <p className="kicker">TOTO machine</p>
        <h2>Weight a board by the record</h2>
        <p className="lede">
          The next draw is {next.label}, {clock(next.time)}
          {next.jackpot ? `, estimated jackpot ${sgd(next.jackpot)}` : ""}. Weights below are counted from {windowLabel}. A
          half-life of {lens.halfLife} draws is about {Math.max(1, Math.round(lens.halfLife / 8))} months of Monday and Thursday
          draws.
        </p>
        <fieldset className="field">
          <legend>Entry</legend>
          <div className="seg">
            {ENTRIES.map((item) => (
              <button
                key={item.id}
                type="button"
                aria-pressed={entry === item.id}
                onClick={() => setEntry(item.id)}
              >
                {item.label}
              </button>
            ))}
          </div>
          <p className="hint">
            {spec.blurb} Stake {sgd(spec.stake)} for {digits(spec.combos)} combination{spec.combos === 1 ? "" : "s"}, at S$1 each.
          </p>
        </fieldset>
        <label className="field">
          <span>
            Recent form <b>{lens.recent}</b>
          </span>
          <input
            type="range"
            min={0}
            max={100}
            value={lens.recent}
            onChange={(event) => setLens({ ...lens, recent: Number(event.target.value) })}
          />
        </label>
        <label className="field">
          <span>
            Long-run count <b>{lens.frequent}</b>
          </span>
          <input
            type="range"
            min={0}
            max={100}
            value={lens.frequent}
            onChange={(event) => setLens({ ...lens, frequent: Number(event.target.value) })}
          />
        </label>
        <label className="field">
          <span>
            Time since last seen <b>{lens.overdue}</b>
          </span>
          <input
            type="range"
            min={0}
            max={100}
            value={lens.overdue}
            onChange={(event) => setLens({ ...lens, overdue: Number(event.target.value) })}
          />
        </label>
        <label className="field">
          <span>
            Numbers that share draws <b>{lens.pairs}</b>
          </span>
          <input
            type="range"
            min={0}
            max={100}
            value={lens.pairs}
            onChange={(event) => setLens({ ...lens, pairs: Number(event.target.value) })}
          />
        </label>
        <div className="field-row">
          <label className="field">
            <span>History window</span>
            <select value={lens.window} onChange={(event) => setLens({ ...lens, window: Number(event.target.value) })}>
              <option value={0}>All {digits(archive.toto.length)} draws</option>
              <option value={400}>Last 400 draws</option>
              <option value={120}>Last 120 draws</option>
              <option value={40}>Last 40 draws</option>
            </select>
          </label>
          <label className="field">
            <span>
              Half-life <b>{lens.halfLife}</b>
            </span>
            <input
              type="range"
              min={8}
              max={160}
              value={lens.halfLife}
              onChange={(event) => setLens({ ...lens, halfLife: Number(event.target.value) })}
            />
          </label>
        </div>
        {entry === "ordinary" && (
          <label className="field">
            <span>Boards on the slip</span>
            <select value={boardCount} onChange={(event) => setBoardCount(Number(event.target.value))}>
              {[1, 2, 3, 4, 5].map((count) => (
                <option key={count} value={count}>
                  {count}
                </option>
              ))}
            </select>
          </label>
        )}
        {entry === "ordinary" && (
          <label className="check">
            <input type="checkbox" checked={shape} onChange={(event) => setShape(event.target.checked)} />
            Keep a common six-number shape: 2–4 odd, 2–4 low, sum between 100 and 200
          </label>
        )}
        <div className="actions">
          <button type="button" className="btn btn-primary" onClick={() => generate("weighted")}>
            Generate weighted
          </button>
          <button type="button" className="btn" onClick={() => generate("steady")}>
            Steadiest board
          </button>
          <button type="button" className="btn btn-ghost" onClick={() => generate("quick")}>
            Quick Pick
          </button>
        </div>
        <p className="hint">
          Quick Pick ignores the sliders and draws uniformly, which is the game itself. Setting every slider to 0 does the same.
          Jackpot cover for this entry is {oneIn(jackpotCover(entry))}, {digits(spec.combos)} of {digits(TICKETS)} tickets.
        </p>
      </div>
      <div className="stack">
        <article className="slip">
          <header className="slip-head">
            <span>Draw desk slip</span>
            <span>{mode === "quick" ? "Quick Pick" : mode === "steady" ? "Steadiest weights" : "Weighted draw"}</span>
          </header>
          {slip.length === 0 ? (
            <p className="empty">Generate a board, or choose numbers on the grid below.</p>
          ) : (
            slip.map((board, index) => {
              const pair = strongestPair(board, pairs);
              const summary = graded[index];
              return (
                <div className="board-block" key={board.join("-")}>
                  <div className="board-label">
                    Set {index + 1} · {sgd(spec.stake)}
                  </div>
                  <BallRow numbers={board} size="lg" />
                  <ul className="why">
                    {board.map((n) => {
                      const score = byNumber.get(n);
                      if (!score) return null;
                      return (
                        <li key={n}>
                          <b>{n}</b> appeared {score.freq} times against {score.expected.toFixed(0)} expected
                          {score.lastDate
                            ? score.gap === 0
                              ? `, in the latest draw of this window (${formatDate(score.lastDate)})`
                              : `, last on ${formatDate(score.lastDate)}, ${score.gap} draws ago`
                            : ", not in this window"}
                          .
                        </li>
                      );
                    })}
                  </ul>
                  {pair && (
                    <p className="hint">
                      {pair.a} and {pair.b} have landed in the same draw {(1 + pair.lift).toFixed(2)} times as often as {pair.b}'s own rate.
                    </p>
                  )}
                  {summary && (
                    <p className="hint">
                      On these same {digits(summary.tested)} draws the entry collected a prize in {digits(summary.winningDraws)}{" "}
                      draws. That count uses the history the weights just read, so it is not a forecast.
                    </p>
                  )}
                </div>
              );
            })
          )}
          {slip.length > 0 && (
            <footer className="slip-foot">
              Total stake {sgd(spec.stake * slip.length)} · Groups 5, 6 and 7 pay {sgd(50)}, {sgd(25)} and {sgd(10)} per winning
              combination.
            </footer>
          )}
        </article>
        <article className="panel">
          <h2>Set your own numbers</h2>
          <p className="hint">
            {picked.length} of {spec.pick} selected for {spec.label}.
          </p>
          <div className="numgrid">
            {scores.map((score) => (
              <button
                key={score.n}
                type="button"
                className={`numkey ${picked.includes(score.n) ? "on" : ""}`}
                aria-pressed={picked.includes(score.n)}
                onClick={() => toggle(score.n)}
              >
                {score.n}
              </button>
            ))}
          </div>
          {picked.length > 0 && (
            <div className="own-board">
              <BallRow numbers={picked} />
              <button type="button" className="btn btn-ghost" onClick={() => setPicked([])}>
                Clear
              </button>
            </div>
          )}
          {customGrade ? (
            <GradeTable summary={customGrade} />
          ) : (
            <p className="hint">Choose {spec.pick} numbers to grade this entry against every draw in the archive.</p>
          )}
        </article>
      </div>
    </>
  );
}

function GradeTable({ summary }: { summary: ReturnType<typeof gradeBoard> }) {
  const labels = ["", "Group 1", "Group 2", "Group 3", "Group 4", "Group 5", "Group 6", "Group 7"];
  return (
    <div className="grade">
      <p>
        Prize combinations across {digits(summary.tested)} draws: {digits(summary.winningDraws)} draws produced at least one.
      </p>
      <div className="grade-row">
        {labels.slice(1).map((label, index) => (
          <span key={label}>
            <b>{summary.groups[index + 1]}</b>
            {label}
          </span>
        ))}
      </div>
    </div>
  );
}

function FourMachine({ archive }: { archive: Archive }) {
  const [favourTop, setFavourTop] = useState(35);
  const [halfLife, setHalfLife] = useState(80);
  const [style, setStyle] = useState<"big" | "small">("big");
  const [slip, setSlip] = useState<string[]>([]);
  const [stake, setStake] = useState(1);
  const index = useMemo(() => indexFourD(archive.fourd), [archive.fourd]);
  const weights = useMemo(
    () => digitWeights(archive.fourd, favourTop, halfLife),
    [archive.fourd, favourTop, halfLife],
  );
  const steady = modeNumber(weights);
  const next = archive.meta.fourd.next;

  function generate(kind: "weighted" | "steady" | "quick") {
    const rng = mulberry32((Date.now() ^ Math.floor(Math.random() * 0xffffffff)) >>> 0);
    if (kind === "steady") {
      setSlip([steady]);
      return;
    }
    const nextSlip: string[] = [];
    const seen = new Set<string>();
    let guard = 0;
    while (nextSlip.length < 5 && guard < 40) {
      guard += 1;
      const number = kind === "quick" ? quickFourD(rng) : sampleFourD(weights, rng);
      if (seen.has(number)) continue;
      seen.add(number);
      nextSlip.push(number);
    }
    setSlip(nextSlip);
  }

  return (
    <>
      <div className="panel">
        <p className="kicker">4D machine</p>
        <h2>Read the digits by place</h2>
        <p className="lede">
          The next 4D draw is {next.label}, {clock(next.time)}. Each prize number is four digits from 0 to 9. This reading learns
          the digit in each place from {digits(archive.fourd.length)} draws, back to {formatDate(archive.fourd[0].date)}.
        </p>
        <label className="field">
          <span>
            Favour 1st, 2nd and 3rd <b>{favourTop}</b>
          </span>
          <input type="range" min={0} max={100} value={favourTop} onChange={(event) => setFavourTop(Number(event.target.value))} />
        </label>
        <label className="field">
          <span>
            Half-life <b>{halfLife} draws</b>
          </span>
          <input type="range" min={20} max={400} value={halfLife} onChange={(event) => setHalfLife(Number(event.target.value))} />
        </label>
        <div className="field-row">
          <label className="field">
            <span>Bet type</span>
            <select value={style} onChange={(event) => setStyle(event.target.value as "big" | "small")}>
              <option value="big">Big · 23 prizes</option>
              <option value="small">Small · top 3 only</option>
            </select>
          </label>
          <label className="field">
            <span>Stake per number</span>
            <select value={stake} onChange={(event) => setStake(Number(event.target.value))}>
              {[1, 2, 5, 10].map((amount) => (
                <option key={amount} value={amount}>
                  {sgd(amount)}
                </option>
              ))}
            </select>
          </label>
        </div>
        <div className="actions">
          <button type="button" className="btn btn-primary" onClick={() => generate("weighted")}>
            Generate weighted
          </button>
          <button type="button" className="btn" onClick={() => generate("steady")}>
            Steadiest digits
          </button>
          <button type="button" className="btn btn-ghost" onClick={() => generate("quick")}>
            Quick Pick
          </button>
        </div>
        <p className="hint">
          A $1 Big entry wins if the number is one of 23 prizes: 23 in 10,000 when those prizes are different numbers. Small wins
          only on the first three: 3 in 10,000, for a larger prize. The steadiest number on the current sliders is {steady}.
        </p>
      </div>
      <article className="slip">
        <header className="slip-head">
          <span>4D slip · {style === "big" ? "Big" : "Small"}</span>
          <span>Latest result {formatDate(archive.fourd[archive.fourd.length - 1].date)}</span>
        </header>
        {slip.length === 0 ? (
          <p className="empty">Generate five numbers, or take the single steadiest reading.</p>
        ) : (
          slip.map((number) => {
            const hits = index.get(number) ?? [];
            const drawsWon = hits.length;
            const last = hits[hits.length - 1];
            return (
              <div className="board-block" key={number}>
                <div className="board-label">
                  {sgd(stake)} {style} · if this hits 1st, {sgd(stake * (style === "big" ? 2000 : 3000))}
                </div>
                <DigitRow value={number} />
                <p className="hint">
                  {drawsWon === 0
                    ? "No prize in this archive."
                    : `${drawsWon} prize draw${drawsWon === 1 ? "" : "s"}, last ${last.hits.join(" and ")} on ${formatDate(last.draw.date)}.`}
                  {last ? ` A $1 ${style} on that draw would have paid ${sgd(payout(last.hits, style))}.` : ""}
                </p>
              </div>
            );
          })
        )}
      </article>
    </>
  );
}
