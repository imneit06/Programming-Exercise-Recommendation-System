import { useEffect, useMemo, useRef, useState, type KeyboardEvent } from 'react';
import { ApiError, getDemoInfo, isAbort } from './api';
import { ControlPanel } from './components/ControlPanel';
import { AlertIcon } from './components/Icons';
import { ResultsPanel } from './components/ResultsPanel';
import { formatDate } from './labels';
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
  const tabRefs = useRef<Record<string, HTMLButtonElement | null>>({});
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

  const onTabKey = (event: KeyboardEvent<HTMLButtonElement>, index: number) => {
    const step = event.key === 'ArrowRight' ? 1 : event.key === 'ArrowLeft' ? -1 : 0;
    if (!step) return;
    event.preventDefault();
    const next = info.contexts[(index + step + info.contexts.length) % info.contexts.length];
    selectContext(next.id);
    tabRefs.current[next.id]?.focus();
  };

  const submitHandle = () => {
    const value = handle.trim();
    if (!HANDLE_PATTERN.test(value)) {
      setHandleError('Handle phải dài 3–24 ký tự, chỉ gồm chữ Latin, số và các ký tự _ . -');
      return;
    }
    setHandleError(null);
    setSubject({ kind: 'handle', handle: value });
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

  const modelLabel = (id: string) => context.models.find((m) => m.id === id)?.label ?? id;
  // Describes the request the results belong to, not the (possibly edited but unsubmitted) handle box.
  const subjectLabel = (() => {
    if (state.status === 'idle') return '';
    const { sample_id: sampleId, handle: requested } = state.request;
    if (sampleId) return context.samples.find((s) => s.sample_id === sampleId)?.label ?? sampleId;
    return requested ? `handle ${requested}` : 'danh sách chung';
  })();

  return (
    <div className="page">
      <header className="topbar">
        <div className="topbar__title">
          <h1>Hệ khuyến nghị bài tập Codeforces</h1>
          <p className="topbar__sub">Tối đa 10 bài chưa Accepted, cân bằng khả năng giải được và mức thử thách.</p>
        </div>
        <p className="topbar__meta">
          {import.meta.env.MODE === 'mock' && <span className="badge badge--mock">Dữ liệu giả (mock)</span>}
          <span>Bundle <code>{info.bundle_id}</code></span>
        </p>
      </header>

      <div className="context-bar">
      <div className="tabs" role="tablist" aria-label="Bối cảnh dữ liệu">
        {info.contexts.map((c, index) => (
          <button key={c.id} ref={(el) => { tabRefs.current[c.id] = el; }} type="button" role="tab" id={`tab-${c.id}`}
            aria-selected={c.id === contextId} aria-controls="context-panel" tabIndex={c.id === contextId ? 0 : -1}
            className={c.id === contextId ? 'tab is-active' : 'tab'} onClick={() => selectContext(c.id)}
            onKeyDown={(e) => onTabKey(e, index)}>
            {c.label}
          </button>
        ))}
      </div>

        <p className="context__description">
          {context.description} <span className="context__date">Dữ liệu tính đến {formatDate(context.data_as_of)}.</span>
        </p>
      </div>

      <div id="context-panel" role="tabpanel" aria-labelledby={`tab-${context.id}`} className="context">
        <div className="layout">
          <ControlPanel
            info={info} context={context} modelId={modelId} onModel={setModelId}
            sampleId={subject?.kind === 'sample' ? subject.sampleId : ''}
            onSample={(id) => { setHandle(''); setHandleError(null); setSubject(id ? { kind: 'sample', sampleId: id } : null); if (!id) reset(); }}
            sampleRef={sampleRef}
            handle={handle} onHandle={setHandle} handleError={handleError} onSubmitHandle={submitHandle}
            tags={tags} onToggleTag={(tag) => setTags((current) => current.includes(tag) ? current.filter((t) => t !== tag) : [...current, tag])}
            ratingMin={ratingMin} ratingMax={ratingMax} onRatingMin={setRatingMin} onRatingMax={setRatingMax}
            onCommitRating={commitRating} ratingError={ratingError}
          />
          <ResultsPanel
            state={state} modelLabel={modelLabel} models={context.models} contextLabel={context.label} subjectLabel={subjectLabel}
            onRetry={() => { if (state.status === 'error') run(state.request); }}
            onGeneric={() => setSubject({ kind: 'generic' })}
            onPickSample={() => sampleRef.current?.focus()}
            onRemoveTag={(tag) => setTags((current) => current.filter((t) => t !== tag))}
            onClearRating={clearRating}
            onClearFilters={() => { setTags([]); if (rating.min !== undefined || rating.max !== undefined) clearRating(); }}
          />
        </div>
      </div>

      <footer className="footer">
        Điểm xếp hạng không phải xác suất giải được; năng lực chỉ là giá trị ước lượng (proxy).
      </footer>
    </div>
  );
}
