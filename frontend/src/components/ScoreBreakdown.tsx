import type { ComponentId, ScoreBreakdown as Breakdown, ScoreComponent } from '../types';

const score3 = new Intl.NumberFormat('vi-VN', { minimumFractionDigits: 3, maximumFractionDigits: 3 });
const number2 = new Intl.NumberFormat('vi-VN', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const percent = new Intl.NumberFormat('vi-VN', { style: 'percent', maximumFractionDigits: 1 });
const plain = new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 1 });

const LABEL: Record<ComponentId, string> = {
  cf: 'CF (người tương tự)',
  topics: 'Topic Matching',
  difficulty: 'Difficulty Matching',
};

const TITLE: Record<Breakdown['model'], string> = {
  hybrid: 'Điểm tổng hợp Hybrid',
  cf: 'Điểm CF',
  content: 'Điểm Content (dự phòng)',
};

function signed(value: number): string {
  return value > 0 ? `+${plain.format(value)}` : plain.format(value);
}

export function ScoreBreakdown({ breakdown, id }: { breakdown: Breakdown; id: string }) {
  const { model, components, score } = breakdown;
  if (model === 'cf') return <RawCf breakdown={breakdown} id={id} />;
  const used = components.filter((c) => c.contribution !== null);
  const top = used.length > 1 ? used.reduce((a, b) => ((b.contribution ?? 0) > (a.contribution ?? 0) ? b : a)) : null;
  return (
    <div className="breakdown" id={id}>
      <p className="breakdown__total">
        {TITLE[model]}: <strong>{score === null ? '—' : score3.format(score)}</strong>
        <span className="breakdown__scale"> (thang 0–1, là điểm xếp hạng, không phải xác suất giải được)</span>
      </p>
      <Formula components={components} score={score} />
      <StackedBar components={components} />
      <ul className="parts">
        {components.map((component) => <Part key={component.id} component={component} />)}
      </ul>
      {top && (
        <p className="breakdown__summary">
          Thành phần đóng góp nhiều nhất: <strong>{LABEL[top.id]}</strong> ({score3.format(top.contribution ?? 0)} trên tổng {score === null ? '—' : score3.format(score)}).
        </p>
      )}
    </div>
  );
}

/** weight x value terms exactly as the backend combined them; nothing is recomputed here. */
function Formula({ components, score }: { components: ScoreComponent[]; score: number | null }) {
  const terms = components.filter((c) => c.value !== null && (c.applied_weight ?? 0) > 0);
  if (terms.length === 0) return null;
  return (
    <p className="breakdown__formula" aria-label="Công thức điểm tổng hợp">
      {terms.map((c, index) => (
        <span key={c.id}>{index > 0 && ' + '}{number2.format(c.applied_weight ?? 0)} × {number2.format(c.value ?? 0)}</span>
      ))}
      {score !== null && <> = <strong>{score3.format(score)}</strong></>}
    </p>
  );
}

function StackedBar({ components }: { components: ScoreComponent[] }) {
  return (
    <div className="stack" role="img"
      aria-label={components.map((c) => `${LABEL[c.id]} đóng góp ${c.contribution === null ? 'không có' : score3.format(c.contribution)}`).join('; ')}>
      {components.map((c) => c.contribution !== null && c.contribution > 0 && (
        <span key={c.id} className={`stack__seg stack__seg--${c.id}`} style={{ width: `${c.contribution * 100}%` }} title={`${LABEL[c.id]}: ${score3.format(c.contribution)}`} />
      ))}
    </div>
  );
}

function Part({ component }: { component: ScoreComponent }) {
  const { id, value, weight, applied_weight: applied, contribution } = component;
  const missing = value === null;
  return (
    <li className="part">
      <div className="part__head">
        <span className={`swatch swatch--${id}`} aria-hidden="true" />
        <span className="part__name">{LABEL[id]}</span>
        <span className="part__value">{missing ? 'Không có dữ liệu' : `Điểm ${score3.format(value)}`}</span>
      </div>
      <div className="part__track" aria-hidden="true">
        {!missing && <span className={`part__fill part__fill--${id}`} style={{ width: `${Math.min(1, Math.max(0, value)) * 100}%` }} />}
      </div>
      <p className="part__meta">
        {weight !== null && <>Trọng số cấu hình {percent.format(weight)}</>}
        {!missing && applied !== null && <> · áp dụng {percent.format(applied)}</>}
        {!missing && contribution !== null && <> · đóng góp {score3.format(contribution)}</>}
        {missing && weight !== null && weight > 0 && <> · thành phần này không có nên trọng số được chia lại cho các thành phần còn lại</>}
        {weight === 0 && <> · không dùng trong cấu hình hiện tại</>}
      </p>
      <p className="part__why">{explain(component)}</p>
    </li>
  );
}

/** Plain-language reason built only from the numbers the backend returned for this item. */
function explain(component: ScoreComponent): string {
  const { id, value } = component;
  if (id === 'cf') {
    if (component.cold_item) return 'Bài chưa có trong model CF, nên nhận điểm sàn thay vì bằng chứng từ người dùng tương tự.';
    if (value === null) return 'User chưa có vector trong model CF, nên không có điểm CF.';
    const raw = component.raw_score == null ? '' : ` (điểm thô ${score3.format(component.raw_score)})`;
    if (component.transform === 'minmax') {
      return `Điểm thô của model CF${raw} được chuẩn hóa min–max trong các bài ứng viên của user này, ra ${score3.format(value)}; cao hơn nghĩa là người có lịch sử tương tự giải bài này nhiều hơn.`;
    }
    return `Bài nằm ở phân vị ${percent.format(value)} trong các bài ứng viên của user này${raw}; cao hơn nghĩa là người có lịch sử tương tự giải bài này nhiều hơn.`;
  }
  if (id === 'topics') {
    if (value === null) return 'Chưa có Topic Preferences nên không so khớp được chủ đề.';
    const matched = component.matched ?? [];
    if (matched.length === 0) return 'Các tag của bài không nằm trong chủ đề user đã làm, nên độ tương đồng bằng 0.';
    return `Khớp chủ đề user hay làm: ${matched.map((m) => `${m.tag} (${percent.format(m.share)})`).join(', ')}. Điểm là độ tương đồng cosine giữa tag của bài và Topic Preferences.`;
  }
  if (value === null || component.gap == null) return 'Thiếu rating bài hoặc năng lực nên không đánh giá được độ khó.';
  const { gap, band_low: low, band_high: high, distance, tau } = component;
  const range = `[${signed(low ?? 0)}, ${signed(high ?? 0)}]`;
  if (!distance) return `Chênh lệch rating so với năng lực tag là ${signed(gap)}, nằm trong vùng thử thách ${range}, nên đạt điểm tối đa.`;
  return `Chênh lệch rating so với năng lực tag là ${signed(gap)}, lệch ${plain.format(distance)} điểm ngoài vùng thử thách ${range}; điểm giảm dần theo độ lệch (τ = ${plain.format(tau ?? 0)}).`;
}

/** ALS/BPR: only their own CF score. It is a raw model score, so it gets no 0-1 bar and no cross-model comparison. */
function RawCf({ breakdown, id }: { breakdown: Breakdown; id: string }) {
  const component = breakdown.components[0];
  return (
    <div className="breakdown" id={id}>
      <p className="breakdown__total">
        Điểm CF thô: <strong>{breakdown.score === null ? '—' : score3.format(breakdown.score)}</strong>
      </p>
      <p className="part__why">
        {component?.cold_item
          ? 'Bài chưa có trong model, nên nhận điểm sàn thấp hơn mọi bài đã có điểm.'
          : 'Tích vô hướng giữa vector của user và vector của bài trong model. Đây là điểm thô để xếp hạng trong danh sách này; không nằm trên thang 0–1 và không so sánh được giữa các model hay giữa các user.'}
      </p>
      <p className="part__why">Model này không dùng Topic hay Difficulty trong điểm, nên chỉ có một thành phần.</p>
    </div>
  );
}
