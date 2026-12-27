import type { RefObject } from 'react';
import { formatDate } from '../labels';
import type { ContextId, DemoContext, DemoInfo, ModelId } from '../types';

interface Props {
  info: DemoInfo;
  context: DemoContext;
  onContext: (id: ContextId) => void;
  modelId: ModelId;
  onModel: (id: ModelId) => void;
  sampleId: string;
  onSample: (id: string) => void;
  sampleRef: RefObject<HTMLSelectElement | null>;
  handle: string;
  onHandle: (value: string) => void;
  handleError: string | null;
  onSubmitHandle: () => void;
  /** What the collapsed bar on phones says about the current choice. */
  subject: string;
  open: boolean;
  onToggle: () => void;
}

/** The choices shared by every page: data split, user and model. */
export function TopBar(props: Props) {
  const { info, context, modelId } = props;
  const model = context.models.find((m) => m.id === modelId);
  return (
    <header className={props.open ? 'toolbar is-open' : 'toolbar'}>
      <button type="button" className="toolbar__toggle" aria-expanded={props.open} aria-controls="toolbar-fields" onClick={props.onToggle}>
        <span>{context.label} · {props.subject || 'Chưa chọn user'} · {model?.label}</span>
        <span aria-hidden="true">{props.open ? '▴' : '▾'}</span>
      </button>
      <div id="toolbar-fields" className="toolbar__fields">
        <div className="segmented" role="group" aria-label="Bối cảnh dữ liệu">
          {info.contexts.map((c) => (
            <button key={c.id} type="button" aria-pressed={c.id === context.id} onClick={() => props.onContext(c.id)}>{c.label}</button>
          ))}
        </div>

        <div className="toolbar__field">
          <label htmlFor="sample">User mẫu</label>
          <select id="sample" ref={props.sampleRef} value={props.sampleId} onChange={(e) => props.onSample(e.target.value)}>
            <option value="">— Chọn user mẫu —</option>
            {context.samples.map((s) => <option key={s.sample_id} value={s.sample_id}>{s.label} ({s.group})</option>)}
          </select>
        </div>

        <form className="toolbar__field" noValidate onSubmit={(e) => { e.preventDefault(); props.onSubmitHandle(); }}>
          <label htmlFor="handle">Handle</label>
          <input id="handle" type="text" autoComplete="off" spellCheck={false} value={props.handle} placeholder="Tra offline"
            title="Chỉ tra trong dữ liệu offline của bundle, không gọi Codeforces."
            onChange={(e) => props.onHandle(e.target.value)} aria-invalid={props.handleError !== null}
            aria-describedby={props.handleError ? 'handle-error' : undefined} />
          <button type="submit" className="button button--primary">Gợi ý</button>
        </form>

        <div className="toolbar__field">
          <label htmlFor="model">Model</label>
          <select id="model" value={modelId} onChange={(e) => props.onModel(e.target.value as ModelId)} aria-describedby="model-help">
            {context.models.map((m) => <option key={m.id} value={m.id}>{m.label}</option>)}
          </select>
        </div>
      </div>
      {props.handleError && <p id="handle-error" className="field-error" role="alert">{props.handleError}</p>}
      <p className="toolbar__note">
        {context.description} <strong>Dữ liệu tính đến {formatDate(context.data_as_of)}.</strong>
        {' '}<span id="model-help">Model cho danh sách gợi ý: {model?.description}</span>
      </p>
    </header>
  );
}
