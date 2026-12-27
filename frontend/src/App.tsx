import { useEffect, useMemo, useRef, useState } from 'react';
import { flushSync } from 'react-dom';
import { ApiError, getDemoInfo, isAbort } from './api';
import { AlertIcon } from './components/Icons';
import { ResultsPanel } from './components/ResultsPanel';
import { Sidebar } from './components/Sidebar';
import { TopBar } from './components/TopBar';
import { pageHref, usePage } from './nav';
import type { ContextId, DemoInfo, ModelId, RecommendationRequest } from './types';
import { useRecommendations } from './useRecommendations';

type Subject = { kind: 'sample'; sampleId: string } | { kind: 'handle'; handle: string } | { kind: 'generic' } | null;

const HANDLE_PATTERN = /^[A-Za-z0-9_.-]{3,24}$/;
const K = 10;
// The backend needs about 1.5 minutes to load the bundle, so a failed first call is retried before showing an error.
const STARTUP_RETRY_MS = 5000;
const STARTUP_MAX_RETRIES = 36;

export default function App() {
  const [info, setInfo] = useState<DemoInfo | null>(null);
  const [infoError, setInfoError] = useState<ApiError | null>(null);
  const [infoAttempt, setInfoAttempt] = useState(0);
  const [starting, setStarting] = useState(false);
  const startupRetries = useRef(0);
  const [contextId, setContextId] = useState<ContextId>('temporal');
  const [modelId, setModelId] = useState<ModelId>('hybrid');
  const [subject, setSubject] = useState<Subject>(null);
  const [handle, setHandle] = useState('');
  const [handleError, setHandleError] = useState<string | null>(null);
  const [tags, setTags] = useState<string[]>([]);
  const [ratingMin, setRatingMin] = useState('');
  const [ratingMax, setRatingMax] = useState('');
  const [rating, setRating] = useState<{ min?: number; max?: number }>({});
  const [ratingError, setRatingError] = useState<string | null>(null);
  const sampleRef = useRef<HTMLSelectElement>(null);
  const [barOpen, setBarOpen] = useState(false);
  const page = usePage();
  const { state, run, reset } = useRecommendations();

  useEffect(() => {
    const controller = new AbortController();
    let timer: number | undefined;
    setInfoError(null);
    getDemoInfo(controller.signal).then((data) => {
      setStarting(false);
      setInfo(data);
      const first = data.contexts[0];
      if (first) {
        setContextId(first.id);
        setModelId(first.default_model);
      }
    }, (error: unknown) => {
      if (isAbort(error)) return;
      const apiError = error instanceof ApiError ? error : new ApiError('server', String(error));
      if ((apiError.kind === 'network' || apiError.kind === 'server') && startupRetries.current < STARTUP_MAX_RETRIES) {
        startupRetries.current += 1;
        setStarting(true);
        timer = window.setTimeout(() => setInfoAttempt((n) => n + 1), STARTUP_RETRY_MS);
        return;
      }
      setStarting(false);
      setInfoError(apiError);
    });
    return () => { controller.abort(); window.clearTimeout(timer); };
  }, [infoAttempt]);

  const context = info?.contexts.find((c) => c.id === contextId) ?? null;
  // Tag names never contain '|', so the joined key changes exactly when the selection does.
  const tagKey = tags.join('|');

  const request = useMemo<RecommendationRequest | null>(() => {
    if (!subject || !context) return null;
    const body: RecommendationRequest = { context: context.id, model: modelId, k: K };
    if (subject.kind === 'sample') body.sample_id = subject.sampleId;
    if (subject.kind === 'handle') body.handle = subject.handle;
    const selected = tagKey ? tagKey.split('|') : [];
    if (selected.length) body.tags = selected;
    if (rating.min !== undefined) body.rating_min = rating.min;
    if (rating.max !== undefined) body.rating_max = rating.max;
    return body;
  }, [subject, context, modelId, tagKey, rating]);

  useEffect(() => {
    if (request) run(request);
  }, [request, run]);

  if (infoError) {
    return (
      <div className="page page--center">
        <div className="notice notice--error" role="alert">
          <AlertIcon />
          <div>
            <p><strong>Không tải được thông tin demo.</strong> {infoError.message}</p>
            <button type="button" className="button button--secondary" onClick={() => { startupRetries.current = 0; setInfoAttempt((n) => n + 1); }}>Thử lại</button>
          </div>
        </div>
      </div>
    );
  }
  if (!info || !context) {
    return <div className="page page--center" aria-busy="true"><p>{starting ? 'Backend đang nạp dữ liệu, có thể mất tới vài phút. Trang sẽ tự thử lại.' : 'Đang tải thông tin demo…'}</p></div>;
  }

  const selectContext = (id: ContextId) => {
    if (id === contextId) return;
    const next = info.contexts.find((c) => c.id === id);
    if (!next) return;
    setContextId(id);
    if (!next.models.some((m) => m.id === modelId)) setModelId(next.default_model);
    if (subject?.kind === 'sample' && !next.samples.some((s) => s.sample_id === subject.sampleId)) {
      setSubject(null);
      reset();
    }
  };

  const submitHandle = () => {
    const value = handle.trim();
    if (!HANDLE_PATTERN.test(value)) {
      setHandleError('Handle phải dài 3–24 ký tự, chỉ gồm chữ Latin, số và các ký tự _ . -');
      return;
    }
    setHandleError(null);
    setSubject({ kind: 'handle', handle: value });
    setBarOpen(false);
  };

  const commitRating = () => {
    const parse = (text: string) => (text.trim() === '' ? undefined : Number(text));
    const min = parse(ratingMin);
    const max = parse(ratingMax);
    if ((min !== undefined && !Number.isInteger(min)) || (max !== undefined && !Number.isInteger(max))) {
      setRatingError('Rating phải là số nguyên.');
      return;
    }
    if ((min !== undefined && min < 0) || (max !== undefined && max < 0)) {
      setRatingError('Rating không được âm.');
      return;
    }
    if (min !== undefined && max !== undefined && min > max) {
      setRatingError('Rating tối thiểu không được lớn hơn rating tối đa.');
      return;
    }
    setRatingError(null);
    if (min !== rating.min || max !== rating.max) setRating({ min, max });
  };

  const clearRating = () => {
    setRatingMin('');
    setRatingMax('');
    setRatingError(null);
    setRating({});
  };

  // On phones the bar is folded, so it has to open before the select can take focus.
  const pickSample = () => {
    flushSync(() => setBarOpen(true));
    sampleRef.current?.focus();
  };

  const showGeneric = () => {
    setSubject({ kind: 'generic' });
    window.location.hash = pageHref('khuyen-nghi');
  };

  const toggleTag = (tag: string) => setTags((current) => current.includes(tag) ? current.filter((t) => t !== tag) : [...current, tag]);

  const barSubject = subject?.kind === 'sample' ? context.samples.find((s) => s.sample_id === subject.sampleId)?.label ?? ''
    : subject?.kind === 'handle' ? subject.handle : subject ? 'Danh sách chung' : '';

  const modelLabel = (id: string) => context.models.find((m) => m.id === id)?.label ?? id;
  // Describes the request the results belong to, not the (possibly edited but unsubmitted) handle box.
  const subjectLabel = (() => {
    if (state.status === 'idle') return '';
    const { sample_id: sampleId, handle: requested } = state.request;
    if (sampleId) return context.samples.find((s) => s.sample_id === sampleId)?.label ?? sampleId;
    return requested ? `handle ${requested}` : 'danh sách chung';
  })();

  return (
    <div className="shell">
      <Sidebar page={page} bundleId={info.bundle_id} />
      <div className="shell__main">
        <TopBar
          info={info} context={context} onContext={selectContext} modelId={modelId} onModel={setModelId}
          sampleId={subject?.kind === 'sample' ? subject.sampleId : ''}
          onSample={(id) => { setHandle(''); setHandleError(null); setSubject(id ? { kind: 'sample', sampleId: id } : null); if (!id) reset(); else setBarOpen(false); }}
          sampleRef={sampleRef}
          handle={handle} onHandle={setHandle} handleError={handleError} onSubmitHandle={submitHandle}
          subject={barSubject} open={barOpen} onToggle={() => setBarOpen((v) => !v)}
        />
        <main className="shell__content">
          <ResultsPanel
            state={state} page={page} modelLabel={modelLabel} models={context.models} contextLabel={context.label} subjectLabel={subjectLabel}
            filters={{
              allTags: info.tags, ratingRange: info.rating_range, tags, onToggleTag: toggleTag,
              rating, ratingMin, ratingMax, onRatingMin: setRatingMin, onRatingMax: setRatingMax,
              onCommitRating: commitRating, ratingError, onClearRating: clearRating,
              onClearFilters: () => { setTags([]); if (rating.min !== undefined || rating.max !== undefined) clearRating(); },
            }}
            onRetry={() => { if (state.status === 'error') run(state.request); }}
            onGeneric={showGeneric}
            onPickSample={pickSample}
          />
        </main>
        <footer className="footer">
          Điểm xếp hạng không phải xác suất giải được; năng lực chỉ là giá trị ước lượng (proxy).
        </footer>
      </div>
    </div>
  );
}
