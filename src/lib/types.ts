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

export type MatchSummary = {
  draws: number;
  meanMatches: number;
  ci95: number[];
  standardError: number;
  pBetterThanRandom: number;
  beatsRandom: boolean;
  histogram: number[];
};

export type ModelMetrics = MatchSummary & { logLoss: number };

export type ModelReport = {
  libraries: { scikitLearn: string; xgboost: string };
  features: string[];
  split: {
    train: DrawSpan;
    validation: DrawSpan;
    test: DrawSpan;
  };
  chosen: {
    randomForestDepth: number;
    xgboostDepth: number;
    trees: number;
    randomForestWeight: number;
    xgboostWeight: number;
    selection: string;
  };
  baseline: {
    expectedMatches: number;
    logLoss: number;
    histogram: number[];
    note: string;
  };
  holdout: {
    train: ModelTrio;
    validation: ModelTrio;
    test: ModelTrio;
  };
  primary: ModelMetrics & { model: string; sentence: string };
  importance: { randomForest: FeatureShare[]; xgboost: FeatureShare[] };
  calibration: { meanScore: number; observedRate: number; count: number }[];
  xgboostLoss: { train: number[]; validation: number[] };
  walkForward: MatchSummary & {
    blocks: (DrawSpan & { meanMatches: number; randomForestWeight: number })[];
    note: string;
  };
  synthetic: { testMeanMatches: number; pBetterThanRandom: number; note: string };
  records: { draw: number; date: string; picks: number[]; actual: number[]; matches: number }[];
  next: {
    trainedThroughDraw: number;
    trainedThroughDate: string;
    numbers: number[];
    scores: { number: number; randomForest: number; xgboost: number; ensemble: number }[];
    scoreSpread: number;
    randomForestWeight: number;
    xgboostWeight: number;
    note: string;
  };
};

export type DrawSpan = {
  fromDraw: number;
  toDraw: number;
  fromDate: string;
  toDate: string;
  draws: number;
};

export type ModelTrio = {
  randomForest: ModelMetrics;
  xgboost: ModelMetrics;
  ensemble: ModelMetrics;
};

export type FeatureShare = { feature: string; share: number };

export type PatternTest = {
  name: string;
  rawP: number;
  adjustedP: number;
  survives: boolean;
};

export type Investigation = {
  advantageFound: boolean;
  defaultGenerator: "uniform" | "ensemble";
  conclusion: string;
  simulations: number;
  reserved: DrawSpan & { note: string };
  patterns: {
    draws: number;
    family: PatternTest[];
    anySurvives: boolean;
    pairs: ComboCount[];
    pairExpected: number;
    triplets: ComboCount[];
    tripletExpected: number;
    frequencyChiSquare: { statistic: number; analyticP: number; monteCarloP: number };
    entropyBits: number;
    uniformEntropyBits: number;
    strongestSpectrum: {
      number: number;
      periodDraws: number | null;
      share: number;
      simulations?: number;
      rawP?: number;
      mondayHits?: string;
      thursdayHits?: string;
    };
    sumLag1: number;
    note: string;
  };
  limitations: {
    leakageCheckPassed: boolean;
    matchStandardError: number;
    constantValidationLogLoss: number;
    trainMatches: number;
    validationMatches: number;
    testMatches: number;
    ablation: AblationRow[];
    windows: WindowRow[];
    complexity: ComplexityRow[];
    stability: StabilityRow[];
    calibration: { meanScore: number; observedRate: number; count: number }[];
    note: string;
  };
  comparison: {
    existingDefault: string;
    updatedDefault: string;
    modelsRefitOnReservedDraws: boolean;
    randomForestTest: number;
    xgboostTest: number;
    ensembleTest: number;
    uniform: number;
    walkForward: number;
    synthetic: number;
  };
};

export type ComboCount = {
  numbers: number[];
  count: number;
  expected: number;
  rawP: number;
  bonferroniP: number;
};

export type AblationRow = {
  feature: string;
  model: string;
  validationLogLoss: number;
  deltaLogLoss: number;
  validationMatches: number;
};

export type WindowRow = {
  trainingDraws: number;
  model: string;
  validationLogLoss: number;
  validationMatches: number;
};

export type ComplexityRow = {
  model: string;
  depth: number;
  validationLogLoss: number;
  validationMatches: number;
};

export type GeneratorOption = {
  id: string;
  name: string;
  version: string;
  kind: "validated" | "experimental";
  deterministic: boolean;
  numbers: number[] | null;
  source: "shuffle" | "trained-model";
  screeningMatches: number | null;
  logLoss: number | null;
  adjustedP: number | null;
  highestScreeningMatch: boolean;
  status: string;
};

export type Generators = {
  trainedThroughDraw: number;
  trainedThroughDate: string;
  reserved: { fromDraw: number; toDraw: number; scored: boolean };
  note: string;
  options: GeneratorOption[];
};

export type OptimisedScreen = {
  matches: number;
  ci95: number[];
  logLoss: number;
  brier: number;
  draws: number;
};

export type OptimisationModel = {
  name: string;
  status: string;
  parameters: Record<string, number | string | number[]>;
  walkForwardLogLoss: number;
  inSampleLogLoss: number;
  gap: number;
  flatLogLoss: number;
  reason: string | null;
  screen: OptimisedScreen | null;
};

export type Optimisation = {
  primaryMetric: string;
  primaryMetricNote: string;
  rules: { minimumLogLossGain: number; maximumOverfitGap: number };
  conclusion: string;
  defaultGenerator: "uniform" | "ensemble";
  independentAdvantage: boolean;
  screening: { fromDraw: number; toDraw: number; note: string };
  reserved: { fromDraw: number; toDraw: number; note: string };
  sumToSix: { meanAbsoluteErrorBefore: number; meanAbsoluteErrorAfter: number };
  calibration: { applied: boolean; note: string };
  benchmarks: {
    name: string;
    publishedMatches: number;
    publishedLogLoss: number;
    recomputed: OptimisedScreen | null;
  }[];
  models: OptimisationModel[];
  stability: { fromDraw: number; toDraw: number; matches: number; ci95: number[]; logLoss: number; brier: number; usedForSelection: boolean }[];
  changePointSensitivity: { fraction: number; pValue: number; cutAt: number; shiftUsed: boolean }[];
  forecast: {
    recordedAfterDraw: number;
    note: string;
    rows: { name: string; status: string; numbers: number[] | null; note: string; probabilitySum?: number }[];
  };
};

export type LeaderRow = {
  name: string;
  role: "benchmark" | "experiment";
  hypothesis: string;
  detail: string;
  screeningMatches: number;
  screeningLogLoss: number;
  earlierMatches: number;
  optimisticFit: boolean;
  ci95: number[];
  rawP: number | null;
  adjustedP: number | null;
  survives: boolean;
  lockedTest: number | null;
  lockedP: number | null;
};

export type Leaderboard = {
  baseline: number;
  standardError: number;
  conclusion: string;
  defaultGenerator: "uniform" | "ensemble";
  anySurvives: boolean;
  screening: { fromDraw: number; toDraw: number; draws: number; note: string };
  reserved: { fromDraw: number; toDraw: number; note: string };
  rows: LeaderRow[];
};

export type StabilityRow = {
  fromDraw: number;
  toDraw: number;
  fromDate: string;
  toDate: string;
  draws: number;
  meanMatches: number;
  logLoss: number;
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
