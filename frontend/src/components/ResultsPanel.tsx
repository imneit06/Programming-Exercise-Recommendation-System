import { flagLabel, formatDate, formatSigned } from '../labels';
import type { ModelInfo, RecommendationRequest, RecommendationResponse } from '../types';
import type { RecommendationState } from '../useRecommendations';
import { AlertIcon, InfoIcon } from './Icons';
import { ModelComparison } from './ModelComparison';
import { ProblemItem } from './ProblemItem';
import { ProfileCharts, ProfileStats } from './ProfilePanel';
import { ResultTabs } from './ResultTabs';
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
}

export function ResultsPanel({ state, modelLabel, models, contextLabel, subjectLabel, onRetry, onGeneric, onPickSample }: Props) {
  if (state.status === 'idle') {
    return (
      <section className="results" aria-labelledby="results-title">
        <h2 id="results-title" className="results__title">Kết quả</h2>
        <div className="empty">
          <InfoIcon />
          <h3 className="empty__title">Chưa có user nào được chọn</h3>
          <p>Chọn một user mẫu ở thanh bên, hoặc nhập handle rồi bấm <strong>Gợi ý</strong>, để xem tối đa 10 bài khuyến nghị.</p>
          <p className="empty__hint">Handle chỉ được tra trong dữ liệu offline của bundle, không gọi Codeforces.</p>
        </div>
      </section>
    );
  }
  const busy = state.status === 'loading';
  const data = state.status === 'success' ? state.data : state.status === 'loading' ? state.previous : null;
  return (
    <section className="results" aria-labelledby="results-title" aria-busy={busy}>
      <h2 id="results-title" className="results__title">Kết quả</h2>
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
          <ResultBody data={data} request={state.request} modelLabel={modelLabel} models={models} contextLabel={contextLabel}
            subjectLabel={subjectLabel} onGeneric={onGeneric} onPickSample={onPickSample} />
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

function ResultBody({ data, request, modelLabel, models, contextLabel, subjectLabel, onGeneric, onPickSample }: {
  data: RecommendationResponse; request: RecommendationRequest; modelLabel: (id: string) => string; models: ModelInfo[];
  contextLabel: string; subjectLabel: string; onGeneric: () => void; onPickSample: () => void;
}) {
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
      {personal && <Proficiency data={data} />}
      {data.items.length === 0 ? (
        <div className="empty">
          <InfoIcon />
          <h3 className="empty__title">Không còn bài nào thỏa bộ lọc</h3>
          <p>Còn {data.candidates_after_filter} ứng viên sau lọc. Thử bỏ bớt tags hoặc nới khoảng rating ở mục Bộ lọc nâng cao.</p>
        </div>
      ) : (
        <>
          {data.items.length < 10 && data.candidates_after_filter === data.items.length && (
            <p className="hint">Chỉ có {data.items.length} bài thỏa bộ lọc.</p>
          )}
          <ol className="problem-list">
            {data.items.map((item, index) => <ProblemItem key={item.problem_id} rank={index + 1} problem={item} fallback={data.result_mode !== 'personalized'} />)}
          </ol>
        </>
      )}
    </>
  );
  return (
    <>
      <ModeBanner data={data} modelLabel={modelLabel} subjectLabel={subjectLabel} />
      {personal && data.profile && <ProfileStats profile={data.profile} subjectLabel={subjectLabel} contextId={data.context} />}
      {personal && data.profile
        ? (
          <ResultTabs key={subjectLabel} recommendations={recommendations} profile={<ProfileCharts profile={data.profile} />}
            compare={(active) => {
              const { model: _model, ...base } = request;
              return <ModelComparison base={base} models={models} active={active} subjectLabel={subjectLabel} contextLabel={contextLabel} />;
            }} />
        )
        : recommendations}
    </>
  );
}

function Proficiency({ data }: { data: RecommendationResponse }) {
  const value = data.proficiency_estimate;
  const band = data.challenge_band;
  if (value === null || band === null) {
    return <p className="proficiency proficiency--missing">Chưa đủ dữ liệu để ước lượng năng lực, nên không đánh dấu vùng thử thách.</p>;
  }
  return (
    <p className="proficiency">
      <Term id="proficiency">Năng lực ước lượng (proxy)</Term>: <strong>{value}</strong> · <Term id="band">Vùng thử thách</Term>: chênh rating{' '}
      <strong>{formatSigned(band.low)}</strong> đến <strong>{formatSigned(band.high)}</strong> so với kỹ năng ở các tag của từng bài.
    </p>
  );
}

function Skeleton() {
  return (
    <div aria-hidden="true">
      <div className="skeleton skeleton--banner" />
      <div className="skeleton-stats">{Array.from({ length: 4 }, (_, i) => <div key={i} className="skeleton skeleton--stat" />)}</div>
      <ol className="problem-list">
        {Array.from({ length: 5 }, (_, i) => <li key={i} className="problem problem--skeleton skeleton" />)}
      </ol>
    </div>
  );
}

/** Says at a glance whether this list is personalized, a cold-start fallback, or the generic list. */
function ModeBanner({ data, modelLabel, subjectLabel }: { data: RecommendationResponse; modelLabel: (id: string) => string; subjectLabel: string }) {
  const mode = data.result_mode;
  const model = modelLabel(data.model);
  const content = {
    personalized: {
      title: 'Cá nhân hóa',
      text: `Xếp hạng bằng model ${model} từ lịch sử của user tại mốc dữ liệu.`,
    },
    fallback: {
      title: <>Dự phòng <Term id="coldstart">cold-start</Term></>,
      text: `Không dùng được ${model} cho user này, nên danh sách lấy từ phương án dự phòng, không phải đầu ra của ${model}.`,
    },
    generic_fallback: {
      title: 'Danh sách chung',
      text: 'Xếp theo độ phổ biến và bộ lọc đã chọn. Không cá nhân hóa và chưa lọc bài đã Accepted của handle này.',
    },
    unavailable_offline: { title: '', text: '' },
  }[mode];
  return (
    <div className={`mode mode--${mode}`}>
      <div className="mode__head">
        <span className="mode__title">{content.title}</span>
        <span className="mode__text">{content.text}</span>
      </div>
      <p className="mode__meta">
        <span>Kết quả cho: <strong>{subjectLabel}</strong></span>
        <span>Model: <strong>{mode === 'generic_fallback' ? 'Popularity' : model}</strong></span>
        <span>Dữ liệu tính đến {formatDate(data.data_as_of)}</span>
      </p>
      {data.fallback_flags.length > 0 && (
        <ul className="mode__flags">{data.fallback_flags.map((flag) => <li key={flag}>{flagLabel(flag)}</li>)}</ul>
      )}
    </div>
  );
}
