// JSON contract of the local demo API (design spec §5.3, §5.6). Field names mirror the backend.

export type ContextId = 'temporal' | 'random_ac';
export type ModelId = 'hybrid' | 'als' | 'bpr' | 'time_bpr' | 'time_als' | 'content' | 'popularity';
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

export type ComponentId = 'cf' | 'topics' | 'difficulty';

/**
 * One component of an item's score, as computed by the backend.
 * `value` is on the component's own scale (Hybrid/Content: 0-1; plain CF: the raw model score, unscaled).
 * `weight` is the configured weight; `applied_weight` is the share actually used after unavailable components are
 * dropped and the rest renormalised; `contribution` = applied_weight * value, so contributions add up to the score.
 */
export interface ScoreComponent {
  id: ComponentId;
  value: number | null;
  weight: number | null;
  applied_weight: number | null;
  contribution: number | null;
  // cf
  transform?: 'percentile' | 'minmax' | null;
  raw_score?: number | null;
  cold_item?: boolean;
  // topics
  matched?: { tag: string; share: number }[];
  // difficulty
  gap?: number | null;
  band_low?: number;
  band_high?: number;
  tau?: number;
  distance?: number | null;
}

export interface ScoreBreakdown {
  /** hybrid: CF + Topics + Difficulty; cf: raw CF score only; content: Content fallback (Topics + Difficulty). */
  model: 'hybrid' | 'cf' | 'content';
  score: number | null;
  components: ScoreComponent[];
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
  /** Null for the generic list. */
  breakdown: ScoreBreakdown | null;
}

/** Gap bounds: a problem is within the band when low <= rating - proficiency <= high. */
export interface ChallengeBand {
  low: number;
  high: number;
}

export interface ProfileSkill {
  tag: string;
  /** Smoothed tag-level proficiency (rating proxy). Not reliable when `sufficient` is false. */
  value: number;
  /** Evidence weight: accepted rated problems split across their tags. */
  evidence: number;
  sufficient: boolean;
}

export interface ProfileTopic {
  tag: string;
  /** Fraction (0-1) of the user's attempted-problem tag mass; interest, not ability. */
  share: number;
}

export interface RatingBucket {
  /** Lower bound of a rating bucket, e.g. 1200 covers 1200-1299. */
  rating: number;
  count: number;
}

/** Cutoff profile summary from the backend (display only; the frontend never recomputes scoring). */
export interface UserProfile {
  global_proficiency: number | null;
  counts: {
    accepted: number;
    attempted: number;
    attempted_not_accepted: number;
    accepted_rated: number;
    accepted_unrated: number;
  };
  skills: ProfileSkill[];
  skill_tags: { sufficient: number; insufficient: number };
  topic_preferences: ProfileTopic[];
  topic_other_share: number | null;
  rating_distribution: { bucket_size: number; buckets: RatingBucket[] };
  estimator: {
    quantile: number;
    window: string;
    min_evidence: number;
    tag_min_evidence: number;
    skill_smoothing_strength: number;
  };
  flags: string[];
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
  /** Null for the generic list and for handles outside the bundle. */
  profile: UserProfile | null;
}
