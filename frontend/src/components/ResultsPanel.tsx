import { flagLabel, formatDate, formatSigned, MODE_LABEL } from '../labels';
import type { ModelInfo, RecommendationRequest, RecommendationResponse } from '../types';
import type { RecommendationState } from '../useRecommendations';
import { AlertIcon, InfoIcon } from './Icons';
import { ModelComparison } from './ModelComparison';
import { ProblemItem } from './ProblemItem';
import { ProfileCharts, ProfileStats } from './ProfilePanel';
import { ResultTabs } from './ResultTabs';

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
        <div className="notice notice--muted">
          <InfoIcon />
          <p>Chọn một user mẫu hoặc nhập handle rồi bấm <strong>Gợi ý</strong> để xem tối đa 10 bài.</p>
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
      {data.fallback_flags.length > 0 && (
        <div className="notice notice--warning">
          <AlertIcon />
          <ul>{data.fallback_flags.map((flag) => <li key={flag}>{flagLabel(flag)}</li>)}</ul>
        </div>
      )}
      {data.items.length === 0 ? (
        <div className="notice notice--muted">
          <InfoIcon />
          <p>Không còn bài nào thỏa bộ lọc ({data.candidates_after_filter} ứng viên). Thử bỏ bớt tags hoặc nới khoảng rating.</p>
        </div>
      ) : (
        <>
          {data.items.length < 10 && data.candidates_after_filter === data.items.length && (
            <p className="hint">Chỉ có {data.items.length} bài thỏa bộ lọc.</p>
          )}
          <ol className="problem-list">
            {data.items.map((item, index) => <ProblemItem key={item.problem_id} rank={index + 1} problem={item} />)}
          </ol>
        </>
      )}
    </>
  );
  return (
    <>
      <div className="summary">
        <span className={`badge badge--${data.result_mode}`}>{MODE_LABEL[data.result_mode]}</span>
        <span>Kết quả cho: <strong>{subjectLabel}</strong></span>
        <span>Model: <strong>{personal ? modelLabel(data.model) : 'Popularity'}</strong></span>
        <span>Dữ liệu tính đến {formatDate(data.data_as_of)}</span>
      </div>
      {personal && data.profile && <ProfileStats profile={data.profile} subjectLabel={subjectLabel} contextId={data.context} />}
      {!personal && (
        <div className="notice notice--muted">
          <InfoIcon />
          <p>Danh sách chung xếp theo độ phổ biến và bộ lọc đã chọn. Không cá nhân hóa và chưa lọc bài đã Accepted của handle này.</p>
        </div>
      )}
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
      Năng lực ước lượng (proxy): <strong>{value}</strong> · Vùng thử thách: chênh rating{' '}
      <strong>{formatSigned(band.low)}</strong> đến <strong>{formatSigned(band.high)}</strong> so với kỹ năng ở các tag của từng bài.
    </p>
  );
}

function Skeleton() {
  return (
    <ol className="problem-list" aria-hidden="true">
      {Array.from({ length: 5 }, (_, i) => <li key={i} className="problem problem--skeleton" />)}
    </ol>
  );
}
