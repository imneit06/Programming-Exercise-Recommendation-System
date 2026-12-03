import { useCallback, useEffect, useRef, useState } from 'react';
import { ApiError, isAbort, postRecommendations } from './api';
import type { RecommendationRequest, RecommendationResponse } from './types';

export type RecommendationState =
  | { status: 'idle' }
  | { status: 'loading'; request: RecommendationRequest; previous: RecommendationResponse | null }
  | { status: 'success'; request: RecommendationRequest; data: RecommendationResponse }
  | { status: 'error'; request: RecommendationRequest; error: ApiError };

/** Only the latest request may update the screen: older ones are aborted and their late responses dropped. */
export function useRecommendations() {
  const [state, setState] = useState<RecommendationState>({ status: 'idle' });
  const sequence = useRef(0);
  const controller = useRef<AbortController | null>(null);

  const run = useCallback((request: RecommendationRequest) => {
    controller.current?.abort();
    const current = new AbortController();
    controller.current = current;
    const id = ++sequence.current;
    setState((previous) => ({
      status: 'loading',
      request,
      previous: previous.status === 'success' ? previous.data : previous.status === 'loading' ? previous.previous : null,
    }));
    postRecommendations(request, current.signal).then(
      (data) => {
        if (id === sequence.current) setState({ status: 'success', request, data });
      },
      (error: unknown) => {
        if (id !== sequence.current || isAbort(error)) return;
        const apiError = error instanceof ApiError ? error : new ApiError('server', String(error));
        setState({ status: 'error', request, error: apiError });
      },
    );
  }, []);

  const reset = useCallback(() => {
    controller.current?.abort();
    sequence.current += 1;
    setState({ status: 'idle' });
  }, []);

  useEffect(() => () => controller.current?.abort(), []);

  return { state, run, reset };
}
