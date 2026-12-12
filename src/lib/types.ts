export type TotoDraw = {
  draw: number;
  date: string;
  numbers: number[];
  additional: number;
  jackpot: number;
  shares: number[];
  winners: number[];
  cascade: boolean;
};

export type FourDDraw = {
  draw: number;
  date: string;
  first: string;
  second: string;
  third: string;
  starters: string[];
  consolations: string[];
};

export type NextDraw = {
  label?: string;
  time?: string;
  jackpot?: number | null;
};

export type AuditFormat = {
  format: string;
  draws: number;
  fromDraw: number | null;
  toDraw: number | null;
  fromDate: string | null;
  toDate: string | null;
};

export type AuditReport = {
  phase: number;
  icloud: string;
  fourdExcluded: boolean;
  drawCount: number;
  errorCount: number;
  issueCount: number;
  formats: AuditFormat[];
  current: AuditFormat;
};

export type ArchiveMeta = {
  toto: {
    fromDraw: number;
    toDraw: number;
    fromDate: string;
    toDate: string;
    count: number;
    feedUpdated: string;
    next: NextDraw;
    sources: string[];
  };
  fourd: {
    fromDraw: number;
    toDraw: number;
    fromDate: string;
    toDate: string;
    count: number;
    feedUpdated: string;
    next: NextDraw;
    sources: string[];
  };
};

export type EntryId = "ordinary" | "roll" | "s7" | "s8" | "s9" | "s10" | "s11" | "s12";

export type Lens = {
  recent: number;
  frequent: number;
  overdue: number;
  pairs: number;
  halfLife: number;
  window: number;
};

export type NumberScore = {
  n: number;
  weight: number;
  freq: number;
  expected: number;
  gap: number;
  lastDate: string | null;
  recency: number;
};

export type PairModel = {
  draws: number;
  freq: number[];
  co: number[][];
};

export type GradeSummary = {
  tested: number;
  winningDraws: number;
  groups: number[];
};

export type StrategyReport = {
  id: string;
  label: string;
  detail: string;
  tested: number;
  meanMatches: number;
  anyPrize: number;
  groups: number[];
};

export type FourDReport = {
  tested: number;
  trailingMean: number;
  firstPrizeMean: number;
  trailingExact: number;
  firstPrizeExact: number;
  expectedDigits: number;
};

export type PrizeHit = "first" | "second" | "third" | "starter" | "consolation";

export type FourDHit = {
  draw: FourDDraw;
  hits: PrizeHit[];
};
