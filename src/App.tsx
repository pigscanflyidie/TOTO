import { useEffect, useMemo, useState } from "react";
import { BallRow } from "./components/Balls";
import { formatDate, sgd } from "./lib/format";
import { loadArchive } from "./lib/load";
import { FourD } from "./views/FourD";
import { Ledger } from "./views/Ledger";
import { Machine } from "./views/Machine";
import { Record } from "./views/Record";
import { Rules } from "./views/Rules";

const VIEWS = [
  ["machine", "Machine"],
  ["record", "TOTO record"],
  ["fourd", "4D record"],
  ["ledger", "Measured learning"],
  ["rules", "Rules"],
] as const;

type ViewId = (typeof VIEWS)[number][0];

function readHash(): ViewId {
  const hash = location.hash.replace("#", "");
  if (hash === "record" || hash === "fourd" || hash === "ledger" || hash === "rules") return hash;
  return "machine";
}

export function App() {
  const archive = useMemo(() => loadArchive(), []);
  const [view, setView] = useState<ViewId>(readHash);
  useEffect(() => {
    const onHash = () => setView(readHash());
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);
  const latest = archive.toto[archive.toto.length - 1];

  return (
    <div className="page">
      <header className="mast">
        <div className="mast-inner">
          <a className="brand" href="#machine">
            <span className="brand-mark">Draw Desk</span>
            <span className="brand-sub">TOTO and 4D from the published draws</span>
          </a>
          <nav className="nav" aria-label="Sections">
            {VIEWS.map(([id, label]) => (
              <a key={id} href={`#${id}`} aria-current={view === id ? "page" : undefined}>
                {label}
              </a>
            ))}
          </nav>
          <a className="latest-pill" href="#record">
            <span>
              Draw {latest.draw} · {formatDate(latest.date)}
            </span>
            <BallRow numbers={latest.numbers} additional={latest.additional} size="sm" />
            <span>{latest.winners[0] > 0 ? `${sgd(latest.jackpot)} won` : `${sgd(latest.jackpot)} rolling`}</span>
          </a>
        </div>
      </header>
      <p className="disclaimer">
        Each draw is shuffled again. Weighting a board by past results does not change the odds. An ordinary TOTO six is 1 in
        13,983,816 for the jackpot. This desk is not Singapore Pools and it does not sell tickets.
      </p>
      <main className="stage">
        {view === "machine" && <Machine archive={archive} />}
        {view === "record" && <Record archive={archive} />}
        {view === "fourd" && <FourD archive={archive} />}
        {view === "ledger" && <Ledger archive={archive} />}
        {view === "rules" && <Rules archive={archive} />}
      </main>
      <footer className="colophon">
        <p>
          TOTO draws {archive.meta.toto.fromDraw}–{archive.meta.toto.toDraw}. 4D draws {archive.meta.fourd.fromDraw}–
          {archive.meta.fourd.toDraw}. Sources are listed on the Rules page.
        </p>
      </footer>
    </div>
  );
}
