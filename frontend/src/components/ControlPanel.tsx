import { useState, type RefObject } from 'react';
import type { DemoContext, DemoInfo, ModelId } from '../types';

interface Props {
  info: DemoInfo;
  context: DemoContext;
  modelId: ModelId;
  onModel: (id: ModelId) => void;
  sampleId: string;
  onSample: (id: string) => void;
  sampleRef: RefObject<HTMLSelectElement | null>;
  handle: string;
  onHandle: (value: string) => void;
  handleError: string | null;
  onSubmitHandle: () => void;
  tags: string[];
  onToggleTag: (tag: string) => void;
  ratingMin: string;
  ratingMax: string;
  onRatingMin: (value: string) => void;
  onRatingMax: (value: string) => void;
  onCommitRating: () => void;
  ratingError: string | null;
}

export function ControlPanel(props: Props) {
  const { info, context, modelId } = props;
  const model = context.models.find((m) => m.id === modelId);
  const [advancedOpen, setAdvancedOpen] = useState(false);
  const ratingActive = props.ratingMin.trim() !== '' || props.ratingMax.trim() !== '';
  const activeFilters = props.tags.length + (ratingActive ? 1 : 0);
  return (
    <aside className="controls" aria-label="Lựa chọn">
      <h2 className="controls__title">Lựa chọn</h2>
      <div className="field">
        <label htmlFor="model">Model</label>
        <select id="model" value={modelId} onChange={(e) => props.onModel(e.target.value as ModelId)} aria-describedby="model-help">
          {context.models.map((m) => <option key={m.id} value={m.id}>{m.label}</option>)}
        </select>
        <p id="model-help" className="help">{model?.description}</p>
      </div>

      <div className="field">
        <label htmlFor="sample">User mẫu</label>
        <select id="sample" ref={props.sampleRef} value={props.sampleId} onChange={(e) => props.onSample(e.target.value)}>
          <option value="">— Chọn user mẫu —</option>
          {context.samples.map((s) => <option key={s.sample_id} value={s.sample_id}>{s.label} ({s.group})</option>)}
        </select>
      </div>

      <form className="field" noValidate onSubmit={(e) => { e.preventDefault(); props.onSubmitHandle(); }}>
        <label htmlFor="handle">Hoặc nhập handle</label>
        <div className="inline">
          <input id="handle" type="text" autoComplete="off" spellCheck={false} value={props.handle}
            onChange={(e) => props.onHandle(e.target.value)} aria-invalid={props.handleError !== null}
            aria-describedby={props.handleError ? 'handle-error' : 'handle-help'} />
          <button type="submit" className="button button--primary">Gợi ý</button>
        </div>
        {props.handleError
          ? <p id="handle-error" className="field-error" role="alert">{props.handleError}</p>
          : <p id="handle-help" className="help">Chỉ tra trong dữ liệu offline của bundle, không gọi Codeforces.</p>}
      </form>

      <details className="advanced" open={advancedOpen} onToggle={(e) => setAdvancedOpen(e.currentTarget.open)}>
        <summary className="advanced__summary">
          Bộ lọc nâng cao
          {activeFilters > 0 && <span className="count count--badge">{activeFilters} đang bật</span>}
        </summary>
        <div className="advanced__body">
      <fieldset className="field">
        <legend>Tags {props.tags.length > 0 && <span className="count">({props.tags.length} đã chọn)</span>}</legend>
        <div className="tag-grid">
          {info.tags.map((tag) => {
            const on = props.tags.includes(tag);
            return (
              <button key={tag} type="button" className={on ? 'chip chip--toggle is-on' : 'chip chip--toggle'}
                aria-pressed={on} onClick={() => props.onToggleTag(tag)}>{tag}</button>
            );
          })}
        </div>
        <p className="help">Hiện bài có ít nhất một tag đã chọn.</p>
      </fieldset>

      <fieldset className="field">
        <legend>Rating</legend>
        <div className="inline">
          <label className="visually-hidden" htmlFor="rating-min">Rating tối thiểu</label>
          <input id="rating-min" type="number" inputMode="numeric" step={100} placeholder={String(info.rating_range.min)}
            value={props.ratingMin} onChange={(e) => props.onRatingMin(e.target.value)} onBlur={props.onCommitRating}
            onKeyDown={(e) => { if (e.key === 'Enter') props.onCommitRating(); }} aria-invalid={props.ratingError !== null} />
          <span aria-hidden="true">–</span>
          <label className="visually-hidden" htmlFor="rating-max">Rating tối đa</label>
          <input id="rating-max" type="number" inputMode="numeric" step={100} placeholder={String(info.rating_range.max)}
            value={props.ratingMax} onChange={(e) => props.onRatingMax(e.target.value)} onBlur={props.onCommitRating}
            onKeyDown={(e) => { if (e.key === 'Enter') props.onCommitRating(); }} aria-invalid={props.ratingError !== null} />
        </div>
        {props.ratingError
          ? <p className="field-error" role="alert">{props.ratingError}</p>
          : <p className="help">Để trống nếu không giới hạn. Bộ lọc này không thay đổi vùng thử thách.</p>}
      </fieldset>
        </div>
      </details>
    </aside>
  );
}
