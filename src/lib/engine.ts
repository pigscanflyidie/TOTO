import type {
  EntryId,
  FourDDraw,
  FourDHit,
  FourDReport,
  GradeSummary,
  Lens,
  NumberScore,
  PairModel,
  PrizeHit,
  StrategyReport,
  TotoDraw,
} from "./types";

export const TICKETS = comb(49, 6);

export const GROUP_WAYS = [
  0,
  1,
  comb(6, 5),
  comb(6, 5) * 42,
  comb(6, 4) * 42,
  comb(6, 4) * comb(42, 2),
  comb(6, 3) * comb(42, 2),
  comb(6, 3) * comb(42, 3),
];

export const EXPECTED_MATCHES = (6 * 6) / 49;

export const GROUP_LABELS = [
  "",
  "Group 1 · 6 numbers",
  "Group 2 · 5 + additional",
  "Group 3 · 5 numbers",
  "Group 4 · 4 + additional",
  "Group 5 · 4 numbers",
  "Group 6 · 3 + additional",
  "Group 7 · 3 numbers",
];

export const FIXED_PRIZES = [0, 0, 0, 0, 0, 50, 25, 10];

export type EntrySpec = {
  id: EntryId;
  label: string;
  pick: number;
  combos: number;
  stake: number;
  blurb: string;
};

export const ENTRIES: EntrySpec[] = [
  { id: "ordinary", label: "Ordinary", pick: 6, combos: 1, stake: 1, blurb: "One set of six numbers." },
  { id: "roll", label: "System Roll", pick: 5, combos: 44, stake: 44, blurb: "Five numbers, every sixth number filled in." },
  { id: "s7", label: "System 7", pick: 7, combos: comb(7, 6), stake: comb(7, 6), blurb: "Every set of six inside seven numbers." },
  { id: "s8", label: "System 8", pick: 8, combos: comb(8, 6), stake: comb(8, 6), blurb: "Every set of six inside eight numbers." },
  { id: "s9", label: "System 9", pick: 9, combos: comb(9, 6), stake: comb(9, 6), blurb: "Every set of six inside nine numbers." },
  { id: "s10", label: "System 10", pick: 10, combos: comb(10, 6), stake: comb(10, 6), blurb: "Every set of six inside ten numbers." },
  { id: "s11", label: "System 11", pick: 11, combos: comb(11, 6), stake: comb(11, 6), blurb: "Every set of six inside eleven numbers." },
  { id: "s12", label: "System 12", pick: 12, combos: comb(12, 6), stake: comb(12, 6), blurb: "Every set of six inside twelve numbers." },
];

export const BIG_PRIZES: Record<PrizeHit, number> = {
  first: 2000,
  second: 1000,
  third: 490,
  starter: 250,
  consolation: 60,
};

export const SMALL_PRIZES: Record<PrizeHit, number> = {
  first: 3000,
  second: 2000,
  third: 800,
  starter: 0,
  consolation: 0,
};

export const DEFAULT_LENS: Lens = {
  recent: 55,
  frequent: 25,
  overdue: 10,
  pairs: 20,
  halfLife: 40,
  window: 0,
};

export function comb(n: number, k: number): number {
  if (k < 0 || k > n) return 0;
  let result = 1;
  for (let i = 1; i <= k; i += 1) result = (result * (n - k + i)) / i;
  return Math.round(result);
}

export function entrySpec(id: EntryId): EntrySpec {
  const spec = ENTRIES.find((entry) => entry.id === id);
  if (!spec) throw new Error(`unknown entry ${id}`);
  return spec;
}

export function gradeSix(ticket: number[], winning: number[], additional: number): number {
  let matched = 0;
  let hasAdditional = false;
  for (const n of ticket) {
    if (winning.includes(n)) matched += 1;
    else if (n === additional) hasAdditional = true;
  }
  if (matched < 3) return 0;
  if (matched === 6) return 1;
  if (matched === 5) return hasAdditional ? 2 : 3;
  if (matched === 4) return hasAdditional ? 4 : 5;
  return hasAdditional ? 6 : 7;
}

export function countMatches(ticket: number[], winning: number[]): number {
  let matched = 0;
  for (const n of ticket) if (winning.includes(n)) matched += 1;
  return matched;
}

function eachTicket(numbers: number[], entry: EntryId, visit: (ticket: number[]) => void): void {
  if (entry === "ordinary") {
    visit(numbers);
    return;
  }
  if (entry === "roll") {
    const chosen = new Set(numbers);
    for (let n = 1; n <= 49; n += 1) {
      if (!chosen.has(n)) visit([...numbers, n]);
    }
    return;
  }
  const current: number[] = [];
  const walk = (start: number) => {
    if (current.length === 6) {
      visit(current.slice());
      return;
    }
    for (let i = start; i < numbers.length; i += 1) {
      current.push(numbers[i]);
      walk(i + 1);
      current.pop();
    }
  };
  walk(0);
}

export function gradeEntry(numbers: number[], entry: EntryId, draw: TotoDraw): number[] {
  const groups = [0, 0, 0, 0, 0, 0, 0, 0];
  eachTicket(numbers, entry, (ticket) => {
    const group = gradeSix(ticket, draw.numbers, draw.additional);
    if (group) groups[group] += 1;
  });
  return groups;
}

export function gradeBoard(draws: TotoDraw[], numbers: number[], entry: EntryId): GradeSummary {
  const groups = [0, 0, 0, 0, 0, 0, 0, 0];
  let winningDraws = 0;
  for (const draw of draws) {
    const hits = gradeEntry(numbers, entry, draw);
    let any = false;
    for (let group = 1; group <= 7; group += 1) {
      groups[group] += hits[group];
      if (hits[group]) any = true;
    }
    if (any) winningDraws += 1;
  }
  return { tested: draws.length, winningDraws, groups };
}

function sliceWindow(draws: TotoDraw[], end: number, window: number): TotoDraw[] {
  const start = window > 0 ? Math.max(0, end - window) : 0;
  return draws.slice(start, end);
}

export function buildPairs(draws: TotoDraw[], end: number, window: number): PairModel {
  const sample = sliceWindow(draws, end, window);
  const freq = Array(50).fill(0);
  const co = Array.from({ length: 50 }, () => Array(50).fill(0));
  for (const draw of sample) {
    for (const a of draw.numbers) {
      freq[a] += 1;
      for (const b of draw.numbers) if (a !== b) co[a][b] += 1;
    }
  }
  return { draws: sample.length, freq, co };
}

export function pairLift(model: PairModel, a: number, b: number): number {
  if (a === b || model.freq[a] === 0 || model.freq[b] === 0 || model.draws === 0) return 0;
  const given = model.co[a][b] / model.freq[a];
  const base = model.freq[b] / model.draws;
  return base === 0 ? 0 : given / base - 1;
}

export function scoreNumbers(draws: TotoDraw[], end: number, lens: Lens): NumberScore[] {
  const sample = sliceWindow(draws, end, lens.window);
  const count = sample.length;
  const freq = Array(50).fill(0);
  const recency = Array(50).fill(0);
  const lastIndex = Array(50).fill(-1);
  const lambda = Math.LN2 / lens.halfLife;
  for (let i = 0; i < count; i += 1) {
    const weight = Math.exp(-lambda * (count - 1 - i));
    sample[i].numbers.forEach((n) => {
      freq[n] += 1;
      recency[n] += weight;
      lastIndex[n] = i;
    });
  }
  let maxFreq = 1;
  let maxRecency = 1;
  let maxGap = 1;
  const gaps = Array(50).fill(count);
  for (let n = 1; n <= 49; n += 1) {
    gaps[n] = lastIndex[n] < 0 ? count : count - 1 - lastIndex[n];
    maxFreq = Math.max(maxFreq, freq[n]);
    maxRecency = Math.max(maxRecency, recency[n]);
    maxGap = Math.max(maxGap, gaps[n]);
  }
  const expected = count * EXPECTED_MATCHES / 6;
  const scores: NumberScore[] = [];
  for (let n = 1; n <= 49; n += 1) {
    const recent = (lens.recent / 100) * (recency[n] / maxRecency);
    const frequent = (lens.frequent / 100) * (freq[n] / maxFreq);
    const overdue = (lens.overdue / 100) * (gaps[n] / maxGap);
    scores.push({
      n,
      weight: 0.04 + recent + frequent + overdue,
      freq: freq[n],
      expected,
      gap: gaps[n],
      lastDate: lastIndex[n] < 0 ? null : sample[lastIndex[n]].date,
      recency: recency[n],
    });
  }
  return scores;
}

function rankedPick(scores: NumberScore[], pick: number, pairs: PairModel | null, pairStrength: number): number[] {
  const chosen: number[] = [];
  const used = new Set<number>();
  for (let i = 0; i < pick; i += 1) {
    let bestN = 0;
    let bestW = -Infinity;
    for (const score of scores) {
      if (used.has(score.n)) continue;
      let weight = score.weight;
      if (pairs && pairStrength > 0 && chosen.length) {
        let lift = 0;
        for (const other of chosen) lift += pairLift(pairs, score.n, other);
        weight *= Math.max(0.05, 1 + (pairStrength / 100) * (lift / chosen.length));
      }
      if (weight > bestW || (weight === bestW && (bestN === 0 || score.n < bestN))) {
        bestW = weight;
        bestN = score.n;
      }
    }
    chosen.push(bestN);
    used.add(bestN);
  }
  return chosen.sort((a, b) => a - b);
}

export function shapeOk(numbers: number[]): boolean {
  if (numbers.length !== 6) return true;
  const odd = numbers.filter((n) => n % 2 === 1).length;
  const low = numbers.filter((n) => n <= 24).length;
  const sum = numbers.reduce((total, n) => total + n, 0);
  return odd >= 2 && odd <= 4 && low >= 2 && low <= 4 && sum >= 100 && sum <= 200;
}

export function mulberry32(seed: number): () => number {
  let state = seed >>> 0;
  return () => {
    state += 0x6d2b79f5;
    let t = state;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export function sampleBoard(
  scores: NumberScore[],
  pick: number,
  pairs: PairModel | null,
  pairStrength: number,
  rng: () => number,
  shape: boolean,
): number[] {
  const attempts = shape && pick === 6 ? 50 : 1;
  for (let attempt = 0; attempt < attempts; attempt += 1) {
    const chosen: number[] = [];
    const used = new Set<number>();
    while (chosen.length < pick) {
      let total = 0;
      const weights: { n: number; w: number }[] = [];
      for (const score of scores) {
        if (used.has(score.n)) continue;
        let weight = score.weight;
        if (pairs && pairStrength > 0 && chosen.length) {
          let lift = 0;
          for (const other of chosen) lift += pairLift(pairs, score.n, other);
          weight *= Math.max(0.05, 1 + (pairStrength / 100) * (lift / chosen.length));
        }
        weights.push({ n: score.n, w: weight });
        total += weight;
      }
      let cursor = rng() * total;
      let picked = weights[weights.length - 1].n;
      for (const item of weights) {
        cursor -= item.w;
        if (cursor <= 0) {
          picked = item.n;
          break;
        }
      }
      chosen.push(picked);
      used.add(picked);
    }
    chosen.sort((a, b) => a - b);
    if (!shape || shapeOk(chosen)) return chosen;
  }
  return rankedPick(scores, pick, pairs, pairStrength);
}

export function steadiestBoard(scores: NumberScore[], pick: number, pairs: PairModel | null, pairStrength: number): number[] {
  return rankedPick(scores, pick, pairs, pairStrength);
}

export function quickPick(pick: number, rng: () => number): number[] {
  const pool = Array.from({ length: 49 }, (_, i) => i + 1);
  for (let i = pool.length - 1; i > 0; i -= 1) {
    const j = Math.floor(rng() * (i + 1));
    [pool[i], pool[j]] = [pool[j], pool[i]];
  }
  return pool.slice(0, pick).sort((a, b) => a - b);
}

export function strongestPair(numbers: number[], pairs: PairModel): { a: number; b: number; lift: number } | null {
  let best: { a: number; b: number; lift: number } | null = null;
  for (let i = 0; i < numbers.length; i += 1) {
    for (let j = i + 1; j < numbers.length; j += 1) {
      const lift = pairLift(pairs, numbers[i], numbers[j]);
      if (!best || lift > best.lift) best = { a: numbers[i], b: numbers[j], lift };
    }
  }
  return best && best.lift > 0.05 ? best : null;
}

export function frequencyReport(draws: TotoDraw[]) {
  const freq = Array(50).fill(0);
  const additional = Array(50).fill(0);
  for (const draw of draws) {
    for (const n of draw.numbers) freq[n] += 1;
    additional[draw.additional] += 1;
  }
  const mean = draws.length * EXPECTED_MATCHES / 6;
  const sd = Math.sqrt(draws.length * (6 / 49) * (43 / 49));
  let outside = 0;
  let min = Infinity;
  let max = 0;
  let minN = 1;
  let maxN = 1;
  for (let n = 1; n <= 49; n += 1) {
    if (Math.abs(freq[n] - mean) > 2 * sd) outside += 1;
    if (freq[n] < min) {
      min = freq[n];
      minN = n;
    }
    if (freq[n] > max) {
      max = freq[n];
      maxN = n;
    }
  }
  let longestGap = -1;
  let longestN = 1;
  const seenAt = Array(50).fill(-1);
  draws.forEach((draw, index) => {
    for (const n of draw.numbers) seenAt[n] = index;
  });
  for (let n = 1; n <= 49; n += 1) {
    const gap = draws.length - 1 - seenAt[n];
    if (gap > longestGap) {
      longestGap = gap;
      longestN = n;
    }
  }
  return { freq, additional, mean, sd, outside, min, max, minN, maxN, longestGap, longestN };
}

export function walkForwardToto(draws: TotoDraw[]): StrategyReport[] {
  const start = 250;
  const specs: { id: string; label: string; detail: string; lens: Lens }[] = [
    {
      id: "recent",
      label: "Recent form",
      detail: "The six with the most weight in the last draws, half-life 30 draws.",
      lens: { recent: 100, frequent: 0, overdue: 0, pairs: 0, halfLife: 30, window: 0 },
    },
    {
      id: "frequent",
      label: "Long-run count",
      detail: "The six that had appeared most often before that draw.",
      lens: { recent: 0, frequent: 100, overdue: 0, pairs: 0, halfLife: 80, window: 0 },
    },
    {
      id: "overdue",
      label: "Longest gap",
      detail: "The six that had waited the longest since their previous appearance.",
      lens: { recent: 0, frequent: 0, overdue: 100, pairs: 0, halfLife: 80, window: 0 },
    },
    {
      id: "blend",
      label: "Default blend",
      detail: "Recent form, long-run count, gap, and pairs, using only draws already in the past.",
      lens: DEFAULT_LENS,
    },
  ];
  return specs.map(({ id, label, detail, lens }) => {
    let matches = 0;
    let anyPrize = 0;
    const groups = [0, 0, 0, 0, 0, 0, 0, 0];
    let tested = 0;
    for (let t = start; t < draws.length; t += 1) {
      const scores = scoreNumbers(draws, t, lens);
      const pairs = lens.pairs > 0 ? buildPairs(draws, t, lens.window) : null;
      const pick = rankedPick(scores, 6, pairs, lens.pairs);
      const group = gradeSix(pick, draws[t].numbers, draws[t].additional);
      matches += countMatches(pick, draws[t].numbers);
      if (group) {
        anyPrize += 1;
        groups[group] += 1;
      }
      tested += 1;
    }
    return { id, label, detail, tested, meanMatches: matches / tested, anyPrize, groups };
  });
}

export function digitWeights(draws: FourDDraw[], favourTop: number, halfLife: number): number[][] {
  const weights = Array.from({ length: 4 }, () => Array(10).fill(0));
  const lambda = Math.LN2 / halfLife;
  draws.forEach((draw, index) => {
    const recency = Math.exp(-lambda * (draws.length - 1 - index));
    const items: { num: string; top: boolean }[] = [
      { num: draw.first, top: true },
      { num: draw.second, top: true },
      { num: draw.third, top: true },
    ];
    for (const num of draw.starters) items.push({ num, top: false });
    for (const num of draw.consolations) items.push({ num, top: false });
    for (const item of items) {
      const category = item.top ? 1 : 1 - favourTop / 100;
      if (category <= 0) continue;
      for (let pos = 0; pos < 4; pos += 1) {
        const digit = item.num.charCodeAt(pos) - 48;
        if (digit >= 0 && digit <= 9) weights[pos][digit] += recency * category;
      }
    }
  });
  return weights;
}

export function modeNumber(weights: number[][]): string {
  let number = "";
  for (let pos = 0; pos < 4; pos += 1) {
    let best = 0;
    let bestWeight = -1;
    for (let digit = 0; digit < 10; digit += 1) {
      if (weights[pos][digit] > bestWeight) {
        bestWeight = weights[pos][digit];
        best = digit;
      }
    }
    number += String(best);
  }
  return number;
}

function sampleDigit(weights: number[], rng: () => number): number {
  const peak = Math.max(...weights, 1);
  let total = 0;
  const adjusted = weights.map((weight) => {
    const value = weight + peak * 0.03;
    total += value;
    return value;
  });
  let cursor = rng() * total;
  for (let digit = 0; digit < adjusted.length; digit += 1) {
    cursor -= adjusted[digit];
    if (cursor <= 0) return digit;
  }
  return adjusted.length - 1;
}

export function sampleFourD(weights: number[][], rng: () => number): string {
  return weights.map((column) => String(sampleDigit(column, rng))).join("");
}

export function quickFourD(rng: () => number): string {
  return Array.from({ length: 4 }, () => String(Math.floor(rng() * 10))).join("");
}

export function walkForward4d(draws: FourDDraw[]): FourDReport {
  const start = 500;
  const trail = 80;
  let trailingHits = 0;
  let firstHits = 0;
  let trailingExact = 0;
  let firstExact = 0;
  let tested = 0;
  const firstCounts = Array.from({ length: 4 }, () => Array(10).fill(0));
  const trailCounts = Array.from({ length: 4 }, () => Array(10).fill(0));
  for (let i = 0; i < start; i += 1) addDigits(firstCounts, draws[i].first, 1);
  for (let i = start - trail; i < start; i += 1) addFourDDigits(trailCounts, draws[i], 1);
  for (let t = start; t < draws.length; t += 1) {
    const trailingPick = modeNumber(trailCounts);
    const firstPick = modeNumber(firstCounts);
    const actual = draws[t].first;
    trailingHits += digitHits(trailingPick, actual);
    firstHits += digitHits(firstPick, actual);
    if (trailingPick === actual) trailingExact += 1;
    if (firstPick === actual) firstExact += 1;
    addDigits(firstCounts, actual, 1);
    addFourDDigits(trailCounts, draws[t], 1);
    addFourDDigits(trailCounts, draws[t - trail], -1);
    tested += 1;
  }
  return {
    tested,
    trailingMean: trailingHits / tested,
    firstPrizeMean: firstHits / tested,
    trailingExact,
    firstPrizeExact: firstExact,
    expectedDigits: 0.4,
  };
}

function addDigits(counts: number[][], num: string, sign: number): void {
  for (let pos = 0; pos < 4; pos += 1) counts[pos][num.charCodeAt(pos) - 48] += sign;
}

function addFourDDigits(counts: number[][], draw: FourDDraw, sign: number): void {
  addDigits(counts, draw.first, sign);
  addDigits(counts, draw.second, sign);
  addDigits(counts, draw.third, sign);
  for (const num of draw.starters) addDigits(counts, num, sign);
  for (const num of draw.consolations) addDigits(counts, num, sign);
}

function digitHits(guess: string, actual: string): number {
  let hits = 0;
  for (let i = 0; i < 4; i += 1) if (guess[i] === actual[i]) hits += 1;
  return hits;
}

export function indexFourD(draws: FourDDraw[]): Map<string, FourDHit[]> {
  const index = new Map<string, FourDHit[]>();
  const push = (num: string, draw: FourDDraw, hit: PrizeHit) => {
    const hits = index.get(num);
    const last = hits?.[hits.length - 1];
    if (last && last.draw === draw) last.hits.push(hit);
    else {
      const entry = { draw, hits: [hit] };
      if (hits) hits.push(entry);
      else index.set(num, [entry]);
    }
  };
  for (const draw of draws) {
    push(draw.first, draw, "first");
    push(draw.second, draw, "second");
    push(draw.third, draw, "third");
    for (const num of new Set(draw.starters)) push(num, draw, "starter");
    for (const num of new Set(draw.consolations)) push(num, draw, "consolation");
  }
  return index;
}

export function payout(hits: PrizeHit[], style: "big" | "small"): number {
  const table = style === "big" ? BIG_PRIZES : SMALL_PRIZES;
  return hits.reduce((total, hit) => total + table[hit], 0);
}

export function distinctPrizeCount(draw: FourDDraw): number {
  return new Set([draw.first, draw.second, draw.third, ...draw.starters, ...draw.consolations]).size;
}

export function jackpotCover(entry: EntryId): number {
  return entrySpec(entry).combos / TICKETS;
}
