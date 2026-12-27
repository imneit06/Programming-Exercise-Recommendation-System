// FIXTURE ONLY: synthetic data for `npm run dev:mock`. Not Codeforces data, not model output.
// It imitates the API contract so the UI can be built before the real bundle exists (P11).
// Scenarios: samples A/B/C per tab (much history / little history / no user factor), handle "demo_user"
// is in the dataset, any other valid handle is out of dataset, handle "loi_bundle" returns 503.
// ALS answers ~1.2 s slower than the others so that switching ALS -> Hybrid exercises the stale-response guard.
import type {
  BandPosition, ContextId, DemoInfo, ModelId, ReasonCode, RecommendationRequest, RecommendationResponse,
  RecommendedProblem, ScoreBreakdown, ScoreComponent, UserProfile,
} from '../types';

const TAGS = ['implementation', 'math', 'greedy', 'dp', 'data structures', 'brute force', 'constructive algorithms',
  'graphs', 'sortings', 'binary search', 'strings', 'number theory', 'trees', 'two pointers'];

interface Problem { problem_id: string; name: string; tags: string[]; rating: number | null; url: string }

const PROBLEMS: Problem[] = Array.from({ length: 80 }, (_, i) => {
  const contest = 1900 + i;
  const index = 'ABCDE'[i % 5];
  return {
    problem_id: `${contest}${index}`,
    name: `Bài mẫu ${i + 1}`,
    tags: [TAGS[i % TAGS.length], TAGS[(i * 3 + 1) % TAGS.length]].filter((t, j, all) => all.indexOf(t) === j).slice(0, 1 + (i % 2)),
    rating: i % 17 === 5 ? null : 800 + ((i * 7) % 17) * 100,
    url: `https://codeforces.com/problemset/problem/${contest}/${index}`,
  };
});

interface MockUser { proficiency: number | null; favorite: string[]; flags: string[]; factor: boolean }

const USERS: Record<string, MockUser> = {
  A: { proficiency: 1700, favorite: ['dp', 'graphs'], flags: [], factor: true },
  B: { proficiency: 1200, favorite: ['implementation'], flags: [], factor: true },
  C: { proficiency: null, favorite: ['math'], flags: ['missing_user_factor', 'no_proficiency'], factor: false },
  demo_user: { proficiency: 1500, favorite: ['greedy', 'math'], flags: [], factor: true },
};

const ESTIMATOR = { quantile: 0.9, window: 'all', min_evidence: 5, tag_min_evidence: 2, skill_smoothing_strength: 5 };

function mockProfile(user: MockUser): UserProfile {
  if (user.proficiency === null) {
    return {
      global_proficiency: null, counts: { accepted: 2, attempted: 4, attempted_not_accepted: 2, accepted_rated: 1, accepted_unrated: 1 },
      skills: [], skill_tags: { sufficient: 0, insufficient: 0 },
      topic_preferences: [{ tag: 'math', share: 0.6 }, { tag: 'implementation', share: 0.4 }], topic_other_share: 0,
      rating_distribution: { bucket_size: 100, buckets: [{ rating: 800, count: 1 }] }, estimator: ESTIMATOR, flags: ['no_global_proficiency'],
    };
  }
  const base = user.proficiency;
  const tags = [...user.favorite, ...TAGS.filter((t) => !user.favorite.includes(t))].slice(0, 9);
  const skills = tags.map((tag, i) => ({
    tag, value: Math.round(base + 250 - i * 90), evidence: Math.round((9 - i) * 0.9 * 100) / 100, sufficient: i < 6,
  }));
  const interest = [0.24, 0.18, 0.14, 0.11, 0.08, 0.06];
  const buckets = Array.from({ length: 11 }, (_, i) => ({ rating: 800 + i * 100, count: Math.max(0, Math.round(18 - Math.abs(i - 3) * 4 - (base < 1500 ? i : 0))) }));
  const accepted = buckets.reduce((sum, b) => sum + b.count, 0) + 3;
  return {
    global_proficiency: base,
    counts: { accepted, attempted: accepted + 14, attempted_not_accepted: 14, accepted_rated: accepted - 3, accepted_unrated: 3 },
    skills, skill_tags: { sufficient: 6, insufficient: 6 },
    topic_preferences: interest.map((share, i) => ({ tag: tags[i], share })), topic_other_share: Math.round((1 - interest.reduce((a, b) => a + b, 0)) * 10000) / 10000,
    rating_distribution: { bucket_size: 100, buckets }, estimator: ESTIMATOR, flags: [],
  };
}

const SAMPLES: Record<ContextId, Record<string, string>> = {
  temporal: { 'tmp-a': 'A', 'tmp-b': 'B', 'tmp-c': 'C' },
  random_ac: { 'rnd-a': 'A', 'rnd-b': 'B', 'rnd-c': 'C' },
};

const BAND: Record<ContextId, { low: number; high: number }> = {
  temporal: { low: 0, high: 200 },
  random_ac: { low: 0, high: 400 },
};

const AS_OF: Record<ContextId, string> = {
  temporal: '2025-07-01T00:00:00Z',
  random_ac: '2025-07-01T00:00:00Z',
};

const MODELS = [
  { id: 'hybrid' as const, label: 'Hybrid', description: 'Cân bằng khả năng giải được với độ khó vừa thử thách.' },
  { id: 'als' as const, label: 'ALS', description: 'Ưu tiên bài người có lịch sử tương tự đã giải.' },
  { id: 'bpr' as const, label: 'BPR-MF', description: 'Ưu tiên bài người có lịch sử tương tự đã giải.' },
];

const INFO: DemoInfo = {
  bundle_id: 'mock-fixture',
  contexts: [
    {
      id: 'temporal', label: 'Temporal', data_as_of: AS_OF.temporal, models: MODELS, default_model: 'hybrid',
      description: 'Model học trên lịch sử trước mốc dữ liệu; gợi ý bài chưa Accepted tại mốc đó.',
      samples: [
        { sample_id: 'tmp-a', label: 'User mẫu A', group: 'lịch sử nhiều' },
        { sample_id: 'tmp-b', label: 'User mẫu B', group: 'lịch sử ít' },
        { sample_id: 'tmp-c', label: 'User mẫu C', group: 'chưa có user factor' },
      ],
    },
    {
      id: 'random_ac', label: 'Random AC', data_as_of: AS_OF.random_ac, models: MODELS, default_model: 'hybrid',
      description: 'Model học trên 85% bài Accepted chọn ngẫu nhiên; danh sách loại mọi bài đã Accepted.',
      samples: [
        { sample_id: 'rnd-a', label: 'User mẫu A', group: 'lịch sử nhiều' },
        { sample_id: 'rnd-b', label: 'User mẫu B', group: 'lịch sử ít' },
        { sample_id: 'rnd-c', label: 'User mẫu C', group: 'chưa có user factor' },
      ],
    },
  ],
  tags: TAGS,
  rating_range: { min: 800, max: 3500 },
};

function hash(text: string): number {
  let h = 2166136261;
  for (let i = 0; i < text.length; i += 1) h = Math.imul(h ^ text.charCodeAt(i), 16777619);
  return (h >>> 0) / 4294967295;
}

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
}

function error(status: number, message: string): Response {
  return json({ error: { code: status === 503 ? 'bundle_unavailable' : 'invalid_request', message } }, status);
}

// Fixture uses the overall proficiency; the real API uses the user's tag-level proficiency.
function gapOf(rating: number | null, proficiency: number | null): number | null {
  return rating === null || proficiency === null ? null : rating - proficiency;
}

function position(gap: number | null, band: { low: number; high: number }): BandPosition {
  if (gap === null) return null;
  return gap < band.low ? 'below' : gap > band.high ? 'above' : 'within';
}

const MOCK_WEIGHTS = [0.4, 0.3, 0.3];

// Fixture breakdown: same shape as the backend's, but the numbers are invented, not model output.
function mockBreakdown(key: string, model: ModelId | 'content', p: Problem, user: MockUser, gap: number | null,
  band: { low: number; high: number }): ScoreBreakdown {
  if (model === 'als' || model === 'bpr') {
    const raw = Math.round((hash(`${key}|${model}|${p.problem_id}`) * 4 - 1) * 1000) / 1000;
    return { model: 'cf', score: raw, components: [{ id: 'cf', value: raw, weight: null, applied_weight: null, contribution: null, transform: null, raw_score: raw, cold_item: false }] };
  }
  const matched = p.tags.filter((t) => user.favorite.includes(t)).map((tag) => ({ tag, share: 0.15 }));
  const topics = user.favorite.length === 0 ? null : matched.length ? 0.4 + 0.1 * matched.length : 0;
  const distance = gap === null ? null : Math.max(band.low - gap, gap - band.high, 0);
  const difficulty = distance === null ? null : Math.exp(-distance / 100);
  const cf = model === 'hybrid' && user.factor ? Math.round(hash(`${key}|cf|${p.problem_id}`) * 100) / 100 : null;
  const values = model === 'hybrid' ? [cf, topics, difficulty] : [null, topics, difficulty];
  const weights = model === 'hybrid' ? MOCK_WEIGHTS : [0, 0.5, 0.5];
  const total = values.reduce<number>((sum, v, i) => (v === null ? sum : sum + weights[i]), 0);
  const ids = ['cf', 'topics', 'difficulty'] as const;
  const components: ScoreComponent[] = ids.map((id, i) => {
    const value = values[i];
    const applied = value === null || total === 0 ? 0 : weights[i] / total;
    const base = { id, value, weight: weights[i], applied_weight: applied, contribution: value === null ? null : applied * value };
    if (id === 'cf') return { ...base, transform: 'percentile' as const, raw_score: null, cold_item: false };
    if (id === 'topics') return { ...base, matched };
    return { ...base, gap, band_low: band.low, band_high: band.high, tau: 100, distance };
  }).filter((c) => model === 'hybrid' || c.id !== 'cf');
  return { model: model === 'hybrid' ? 'hybrid' : 'content', score: components.reduce((sum, c) => sum + (c.contribution ?? 0), 0), components };
}

function respond(req: RecommendationRequest): Response {
  if (!(req.context in SAMPLES) || !MODELS.some((m) => m.id === req.model)) return error(422, 'context hoặc model không hợp lệ.');
  if (!Number.isInteger(req.k) || req.k < 1 || req.k > 10) return error(422, 'k phải nằm trong 1–10.');
  if (req.handle === 'loi_bundle') return error(503, 'Bundle demo không khớp checksum (giả lập).');
  const band = BAND[req.context];
  const base = { context: req.context, model: req.model, data_as_of: AS_OF[req.context] };
  const filtered = PROBLEMS.filter((p) => (!req.tags?.length || req.tags.some((t) => p.tags.includes(t)))
    && (req.rating_min === undefined || (p.rating !== null && p.rating >= req.rating_min))
    && (req.rating_max === undefined || (p.rating !== null && p.rating <= req.rating_max)));

  const key = req.sample_id ? SAMPLES[req.context][req.sample_id] : req.handle;
  if (req.sample_id && !key) return error(422, 'sample_id không thuộc tab này.');
  if (!req.sample_id && !req.handle) {
    const items = [...filtered].sort((a, b) => hash(a.problem_id) - hash(b.problem_id)).slice(0, req.k)
      .map((p): RecommendedProblem => ({ ...p, score_source: 'popularity', reasons: [], gap: null, band_position: null, breakdown: null }));
    return json({ ...base, result_mode: 'generic_fallback', fallback_flags: [], candidates_after_filter: filtered.length,
      proficiency_estimate: null, challenge_band: null, items, profile: null } satisfies RecommendationResponse);
  }
  const user = key ? USERS[key] : undefined;
  if (!user) {
    return json({ ...base, result_mode: 'unavailable_offline', fallback_flags: [], candidates_after_filter: 0,
      proficiency_estimate: null, challenge_band: null, items: [], profile: null } satisfies RecommendationResponse);
  }
  const unsolved = filtered.filter((p) => hash(`${key}|${req.context}|${p.problem_id}`) > 0.25);
  // Like the backend: a cold user gets Content under ALS/BPR, but stays on Hybrid (without CF) under Hybrid.
  const model: ModelId | 'content' = user.factor || req.model === 'hybrid' ? req.model : 'content';
  const scored = unsolved.map((p) => {
    const gap = gapOf(p.rating, user.proficiency);
    const pos = position(gap, band);
    let score = hash(`${key}|${model}|${p.problem_id}`);
    if (model === 'hybrid' && pos === 'within') score += 0.8;
    if ((model === 'als' || model === 'bpr') && pos === 'below') score += 0.8;
    const reasons: ReasonCode[] = model === 'content' ? ['topics'] : ['cf'];
    if (model === 'hybrid' && p.tags.some((t) => user.favorite.includes(t))) reasons.push('topics');
    if (model === 'hybrid' && pos === 'within') reasons.push('difficulty');
    return { problem: { ...p, score_source: user.factor ? model : model === 'hybrid' ? 'hybrid_available_06' : 'user_fallback_content', reasons, gap, band_position: pos,
      breakdown: mockBreakdown(key ?? '', model, p, user, gap, band) } satisfies RecommendedProblem, score };
  });
  scored.sort((a, b) => b.score - a.score || a.problem.problem_id.localeCompare(b.problem.problem_id));
  return json({
    ...base, result_mode: user.factor ? 'personalized' : 'fallback', fallback_flags: user.flags,
    candidates_after_filter: unsolved.length, proficiency_estimate: user.proficiency,
    challenge_band: user.proficiency === null ? null : band, items: scored.slice(0, req.k).map((s) => s.problem),
    profile: mockProfile(user),
  } satisfies RecommendationResponse);
}

function delay(ms: number, signal?: AbortSignal | null): Promise<void> {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) return reject(new DOMException('Aborted', 'AbortError'));
    const timer = setTimeout(resolve, ms);
    signal?.addEventListener('abort', () => {
      clearTimeout(timer);
      reject(new DOMException('Aborted', 'AbortError'));
    }, { once: true });
  });
}

export async function mockFetch(path: string, init: RequestInit): Promise<Response> {
  if (path === '/api/demo') {
    await delay(300, init.signal);
    return json(INFO);
  }
  if (path === '/api/recommendations' && init.method === 'POST') {
    const req = JSON.parse(String(init.body)) as RecommendationRequest;
    await delay(req.model === 'als' ? 1500 : 300, init.signal);
    return respond(req);
  }
  return error(422, 'Đường dẫn không tồn tại trong API giả.');
}
