import type { DemoInfo, RecommendationRequest, RecommendationResponse } from './types';

export type ApiErrorKind = 'network' | 'validation' | 'unavailable' | 'server';

export class ApiError extends Error {
  readonly kind: ApiErrorKind;
  constructor(kind: ApiErrorKind, message: string) {
    super(message);
    this.name = 'ApiError';
    this.kind = kind;
  }
}

type Transport = (path: string, init: RequestInit) => Promise<Response>;

let transport: Promise<Transport> | null = null;

// `npm run dev:mock` swaps in the fixture API; production builds only ever call the local backend.
function getTransport(): Promise<Transport> {
  if (!transport) {
    transport = import.meta.env.MODE === 'mock'
      ? import('./mock/mockApi').then((module) => module.mockFetch)
      : Promise.resolve((path: string, init: RequestInit) => fetch(path, init));
  }
  return transport;
}

export function isAbort(error: unknown): boolean {
  return error instanceof DOMException && error.name === 'AbortError';
}

async function request<T>(path: string, init: RequestInit): Promise<T> {
  const send = await getTransport();
  let response: Response;
  try {
    response = await send(path, init);
  } catch (error) {
    if (isAbort(error)) throw error;
    throw new ApiError('network', 'Không kết nối được tới API cục bộ. Kiểm tra backend demo đã chạy chưa.');
  }
  if (response.ok) return (await response.json()) as T;
  let message = '';
  try {
    const body = await response.json();
    message = typeof body?.error?.message === 'string' ? body.error.message : '';
  } catch {
    // Non-JSON error body: fall back to the generic message below.
  }
  if (response.status === 422) throw new ApiError('validation', message || 'Yêu cầu không hợp lệ.');
  if (response.status === 503) {
    throw new ApiError('unavailable', message || 'Bundle demo chưa sẵn sàng hoặc không tương thích.');
  }
  throw new ApiError('server', message || `API cục bộ trả lỗi ${response.status}.`);
}

export function getDemoInfo(signal?: AbortSignal): Promise<DemoInfo> {
  return request<DemoInfo>('/api/demo', { signal });
}

export function postRecommendations(body: RecommendationRequest, signal: AbortSignal): Promise<RecommendationResponse> {
  return request<RecommendationResponse>('/api/recommendations', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
    signal,
  });
}
