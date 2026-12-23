// Pure helpers for the model comparison tab. They only count, rank and bucket what the backend returned:
// no scoring, and no score is ever read, because each model's score lives on its own scale.
import type { BandPosition, ModelId, RecommendedProblem } from './types';

export interface ModelList {
  model: ModelId;
  items: RecommendedProblem[];
}

export interface RankRow {
  problem: RecommendedProblem;
  /** 1-based position of the problem in each model's list; a model that did not recommend it has no entry. */
  ranks: Partial<Record<ModelId, number>>;
  count: number;
}

/** One row per distinct problem. Problems shared by more models come first, then the better best rank. */
export function buildRankRows(lists: ModelList[]): RankRow[] {
  const rows = new Map<string, RankRow>();
  for (const list of lists) {
    list.items.forEach((problem, index) => {
      const row = rows.get(problem.problem_id) ?? { problem, ranks: {}, count: 0 };
      row.ranks[list.model] = index + 1;
      row.count += 1;
      rows.set(problem.problem_id, row);
    });
  }
  const best = (row: RankRow) => Math.min(...Object.values(row.ranks).filter((r): r is number => r !== undefined));
  return [...rows.values()].sort((a, b) => b.count - a.count || best(a) - best(b) || a.problem.problem_id.localeCompare(b.problem.problem_id));
}

export interface PairOverlap {
  a: ModelId;
  b: ModelId;
  shared: number;
  /** Size of the smaller list: the most two lists can share. */
  possible: number;
}

export function pairOverlaps(lists: ModelList[]): PairOverlap[] {
  const pairs: PairOverlap[] = [];
  for (let i = 0; i < lists.length; i += 1) {
    for (let j = i + 1; j < lists.length; j += 1) {
      const ids = new Set(lists[i].items.map((p) => p.problem_id));
      pairs.push({
        a: lists[i].model,
        b: lists[j].model,
        shared: lists[j].items.filter((p) => ids.has(p.problem_id)).length,
        possible: Math.min(lists[i].items.length, lists[j].items.length),
      });
    }
  }
  return pairs;
}

export interface OverlapSummary {
  inAll: number;
  union: number;
  /** Problems only one model recommends, per model. */
  only: Partial<Record<ModelId, number>>;
}

export function overlapSummary(rows: RankRow[], lists: ModelList[]): OverlapSummary {
  const only: Partial<Record<ModelId, number>> = {};
  for (const list of lists) only[list.model] = 0;
  let inAll = 0;
  for (const row of rows) {
    if (row.count === lists.length) inAll += 1;
    if (row.count === 1) {
      const owner = lists.find((l) => row.ranks[l.model] !== undefined);
      if (owner) only[owner.model] = (only[owner.model] ?? 0) + 1;
    }
  }
  return { inAll, union: rows.length, only };
}

export interface DifficultySummary {
  model: ModelId;
  total: number;
  rated: number;
  unrated: number;
  min: number | null;
  max: number | null;
  median: number | null;
  /** Count per bucket index (bucket i covers [axis.start + i*size, axis.start + (i+1)*size)). */
  buckets: number[];
  band: Record<Exclude<BandPosition, null> | 'unknown', number>;
}

export interface DifficultyAxis {
  size: number;
  start: number;
  count: number;
}

const MAX_BUCKETS = 14;
const BUCKET_SIZES = [100, 200, 400, 800];

/** One shared rating axis for every model, with the smallest bucket size that keeps the chart readable. */
export function difficultyAxis(lists: ModelList[]): DifficultyAxis | null {
  const ratings = lists.flatMap((l) => l.items.map((p) => p.rating)).filter((r): r is number => r !== null);
  if (ratings.length === 0) return null;
  const low = Math.min(...ratings);
  const high = Math.max(...ratings);
  let axis: DifficultyAxis | null = null;
  for (const size of BUCKET_SIZES) {
    const start = Math.floor(low / size) * size;
    axis = { size, start, count: Math.floor(high / size) - Math.floor(low / size) + 1 };
    if (axis.count <= MAX_BUCKETS) break;
  }
  return axis;
}

function median(values: number[]): number | null {
  if (values.length === 0) return null;
  const sorted = [...values].sort((a, b) => a - b);
  const mid = sorted.length >> 1;
  return sorted.length % 2 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2;
}

export function summarizeDifficulty(list: ModelList, axis: DifficultyAxis | null): DifficultySummary {
  const ratings = list.items.map((p) => p.rating).filter((r): r is number => r !== null);
  const buckets = new Array<number>(axis?.count ?? 0).fill(0);
  if (axis) for (const r of ratings) buckets[Math.floor((r - axis.start) / axis.size)] += 1;
  const band = { below: 0, within: 0, above: 0, unknown: 0 };
  for (const p of list.items) band[p.band_position ?? 'unknown'] += 1;
  return {
    model: list.model,
    total: list.items.length,
    rated: ratings.length,
    unrated: list.items.length - ratings.length,
    min: ratings.length ? Math.min(...ratings) : null,
    max: ratings.length ? Math.max(...ratings) : null,
    median: median(ratings),
    buckets,
    band,
  };
}
