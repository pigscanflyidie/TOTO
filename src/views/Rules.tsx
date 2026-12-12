import { ENTRIES, FIXED_PRIZES, GROUP_LABELS, GROUP_WAYS, TICKETS } from "../lib/engine";
import { digits, oneIn, sgd } from "../lib/format";
import type { Archive } from "../lib/load";

const POOL_SHARES = ["38% of the pool, minimum S$1,000,000", "8% of the pool", "5.5% of the pool", "3% of the pool"];

export function Rules({ archive }: { archive: Archive }) {
  return (
    <section className="stack rules">
      <article className="panel hero">
        <p className="kicker">How the games work</p>
        <h2>Singapore Pools TOTO and 4D, as published</h2>
        <p className="lede">
          This is a reading of the official rules, not a copy of them and not a ticket outlet. TOTO rules cited here took effect
          on 2 March 2026. 4D rules took effect on 30 December 2024. Draw Desk does not sell bets.
        </p>
      </article>
      <article className="panel">
        <h2>TOTO</h2>
        <p>
          Pick six different numbers from 1 to 49. Singapore Pools draws six winning numbers, then one additional number from the
          remaining 43. A ticket needs at least three of the six winning numbers. The additional number upgrades a 5, a 4, or a
          3 into the next prize group. Each set of six wins only its highest group.
        </p>
        <p>
          Draws are Monday and Thursday at 6:30pm. A cascade draw is at 9:30pm. Ordinary bets can be placed from 15 days before
          the draw until half an hour before it. The stake is S$1 per set of six, including GST.
        </p>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Prize group</th>
                <th>Match</th>
                <th>Prize</th>
                <th>Chance for one ordinary set</th>
              </tr>
            </thead>
            <tbody>
              {GROUP_LABELS.slice(1).map((label, index) => (
                <tr key={label}>
                  <td>Group {index + 1}</td>
                  <td>{label.split("·")[1]}</td>
                  <td>{index < 4 ? POOL_SHARES[index] : `${sgd(FIXED_PRIZES[index + 1])} per winning set`}</td>
                  <td>{oneIn(GROUP_WAYS[index + 1] / TICKETS)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="hint">
          There are {digits(TICKETS)} possible sets of six. The prize pool is 54% of the draw’s net stakes after GST. Groups 1
          to 4 share that pool and snowball to the next draw when nobody wins them. The jackpot snowball does not include the
          S$1,000,000 minimum. If the jackpot is still unwon after four consecutive draws, it cascades: it is shared by Group 2
          winners of that draw, or by the next group that has winners.
        </p>
      </article>
      <article className="panel">
        <h2>TOTO entries</h2>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Entry</th>
                <th>Numbers you choose</th>
                <th>Sets of six</th>
                <th>Stake</th>
                <th>Jackpot cover</th>
              </tr>
            </thead>
            <tbody>
              {ENTRIES.map((entry) => (
                <tr key={entry.id}>
                  <td>{entry.label}</td>
                  <td>{entry.pick}</td>
                  <td>{digits(entry.combos)}</td>
                  <td>{sgd(entry.stake)}</td>
                  <td>{oneIn(entry.combos / TICKETS)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p>
          System Roll fixes five numbers and covers all 44 choices for the sixth. A System entry covers every set of six inside
          the numbers you chose, so one draw can pay several groups at once. Group TOTO splits one entry into as many as 10
          equal units. Each unit must be at least S$7, and a prize is split by the number of units. iTOTO sells units of a
          system entry. A prize is divided by every unit, sold or not. The share for unsold winning units goes to the Singapore
          Totalisator Board.
        </p>
        <p>
          A subscription places the same entry for 10 consecutive draws. Bets already placed cannot be cancelled. Quick Pick lets
          Singapore Pools choose the numbers uniformly.
        </p>
      </article>
      <article className="panel">
        <h2>4D</h2>
        <p>
          Pick a number from 0000 to 9999. Each draw publishes 23 winning numbers: 1st, 2nd, 3rd, 10 starters and 10
          consolations. Draws are Wednesday, Saturday and Sunday at 6:30pm. Online sales close at 6:00pm on draw day. The minimum
          stake is S$1. The January 2026 account guide caps a Big stake and a Small stake at S$500 each.
        </p>
        <p>
          Big wins on any of the 23 numbers. Small wins only on 1st, 2nd or 3rd, and pays more. If your number matches more than
          one prize, you receive each of them. On a Sweep draw day, 4D can adopt the last four digits of the Sweep prizes
          instead of drawing its own.
        </p>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Prize</th>
                <th>Numbers</th>
                <th>Big, per S$1</th>
                <th>Small, per S$1</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td>1st</td>
                <td>1</td>
                <td>{sgd(2000)}</td>
                <td>{sgd(3000)}</td>
              </tr>
              <tr>
                <td>2nd</td>
                <td>1</td>
                <td>{sgd(1000)}</td>
                <td>{sgd(2000)}</td>
              </tr>
              <tr>
                <td>3rd</td>
                <td>1</td>
                <td>{sgd(490)}</td>
                <td>{sgd(800)}</td>
              </tr>
              <tr>
                <td>Starter</td>
                <td>10</td>
                <td>{sgd(250)}</td>
                <td>No prize</td>
              </tr>
              <tr>
                <td>Consolation</td>
                <td>10</td>
                <td>{sgd(60)}</td>
                <td>No prize</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p>
          A 4D Roll leaves one digit open, which is 10 ordinary numbers and a S$10 stake at S$1 each. A System entry covers
          every order of the four digits: 24 orders for four different digits (S$24), 12 for one pair, 6 for two pairs, and 4
          for three of a kind. iBet also covers every order, but for S$1, and the prize per dollar is smaller.
        </p>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>iBet pattern</th>
                <th>Big 1st</th>
                <th>Big 2nd</th>
                <th>Big 3rd</th>
                <th>Big starter</th>
                <th>Big consolation</th>
                <th>Small 1st</th>
                <th>Small 2nd</th>
                <th>Small 3rd</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td>4 different, 1234</td>
                <td>83</td>
                <td>41</td>
                <td>20</td>
                <td>10</td>
                <td>3</td>
                <td>125</td>
                <td>83</td>
                <td>33</td>
              </tr>
              <tr>
                <td>One pair, 1134</td>
                <td>166</td>
                <td>83</td>
                <td>40</td>
                <td>20</td>
                <td>6</td>
                <td>250</td>
                <td>167</td>
                <td>66</td>
              </tr>
              <tr>
                <td>Two pairs, 1122</td>
                <td>335</td>
                <td>168</td>
                <td>85</td>
                <td>41</td>
                <td>10</td>
                <td>500</td>
                <td>333</td>
                <td>133</td>
              </tr>
              <tr>
                <td>Three of a kind, 1112</td>
                <td>500</td>
                <td>250</td>
                <td>127</td>
                <td>62</td>
                <td>15</td>
                <td>750</td>
                <td>500</td>
                <td>200</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p className="hint">
          iBet amounts are Singapore dollars per S$1 stake. 0000, 1111 and the other single-order numbers are ordinary
          entries, not System or iBet. On a narrow screen, slide this table sideways for the Small columns.
        </p>
      </article>
      <article className="panel">
        <h2>What the desk learns</h2>
        <p>
          TOTO weights use the six winning numbers only. By symmetry every number from 1 to 49 has the same chance, 6 in 49, of
          being one of them. 4D weights use the digit in each place. The measured-learning page replays that idea one draw at a
          time, so a board is never scored on a result it has already seen.
        </p>
        <p>
          The TOTO file holds {digits(archive.meta.toto.count)} draws, {archive.meta.toto.fromDate} to {archive.meta.toto.toDate}.
          The 4D file holds {digits(archive.meta.fourd.count)} draws, {archive.meta.fourd.fromDate} to {archive.meta.fourd.toDate}.
          The next-draw line was taken from the results feed updated {archive.meta.toto.feedUpdated.slice(0, 10)}. It is not a
          live connection to Singapore Pools.
        </p>
        <ul className="sources">
          <li>
            <a href="https://www.singaporepools.com.sg/en/rules/Pages/pdf/toto-game-rules.pdf">TOTO Game Rules, 2 March 2026</a>
          </li>
          <li>
            <a href="https://www.singaporepools.com.sg/en/rules/pages/pdf/4d-game-rules.pdf">4D Game Rules, 30 December 2024</a>
          </li>
          <li>
            <a href="https://liddat.com/lottery/toto/toto-results.csv">TOTO results archive, draws since 9 October 2014</a>
          </li>
          <li>
            <a href="https://liddat.com/lottery/4d/4d-results.csv">4D results archive, draws since 31 May 1986</a>
          </li>
          <li>
            <a href="https://github.com/TheEverestLab/TOTO-SG-Data">Newer draws from the public results feed</a>
          </li>
        </ul>
      </article>
    </section>
  );
}
