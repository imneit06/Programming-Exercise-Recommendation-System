import { useEffect, useMemo, useState } from 'react';
import { ApiError, isAbort, postRecommendations } from './api';
import type { ModelId, RecommendationRequest, RecommendationResponse } from './types';

export type ComparisonEntry =
  | { status: 'loading' }
  | { status: 'success'; data: RecommendationResponse }
  | { status: 'error'; error: ApiError };

/** Everything in a request except the model: the comparison sends this same body once per selected model. */
export type ComparisonBase = Omit<RecommendationRequest, 'model'>;

/**
 * Fetches one recommendation list per selected model with an otherwise identical request, so user, split, filters and K
 * are shared by construction. Nothing is fetched until `enabled`, and finished lists are cached per request + model, so
 * changing the selection or revisiting the tab does not call the API again.
 */
export function useModelComparison(base: ComparisonBase, models: ModelId[], enabled: boolean) {
  const [cache, setCache] = useState<Record<string, ComparisonEntry>>({});
  const [attempt, setAttempt] = useState(0);
  const baseKey = JSON.stringify(base);
  const modelKey = models.join('|');

  useEffect(() => {
    if (!enabled) return undefined;
    const controller = new AbortController();
    const wanted = (modelKey ? (modelKey.split('|') as ModelId[]) : []).filter((m) => cache[`${baseKey}#${m}`]?.status !== 'success');
    if (wanted.length === 0) return undefined;
    setCache((current) => {
      const next = { ...current };
      for (const m of wanted) next[`${baseKey}#${m}`] = { status: 'loading' };
      return next;
    });
    for (const model of wanted) {
      const key = `${baseKey}#${model}`;
      postRecommendations({ ...(JSON.parse(baseKey) as ComparisonBase), model }, controller.signal).then(
        (data) => {
          if (!controller.signal.aborted) setCache((current) => ({ ...current, [key]: { status: 'success', data } }));
        },
        (error: unknown) => {
          if (controller.signal.aborted || isAbort(error)) return;
          const apiError = error instanceof ApiError ? error : new ApiError('server', String(error));
          setCache((current) => ({ ...current, [key]: { status: 'error', error: apiError } }));
        },
      );
    }
    return () => controller.abort();
    // `cache` is read only to skip finished models; depending on it would refetch after every response.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [baseKey, modelKey, enabled, attempt]);

  const entries = useMemo(() => {
    const result: Partial<Record<ModelId, ComparisonEntry>> = {};
    for (const m of models) result[m] = cache[`${baseKey}#${m}`];
    return result;
  }, [cache, baseKey, models]);

  return { entries, retry: () => setAttempt((n) => n + 1) };
}
