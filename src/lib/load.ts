import totoRaw from "../data/toto.json";
import fourdRaw from "../data/fourd.json";
import metaJson from "../data/meta.json";
import auditJson from "../data/audit.json";
import modelJson from "../data/model_report.json";
import investigationJson from "../data/investigation.json";
import leaderboardJson from "../data/leaderboard.json";
import optimisationJson from "../data/optimisation.json";
import generatorsJson from "../data/generators.json";
import type { ArchiveMeta, AuditReport, FourDDraw, Generators, Investigation, Leaderboard, ModelReport, Optimisation, TotoDraw } from "./types";

type TotoRow = [number, string, number[], number, number, number[], number[], number];
type FourRow = [number, string, string, string, string, string[], string[]];

export type Archive = {
  toto: TotoDraw[];
  fourd: FourDDraw[];
  meta: ArchiveMeta;
  audit: AuditReport;
  model: ModelReport;
  investigation: Investigation;
  leaderboard: Leaderboard;
  optimisation: Optimisation;
  generators: Generators;
};

export function loadArchive(): Archive {
  const toto = (totoRaw as TotoRow[]).map((row) => ({
    draw: row[0],
    date: row[1],
    numbers: row[2],
    additional: row[3],
    jackpot: row[4],
    shares: row[5],
    winners: row[6],
    cascade: row[7] === 1,
  }));
  const fourd = (fourdRaw as FourRow[]).map((row) => ({
    draw: row[0],
    date: row[1],
    first: row[2],
    second: row[3],
    third: row[4],
    starters: row[5],
    consolations: row[6],
  }));
  return {
    toto,
    fourd,
    meta: metaJson as ArchiveMeta,
    audit: auditJson as AuditReport,
    model: modelJson as ModelReport,
    investigation: investigationJson as Investigation,
    leaderboard: leaderboardJson as Leaderboard,
    optimisation: optimisationJson as unknown as Optimisation,
    generators: generatorsJson as unknown as Generators,
  };
}
