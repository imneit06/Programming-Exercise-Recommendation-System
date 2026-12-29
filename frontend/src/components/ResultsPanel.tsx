import type { ReactNode } from 'react';
import { flagLabel, formatSigned } from '../labels';
import { PAGES, pageHref, type PageId } from '../nav';
import type { ModelInfo, RecommendationRequest, RecommendationResponse } from '../types';
import type { RecommendationState } from '../useRecommendations';
import { FilterBar, FilterChips, type FilterControls } from './Filters';
import { AlertIcon, InfoIcon } from './Icons';
import { ModelComparison } from './ModelComparison';
import { ProblemItem } from './ProblemItem';
import { ProfileStats, RatingHistogram, SkillAnalysis } from './ProfilePanel';
import { COMPONENT_LABEL } from './ScoreBreakdown';
import { Term } from './Term';

interface Props {
  state: RecommendationState;
  page: PageId;
  filters: FilterControls;
  modelLabel: (id: string) => string;
  /** Models of the current context, for the comparison page. */
  models: ModelInfo[];
  contextLabel: string;
  subjectLabel: string;
  onRetry: () => void;
  onGeneric: () => void;
  onPickSample: () => void;
}

export function ResultsPanel(props: Props) {
  const { state, page, filters, models, modelLabel, contextLabel, subjectLabel, onRetry, onGeneric, onPickSample } = props;
  const busy = state.status === 'loading';
  const response = state.status === 'success' ? state.data : state.status === 'loading' ? state.previous : null;
  const request: RecommendationRequest | null = state.status === 'idle' ? null : state.request;
  const unavailable = response?.result_mode === 'unavailable_offline';
  const data = unavailable ? null : response;
  const profile = data && data.result_mode !== 'generic_fallback' ? data.profile : null;
  // What a page without a list of its own says instead.
  const waiting: ReactNode = state.status === 'idle'
    ? (
      <Empty title="Chưa có user nào được chọn" action={<PickButton onClick={onPickSample} />}>
        Chọn user mẫu hoặc nhập handle ở thanh phía trên.
      </Empty>
    )
    : busy && !response ? <Skeleton /> : null;
  const noProfile = data && !profile && (
    <Empty title="Danh sách chung không có hồ sơ" action={<PickButton onClick={onPickSample} />}>
      Chọn một user để xem phần này. Danh sách chung vẫn có ở trang <a href={pageHref('khuyen-nghi')}>Khuyến nghị</a>.
    </Empty>
  );
  const summary = data && (
    <SummaryBar data={data} modelLabel={modelLabel} subjectLabel={subjectLabel}
      modelDescription={models.find((m) => m.id === data.model)?.description} />
  );

  return (
    <section className="results" aria-labelledby="page-title" aria-busy={busy}>
      <h2 id="page-title" className="page-title">{PAGES.find((item) => item.id === page)?.label}</h2>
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
      {unavailable && (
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
      )}
      <div className={busy && response ? 'results__content is-stale' : 'results__content'}>
        {busy && response && <p className="stale-note">Đang cập nhật theo lựa chọn mới…</p>}

        {/* Every page stays mounted so filters, an expanded skill list and finished comparisons survive navigation. */}
        <div hidden={page !== 'tong-quan'}>
          {waiting}
          {noProfile}
          {data && profile && (
            <>
              {summary}
              <ProfileStats profile={profile} />
              <div className="overview">
                <section className="card"><RatingHistogram profile={profile} /></section>
                <TopPicks data={data} modelLabel={modelLabel} filters={filters} />
              </div>
            </>
          )}
        </div>

        <div hidden={page !== 'khuyen-nghi'}>
          {summary}
          {!unavailable && (
            <FilterBar filters={filters} legend={data && <ScoreLegend data={data} />} />
          )}
          {waiting}
          {data && <RecommendationList data={data} modelLabel={modelLabel} />}
        </div>

        <div hidden={page !== 'ky-nang'}>
          {waiting}
          {noProfile}
          {data && profile && (
            <div key={subjectLabel}>
              <p className="page-lead"><strong>{subjectLabel}</strong> · {contextLabel}</p>
              <SkillAnalysis profile={profile} />
            </div>
          )}
        </div>

        <div hidden={page !== 'so-sanh'}>
          {waiting}
          {noProfile}
          {data && profile && request && (
            <>
              <div className="filterbar filterbar--active"><FilterChips filters={filters} /></div>
              <Comparison request={request} models={models} active={page === 'so-sanh'} />
            </>
          )}
        </div>
      </div>
    </section>
  );
}

function errorTitle(kind: string): string {
  if (kind === 'network') return 'Mất kết nối API cục bộ.';
  if (kind === 'unavailable') return 'Bundle demo không sẵn sàng.';
  if (kind === 'validation') return 'Yêu cầu không hợp lệ.';
  return 'Lỗi API.';
}

function Empty({ title, children, action }: { title: string; children: ReactNode; action?: ReactNode }) {
  return (
    <div className="empty">
      <InfoIcon />
      <h3 className="empty__title">{title}</h3>
      <p>{children}</p>
      {action}
    </div>
  );
}

function PickButton({ onClick }: { onClick: () => void }) {
  return <button type="button" className="button button--primary" onClick={onClick}>Chọn user mẫu</button>;
}

/** The request minus its model: the comparison sends the same body once per selected model. */
function Comparison({ request, ...rest }: { request: RecommendationRequest; models: ModelInfo[]; active: boolean }) {
  const { model: _model, ...base } = request;
  return <ModelComparison base={base} {...rest} />;
}

function RecommendationList({ data, modelLabel }: { data: RecommendationResponse; modelLabel: (id: string) => string }) {
  if (data.items.length === 0) {
    return <Empty title="Không còn bài nào thỏa bộ lọc">Thử bỏ bớt tags hoặc nới khoảng rating ở nút Bộ lọc.</Empty>;
  }
  return (
    <ol className="problem-list">
      {data.items.map((item, index) => (
        <ProblemItem key={item.problem_id} rank={index + 1} problem={item} modelName={modelLabel(data.model)}
          fallback={data.result_mode !== 'personalized'} />
      ))}
    </ol>
  );
}

/** The first three items of the current list, on the overview page. */
function TopPicks({ data, modelLabel, filters }: { data: RecommendationResponse; modelLabel: (id: string) => string; filters: FilterControls }) {
  const fallback = data.result_mode !== 'personalized';
  return (
    <section className="card preview" aria-labelledby="preview-title">
      <h3 id="preview-title" className="chart__title">Gợi ý đầu danh sách</h3>
      <div className="filterbar filterbar--active"><FilterChips filters={filters} /></div>
      {data.items.length === 0
        ? <p className="chart__empty">Không còn bài nào thỏa bộ lọc.</p>
        : (
          <ol className="problem-list">
            {data.items.slice(0, 3).map((item, index) => (
              <ProblemItem key={item.problem_id} rank={index + 1} problem={item} modelName={modelLabel(data.model)} fallback={fallback} compact />
            ))}
          </ol>
        )}
      <a className="preview__more" href={pageHref('khuyen-nghi')}>Xem cả danh sách →</a>
    </section>
  );
}

/** Which user and model the list belongs to, whether it is personalized, and the estimate behind the challenge band. */
function SummaryBar({ data, modelLabel, modelDescription, subjectLabel }: {
  data: RecommendationResponse; modelLabel: (id: string) => string; modelDescription?: string; subjectLabel: string;
}) {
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
  const personalized = mode === 'personalized' && data.model !== 'popularity';
  const tone = personalized ? 'personalized' : mode === 'fallback' ? 'fallback' : 'generic_fallback';
  const named = !(generic && subjectLabel === 'danh sách chung');
  const principle = mode === 'fallback'
    ? (usesContent
      ? `${model} không có dữ liệu cho user này, nên danh sách do Content tạo${scored.length ? ` (chỉ dùng ${scored.map((id) => COMPONENT_LABEL[id].toLowerCase()).join(' và ')})` : ''}, không phải đầu ra của ${model}.`
      : `User chưa có trong phần lọc cộng tác, nên ${model} ${
        scored.length ? `chỉ xếp hạng bằng ${scored.map((id) => COMPONENT_LABEL[id].toLowerCase()).join(' và ')}`
          : data.items.length ? 'không có phần nào để chấm điểm các bài này' : 'chạy không có phần này'}.`)
    : generic ? 'Xếp theo độ phổ biến và bộ lọc. Không cá nhân hóa, chưa loại bài đã Accepted.'
      : data.model === 'popularity' ? 'Xếp theo độ phổ biến và bộ lọc, đã loại bài user này đã Accepted.'
        : modelDescription;
  const estimated = !generic && value !== null && band !== null;
  return (
    <div className={`summary-bar summary-bar--${mode}`}>
      <div className="summary-bar__main">
        <div className="summary-bar__who">
          <div className="summary-bar__title">
            {named && <strong className="summary-bar__name">{subjectLabel}</strong>}
            <span className={`badge badge--${tone}`}>
              {personalized && 'Cá nhân hóa'}
              {mode === 'personalized' && data.model === 'popularity' && 'Không cá nhân hóa'}
              {mode === 'fallback' && <>Dự phòng <Term id="coldstart">cold-start</Term></>}
              {generic && 'Danh sách chung'}
            </span>
          </div>
          {/* The generic list is ranked by popularity whatever model the request named. */}
          {!generic && <span className="summary-bar__model">Model: <b>{model}</b></span>}
        </div>
        {estimated && (
          <>
            <div className="summary-bar__metric">
              <span className="summary-bar__label"><Term id="proficiency">Năng lực ước lượng</Term></span>
              <strong className="summary-bar__value">{value}</strong>
            </div>
            <div className="summary-bar__metric summary-bar__metric--band">
              <span className="summary-bar__label"><Term id="band">Vùng thử thách</Term></span>
              <strong className="summary-bar__value">{formatSigned(band.low)} đến {formatSigned(band.high)}</strong>
              <span className="summary-bar__label">so với năng lực ở tag của từng bài</span>
            </div>
          </>
        )}
        {!generic && !estimated && <p className="summary-bar__metric muted">Chưa đủ dữ liệu để ước lượng năng lực</p>}
      </div>
      {(principle || flags.length > 0) && (
        <div className="summary-bar__foot">
          <InfoIcon />
          <div>
            {principle && <p>{principle}</p>}
            {flags.length > 0 && (
              <ul className="summary-bar__flags">{flags.map((flag) => <li key={flag}>{flagLabel(flag)}</li>)}</ul>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

/** Legend of the score bars: only the components that some listed item actually draws. */
function ScoreLegend({ data }: { data: RecommendationResponse }) {
  const drawn = new Set(data.items.flatMap((item) => (item.breakdown && item.breakdown.model !== 'cf'
    ? item.breakdown.components.filter((c) => (c.contribution ?? 0) > 0).map((c) => c.id) : [])));
  if (drawn.size === 0) return null;
  return (
    <span className="filterbar__legend">
      Thanh điểm:
      {(['cf', 'topics', 'difficulty'] as const).filter((id) => drawn.has(id)).map((id) => (
        <span key={id} className="filterbar__key"><span className={`swatch swatch--${id}`} aria-hidden="true" />{COMPONENT_LABEL[id]}</span>
      ))}
    </span>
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
