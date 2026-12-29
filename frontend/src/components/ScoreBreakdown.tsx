import type { ComponentId, ScoreBreakdown as Breakdown, ScoreComponent } from '../types';

export const score3 = new Intl.NumberFormat('vi-VN', { minimumFractionDigits: 3, maximumFractionDigits: 3 });
const number2 = new Intl.NumberFormat('vi-VN', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const percent = new Intl.NumberFormat('vi-VN', { style: 'percent', maximumFractionDigits: 1 });
const plain = new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 1 });

export const COMPONENT_LABEL: Record<ComponentId, string> = {
  cf: 'Lọc cộng tác',
  topics: 'Khớp chủ đề',
  difficulty: 'Độ khó',
};

const TITLE: Record<Exclude<Breakdown['model'], 'cf'>, string> = {
  hybrid: 'Điểm Hybrid',
  content: 'Điểm Content (dự phòng)',
};

function signed(value: number): string {
  return value > 0 ? `+${plain.format(value)}` : plain.format(value);
}

/** Contributions on the shared 0-1 score scale, so the filled length is the item's ranking score. */
export function ScoreBar({ components }: { components: ScoreComponent[] }) {
  return (
    <span className="stack" role="img"
      aria-label={components.map((c) => `${COMPONENT_LABEL[c.id]} đóng góp ${score3.format(c.contribution ?? 0)}`).join('; ')}>
      {components.map((c) => (
        <span key={c.id} className={`stack__seg stack__seg--${c.id}`} style={{ width: `${(c.contribution ?? 0) * 100}%` }}
          title={`${COMPONENT_LABEL[c.id]}: ${score3.format(c.contribution ?? 0)}`} />
      ))}
    </span>
  );
}

export function ScoreBreakdown({ breakdown, modelName, id }: { breakdown: Breakdown; modelName: string; id: string }) {
  const { model, components, score } = breakdown;
  if (model === 'cf') return <RawCf breakdown={breakdown} modelName={modelName} id={id} />;
  const terms = components.filter((c) => c.value !== null && (c.applied_weight ?? 0) > 0);
  return (
    <div className="breakdown" id={id}>
      <p>
        {model === 'content' && modelName === 'Content' ? 'Điểm Content' : TITLE[model]}: <strong>{score === null ? '—' : score3.format(score)}</strong>
        <span className="muted"> (thang 0–1; điểm xếp hạng, không phải xác suất giải được)</span>
      </p>
      <ul className="parts">
        {components.map((component) => (
          <li key={component.id} className={`part part--${component.id}`}>
            <span className="part__head">
              <span className={`swatch swatch--${component.id}`} aria-hidden="true" />
              <span className="part__name">{COMPONENT_LABEL[component.id]}</span>
              <PartValue component={component} />
            </span>
            {component.contribution !== null && (component.applied_weight ?? 0) > 0 && (
              <span className="part__meter" aria-hidden="true">
                <span className={`stack__seg--${component.id}`} style={{ width: `${Math.min(100, (component.contribution / (component.applied_weight ?? 1)) * 100)}%` }} />
              </span>
            )}
            <p className="part__why">{explain(component)}</p>
          </li>
        ))}
      </ul>
      <details className="details">
        <summary>Chi tiết cách tính</summary>
        {terms.length > 0 && (
          <p className="breakdown__formula">
            {terms.map((c) => `${number2.format(c.applied_weight ?? 0)} × ${number2.format(c.value ?? 0)}`).join(' + ')}
            {score !== null && ` = ${score3.format(score)}`}
          </p>
        )}
        <ul>
          {components.map((c) => (
            <li key={c.id}>
              {COMPONENT_LABEL[c.id]}: {c.value === null ? 'không có điểm' : `điểm ${score3.format(c.value)}`}
              {c.weight !== null && `, trọng số cấu hình ${percent.format(c.weight)}`}
              {c.value !== null && c.applied_weight !== null && `, áp dụng ${percent.format(c.applied_weight)}`}
              {c.raw_score != null && `, điểm thô ${score3.format(c.raw_score)}`}
              {c.value === null && (c.weight ?? 0) > 0 && ' (trọng số được chia lại cho phần còn lại)'}
            </li>
          ))}
        </ul>
      </details>
    </div>
  );
}

/** What the component added, next to the most it could add (its applied weight). */
function PartValue({ component }: { component: ScoreComponent }) {
  const { contribution, applied_weight: max } = component;
  if (contribution === null) return <span className="part__value muted">không có</span>;
  return (
    <span className="part__value">
      +{score3.format(contribution)}
      {(max ?? 0) > 0 && <span className="part__max"> / tối đa {number2.format(max ?? 0)}</span>}
    </span>
  );
}

/** One plain sentence per component, built only from the numbers the backend returned for this item. */
function explain(component: ScoreComponent): string {
  const { id, value } = component;
  if (component.weight === 0) return 'Không dùng trong cấu hình hiện tại.';
  if (id === 'cf') {
    if (component.cold_item) return 'Bài chưa có trong model BPR-MF, nên phần này bằng 0.';
    if (value === null) return 'User chưa có vector trong model BPR-MF, nên không có phần này.';
    if (component.transform === 'percentile') return `Model BPR-MF xếp bài này ở phân vị ${percent.format(value)} trong các bài ứng viên của user.`;
    return `Điểm BPR-MF, chuẩn hóa min–max trong các bài ứng viên của user, là ${number2.format(value)}.`;
  }
  if (id === 'topics') {
    if (value === null) return 'Chưa có lịch sử chủ đề để so khớp.';
    const matched = component.matched ?? [];
    if (matched.length === 0) return 'Tag của bài không nằm trong các chủ đề user đã làm.';
    return `Trùng chủ đề user đã làm: ${matched.map((m) => `${m.tag} (${percent.format(m.share)})`).join(', ')}.`;
  }
  if (value === null || component.gap == null) return 'Thiếu rating bài hoặc năng lực nên không đánh giá được độ khó.';
  const { gap, band_low: low, band_high: high, distance } = component;
  const range = `[${signed(low ?? 0)}, ${signed(high ?? 0)}]`;
  if (!distance) return `Chênh ${signed(gap)} so với năng lực ở tag của bài, nằm trong vùng ${range}.`;
  return `Chênh ${signed(gap)} so với năng lực ở tag của bài, lệch ${plain.format(distance)} điểm ngoài vùng ${range} nên bị giảm điểm.`;
}

/** ALS/BPR: only their own CF score. It is a raw model score, so it gets no 0-1 bar and no cross-model comparison. */
function RawCf({ breakdown, modelName, id }: { breakdown: Breakdown; modelName: string; id: string }) {
  const component = breakdown.components[0];
  return (
    <div className="breakdown" id={id}>
      <p>Điểm {modelName} (thô): <strong>{breakdown.score === null ? '—' : score3.format(breakdown.score)}</strong></p>
      <p className="part__why">
        {component?.cold_item
          ? 'Bài chưa có trong model, nên nhận điểm sàn thấp hơn mọi bài đã có điểm.'
          : 'Tích vô hướng giữa vector của user và vector của bài, học từ việc ai đã AC bài nào. Điểm chỉ dùng để xếp hạng trong danh sách này, không so sánh được giữa các model hay giữa các user.'}
      </p>
      <p className="part__why">Model này không dùng chủ đề hay độ khó khi chấm điểm.</p>
    </div>
  );
}
