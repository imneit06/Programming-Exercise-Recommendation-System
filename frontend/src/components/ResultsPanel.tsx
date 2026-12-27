import { flagLabel, formatSigned } from '../labels';
import type { ModelInfo, RecommendationRequest, RecommendationResponse } from '../types';
import type { RecommendationState } from '../useRecommendations';
import { AlertIcon, InfoIcon } from './Icons';
import { ModelComparison } from './ModelComparison';
import { ProblemItem } from './ProblemItem';
import { ProfileCharts, ProfileStats } from './ProfilePanel';
import { ResultTabs } from './ResultTabs';
import { COMPONENT_LABEL } from './ScoreBreakdown';
import { Term } from './Term';

interface Props {
  state: RecommendationState;
  modelLabel: (id: string) => string;
  /** Models of the current context, for the comparison tab. */
  models: ModelInfo[];
  contextLabel: string;
  subjectLabel: string;
  onRetry: () => void;
  onGeneric: () => void;
  onPickSample: () => void;
  onRemoveTag: (tag: string) => void;
  onClearRating: () => void;
  onClearFilters: () => void;
}

type BodyProps = Props & { data: RecommendationResponse; request: RecommendationRequest };

export function ResultsPanel(props: Props) {
  const { state, onRetry } = props;
  if (state.status === 'idle') {
    return (
      <section className="results" aria-labelledby="results-title">
        <h2 id="results-title" className="visually-hidden">Kết quả</h2>
        <div className="empty">
          <InfoIcon />
          <h3 className="empty__title">Chưa có user nào được chọn</h3>
          <p>Chọn user mẫu hoặc nhập handle để xem gợi ý.</p>
        </div>
      </section>
    );
  }
  const busy = state.status === 'loading';
  const data = state.status === 'success' ? state.data : state.status === 'loading' ? state.previous : null;
  return (
    <section className="results" aria-labelledby="results-title" aria-busy={busy}>
      <h2 id="results-title" className="visually-hidden">Kết quả</h2>
      <p className="visually-hidden" aria-live="polite">{busy ? 'Đang tải gợi ý.' : ''}</p>
      {state.status === 'error' && (
        <div className="notice notice--error" role="alert">
          <AlertIcon />
          <div>
            <p><strong>{errorTitle(state.error.kind)}</strong> {state.error.message}</p>
            <button type="button" className="button button--secondary" onClick={onRetry}>Thử lại</button>
          </div>
        </div>
      )}
      {busy && !data && <Skeleton />}
      {data && (
        <div className={busy ? 'results__content is-stale' : 'results__content'}>
          {busy && <p className="stale-note">Đang cập nhật theo lựa chọn mới…</p>}
          <ResultBody {...props} data={data} request={state.request} />
        </div>
      )}
    </section>
  );
}

function errorTitle(kind: string): string {
  if (kind === 'network') return 'Mất kết nối API cục bộ.';
  if (kind === 'unavailable') return 'Bundle demo không sẵn sàng.';
  if (kind === 'validation') return 'Yêu cầu không hợp lệ.';
  return 'Lỗi API.';
}

function ResultBody(props: BodyProps) {
  const { data, request, modelLabel, models, contextLabel, subjectLabel, onGeneric, onPickSample } = props;
  if (data.result_mode === 'unavailable_offline') {
    return (
      <div className="notice notice--muted">
        <InfoIcon />
        <div>
          <p>Chưa có dữ liệu offline cho handle này trong bundle demo. Điều này không có nghĩa là tài khoản không tồn tại.</p>
          <div className="button-row">
            <button type="button" className="button button--secondary" onClick={onPickSample}>Chọn user mẫu</button>
            <button type="button" className="button button--secondary" onClick={onGeneric}>Xem danh sách chung</button>
          </div>
        </div>
      </div>
    );
  }
  const personal = data.result_mode !== 'generic_fallback';
  const recommendations = (
    <>
      <FilterBar {...props} />
      {data.items.length === 0 ? (
        <div className="empty">
          <InfoIcon />
          <h3 className="empty__title">Không còn bài nào thỏa bộ lọc</h3>
          <p>Thử bỏ bớt tags hoặc nới khoảng rating ở mục Bộ lọc nâng cao.</p>
        </div>
      ) : (
        <ol className="problem-list">
          {data.items.map((item, index) => (
            <ProblemItem key={item.problem_id} rank={index + 1} problem={item} modelName={modelLabel(data.model)}
              fallback={data.result_mode !== 'personalized'} />
          ))}
        </ol>
      )}
    </>
  );
  return (
    <>
      <SummaryBar data={data} modelLabel={modelLabel} subjectLabel={subjectLabel} />
      {personal && data.profile
        ? (
          <ResultTabs key={subjectLabel} recommendations={recommendations}
            profile={(
              <>
                <ProfileStats profile={data.profile} contextId={data.context} />
                <ProfileCharts profile={data.profile} />
              </>
            )}
            compare={(active) => {
              const { model: _model, ...base } = request;
              return <ModelComparison base={base} models={models} active={active} subjectLabel={subjectLabel} contextLabel={contextLabel} />;
            }} />
        )
        : recommendations}
    </>
  );
}

/** Which user and model the list belongs to, whether it is personalized, and the estimate behind the challenge band. */
function SummaryBar({ data, modelLabel, subjectLabel }: { data: RecommendationResponse; modelLabel: (id: string) => string; subjectLabel: string }) {
  const mode = data.result_mode;
  const model = modelLabel(data.model);
  const generic = mode === 'generic_fallback';
  // ALS/BPR hand a cold user to Content; Hybrid keeps whichever of its other parts have data and only drops CF.
  const usesContent = data.model !== 'hybrid';
  const scored = (['topics', 'difficulty'] as const).filter((id) => data.items.some(
    (item) => item.breakdown?.components.some((c) => c.id === id && c.value !== null)));
  const value = data.proficiency_estimate;
  const band = data.challenge_band;
  // These two are already said by the sentence and the estimate slot above.
  const flags = data.fallback_flags.filter((flag) => flag !== 'no_proficiency' && !(mode === 'fallback' && flag === 'missing_user_factor'));
  return (
    <div className={`summary-bar summary-bar--${mode}`}>
      <div className="summary-bar__line">
        <span className={`badge badge--${mode}`}>
          {mode === 'personalized' && 'Cá nhân hóa'}
          {mode === 'fallback' && <>Dự phòng <Term id="coldstart">cold-start</Term></>}
          {generic && 'Danh sách chung'}
        </span>
        {!(generic && subjectLabel === 'danh sách chung') && <strong>{subjectLabel}</strong>}
        {!generic && (value === null || band === null
          ? <span className="muted">Chưa đủ dữ liệu để ước lượng năng lực</span>
          : (
            <>
              <span><Term id="proficiency">Năng lực (proxy)</Term> <strong>{value}</strong></span>
              <span>
                <Term id="band">Vùng thử thách</Term> <strong>{formatSigned(band.low)} đến {formatSigned(band.high)}</strong>
                <span className="muted"> so với năng lực ở tag của từng bài</span>
              </span>
            </>
          ))}
      </div>
      {mode === 'fallback' && (
        <p className="summary-bar__note">
          {usesContent
            ? `${model} không có dữ liệu cho user này, nên danh sách do Content tạo${scored.length ? ` (chỉ dùng ${scored.map((id) => COMPONENT_LABEL[id].toLowerCase()).join(' và ')})` : ''}, không phải đầu ra của ${model}.`
            : `User chưa có trong phần lọc cộng tác, nên ${model} ${
              scored.length ? `chỉ xếp hạng bằng ${scored.map((id) => COMPONENT_LABEL[id].toLowerCase()).join(' và ')}`
                : data.items.length ? 'không có phần nào để chấm điểm các bài này' : 'chạy không có phần này'}.`}
        </p>
      )}
      {generic && <p className="summary-bar__note">Xếp theo độ phổ biến và bộ lọc. Không cá nhân hóa, chưa loại bài đã Accepted.</p>}
      {flags.length > 0 && (
        <ul className="summary-bar__flags">{flags.map((flag) => <li key={flag}>{flagLabel(flag)}</li>)}</ul>
      )}
    </div>
  );
}

/** Says how many candidates are behind the list and lets the active filters be removed where their effect shows. */
function FilterBar({ data, request, modelLabel, onRemoveTag, onClearRating, onClearFilters }: BodyProps) {
  const tags = request.tags ?? [];
  const rating = request.rating_min !== undefined || request.rating_max !== undefined;
  // Legend of the score bars: only the components that some listed item actually draws.
  const drawn = new Set(data.items.flatMap((item) => (item.breakdown && item.breakdown.model !== 'cf'
    ? item.breakdown.components.filter((c) => (c.contribution ?? 0) > 0).map((c) => c.id) : [])));
  return (
    <div className="filterbar">
      <span>
        <strong>{data.items.length}</strong> bài gợi ý từ {data.candidates_after_filter.toLocaleString('vi-VN')} ứng viên
        {data.result_mode === 'personalized' && <> · Model <strong>{modelLabel(data.model)}</strong></>}
      </span>
      {tags.map((tag) => (
        <button key={tag} type="button" className="chip chip--remove" onClick={() => onRemoveTag(tag)} aria-label={`Bỏ lọc tag ${tag}`}>
          {tag} <span aria-hidden="true">×</span>
        </button>
      ))}
      {rating && (
        <button type="button" className="chip chip--remove" onClick={onClearRating} aria-label="Bỏ lọc rating">
          Rating {request.rating_min ?? '…'}–{request.rating_max ?? '…'} <span aria-hidden="true">×</span>
        </button>
      )}
      {(tags.length > 0 || rating) && <button type="button" className="link-button" onClick={onClearFilters}>Xóa bộ lọc</button>}
      {drawn.size > 0 && (
        <span className="filterbar__legend">
          Thanh điểm:
          {(['cf', 'topics', 'difficulty'] as const).filter((id) => drawn.has(id)).map((id) => (
            <span key={id} className="filterbar__key"><span className={`swatch swatch--${id}`} aria-hidden="true" />{COMPONENT_LABEL[id]}</span>
          ))}
        </span>
      )}
    </div>
  );
}

function Skeleton() {
  return (
    <div aria-hidden="true">
      <div className="skeleton skeleton--banner" />
      <ol className="problem-list">
        {Array.from({ length: 6 }, (_, i) => <li key={i} className="problem problem--skeleton skeleton" />)}
      </ol>
    </div>
  );
}
