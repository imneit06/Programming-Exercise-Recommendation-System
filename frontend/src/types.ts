// JSON contract of the local demo API (design spec §5.3, §5.6). Field names mirror the backend.

export type ContextId = 'temporal' | 'random_ac';
export type ModelId = 'hybrid' | 'als' | 'bpr';
export type ResultMode = 'personalized' | 'fallback' | 'unavailable_offline' | 'generic_fallback';
export type BandPosition = 'below' | 'within' | 'above' | null;
export type ReasonCode = 'cf' | 'topics' | 'difficulty';

export interface ModelInfo {
  id: ModelId;
  label: string;
  description: string;
}

/** Sample users are shown by an anonymous code and a history group, never by their real handle. */
export interface SampleUser {
  sample_id: string;
  label: string;
  group: string;
}

export interface DemoContext {
  id: ContextId;
  label: string;
  description: string;
  /** ISO 8601 UTC timestamp of the history the context uses. */
  data_as_of: string;
  models: ModelInfo[];
  default_model: ModelId;
  samples: SampleUser[];
}

export interface DemoInfo {
  bundle_id: string;
  contexts: DemoContext[];
  tags: string[];
  rating_range: { min: number; max: number };
}

/** Exactly one of handle / sample_id; neither means the generic (non-personalized) list. */
export interface RecommendationRequest {
  context: ContextId;
  model: ModelId;
  handle?: string;
  sample_id?: string;
  k: number;
  tags?: string[];
  rating_min?: number;
  rating_max?: number;
}

export interface RecommendedProblem {
  problem_id: string;
  name: string;
  tags: string[];
  rating: number | null;
  url: string;
  score_source: string;
  reasons: ReasonCode[];
  /** Rating minus the user's tag-level proficiency (not the overall estimate); null when either is missing. */
  gap: number | null;
  band_position: BandPosition;
}

/** Gap bounds: a problem is within the band when low <= rating - proficiency <= high. */
export interface ChallengeBand {
  low: number;
  high: number;
}

export interface RecommendationResponse {
  result_mode: ResultMode;
  context: ContextId;
  model: ModelId;
  data_as_of: string;
  fallback_flags: string[];
  candidates_after_filter: number;
  proficiency_estimate: number | null;
  challenge_band: ChallengeBand | null;
  items: RecommendedProblem[];
}
