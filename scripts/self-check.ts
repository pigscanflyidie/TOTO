import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import {
  EXPECTED_MATCHES,
  GROUP_WAYS,
  TICKETS,
  gradeEntry,
  gradeSix,
  quickPick,
  scoreNumbers,
  shapeOk,
  walkForward4d,
  walkForwardToto,
} from "../src/lib/engine.ts";
import type { FourDDraw, TotoDraw } from "../src/lib/types.ts";

assert.equal(TICKETS, 13983816);
assert.deepEqual(GROUP_WAYS, [0, 1, 6, 252, 630, 12915, 17220, 229600]);
assert.ok(Math.abs(EXPECTED_MATCHES - 36 / 49) < 1e-12);

assert.equal(gradeSix([1, 5, 17, 23, 32, 41], [1, 4, 5, 12, 17, 41], 32), 4);
assert.equal(gradeSix([3, 6, 12, 27, 38, 39], [1, 4, 5, 12, 17, 41], 32), 0);
assert.equal(gradeSix([3, 6, 12, 27, 38, 39], [1, 12, 27, 28, 41, 46], 39), 0);
assert.equal(gradeSix([1, 4, 5, 12, 17, 41], [1, 4, 5, 12, 17, 41], 9), 1);

const systemDraw: TotoDraw = {
  draw: 1,
  date: "2014-10-09",
  numbers: [3, 8, 21, 22, 26, 39],
  additional: 14,
  jackpot: 0,
  shares: [0, 0, 0, 0],
  winners: [0, 0, 0, 0, 0, 0, 0],
  cascade: false,
};
const system = gradeEntry([3, 8, 14, 21, 22, 26, 34], "s7", systemDraw);
assert.deepEqual(system.slice(1), [0, 1, 1, 5, 0, 0, 0]);

const toto = JSON.parse(readFileSync(new URL("../src/data/toto.json", import.meta.url), "utf8")) as unknown[];
const fourd = JSON.parse(readFileSync(new URL("../src/data/fourd.json", import.meta.url), "utf8")) as unknown[];
assert.equal(toto.length, 1248);
assert.equal((toto[0] as number[])[0], 2995);
assert.equal((toto[toto.length - 1] as number[])[0], 4242);
assert.equal(fourd.length, 5572);
assert.equal((fourd[0] as string[])[2], "8838");
assert.equal((fourd[fourd.length - 1] as string[])[2], "6172");

const draws: TotoDraw[] = (toto as [number, string, number[], number, number, number[], number[], number][]).map((row) => ({
  draw: row[0],
  date: row[1],
  numbers: row[2],
  additional: row[3],
  jackpot: row[4],
  shares: row[5],
  winners: row[6],
  cascade: row[7] === 1,
}));
for (const draw of draws) {
  assert.equal(new Set(draw.numbers).size, 6);
  assert.ok(draw.numbers.every((n) => n >= 1 && n <= 49));
  assert.ok(!draw.numbers.includes(draw.additional));
}
const scores = scoreNumbers(draws, draws.length, {
  recent: 55,
  frequent: 25,
  overdue: 10,
  pairs: 20,
  halfLife: 40,
  window: 0,
});
assert.equal(scores.length, 49);
assert.ok(scores.every((score) => score.weight > 0));

const rng = () => 0.42;
const board = quickPick(6, rng);
assert.equal(new Set(board).size, 6);
assert.equal(shapeOk([1, 2, 3, 4, 5, 6]), false);

const reports = walkForwardToto(draws);
assert.equal(reports.length, 4);
for (const report of reports) {
  assert.ok(report.meanMatches > 0.4 && report.meanMatches < 1.3, report.label);
  assert.equal(report.tested, draws.length - 250);
}

const fourDraws: FourDDraw[] = (
  fourd as [number, string, string, string, string, string[], string[]][]
).map((row) => ({
  draw: row[0],
  date: row[1],
  first: row[2],
  second: row[3],
  third: row[4],
  starters: row[5],
  consolations: row[6],
}));
const fourReport = walkForward4d(fourDraws);
assert.ok(fourReport.trailingMean > 0.2 && fourReport.trailingMean < 0.8);
assert.ok(fourReport.firstPrizeMean > 0.2 && fourReport.firstPrizeMean < 0.8);
assert.equal(fourReport.tested, fourDraws.length - 500);

console.log(
  JSON.stringify(
    {
      toto: reports.map((report) => ({
        id: report.id,
        mean: Number(report.meanMatches.toFixed(3)),
        any: report.anyPrize,
        g7: report.groups[7],
      })),
      fourd: {
        trail: Number(fourReport.trailingMean.toFixed(3)),
        first: Number(fourReport.firstPrizeMean.toFixed(3)),
        exactTrail: fourReport.trailingExact,
        exactFirst: fourReport.firstPrizeExact,
      },
    },
    null,
    2,
  ),
);
