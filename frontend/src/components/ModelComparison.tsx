import { useMemo, useState } from 'react';
import {
  buildRankRows, difficultyAxis, overlapSummary, pairOverlaps, summarizeDifficulty,
  type DifficultyAxis, type DifficultySummary, type ModelList,
} from '../compare';
import { BAND_LABEL, flagLabel } from '../labels';
import type { ModelId, ModelInfo, RecommendationResponse } from '../types';
import { useModelComparison, type ComparisonBase } from '../useModelComparison';
import { AlertIcon, ExternalLinkIcon } from './Icons';
import { Term } from './Term';

interface Props {
  /** The request behind the Khuyến nghị tab minus its model: same user, split, filters and K for every list. */
  base: ComparisonBase;
  models: ModelInfo[];
  /** The tab is mounted all the time but only fetches while it is the visible one. */
  active: boolean;
  subjectLabel: string;
  contextLabel: string;
}

const MIN_MODELS = 2;

/** Hues kept apart from the difficulty-band colors. Identity is also carried by the model name next to every mark. */
const MODEL_COLOR: Record<ModelId, string> = { hybrid: '#2563eb', als: '#9333ea', bpr: '#0e7490' };

export function ModelComparison({ base, models, active, subjectLabel, contextLabel }: Props) {
  const [selected, setSelected] = useState<ModelId[]>(() => models.map((m) => m.id));
  const label = (id: ModelId) => models.find((m) => m.id === id)?.label ?? id;
  // Keep the order of the model list, whatever order the boxes were ticked in.
  const ordered = useMemo(() => models.map((m) => m.id).filter((id) => selected.includes(id)), [models, selected]);
  const { entries, retry } = useModelComparison(base, ordered, active);

  const toggle = (id: ModelId) => setSelected((current) => (current.includes(id) ? current.filter((m) => m !== id) : [...current, id]));

  const loaded = ordered.flatMap((id) => {
    const entry = entries[id];
    return entry?.status === 'success' ? [{ id, data: entry.data }] : [];
  });
  const pending = ordered.filter((id) => entries[id]?.status !== 'success' && entries[id]?.status !== 'error').length;
  const failed = ordered.flatMap((id) => {
    const entry = entries[id];
    return entry?.status === 'error' ? [{ id, message: entry.error.message }] : [];
  });
  const lists: ModelList[] = loaded.map(({ id, data }) => ({ model: id, items: data.items }));

  return (
    <div className="cmp">
      <fieldset className="cmp-select">
        <legend>Model so sánh (chọn ít nhất {MIN_MODELS})</legend>
        <div className="cmp-select__options">
          {models.map((m) => {
            const checked = selected.includes(m.id);
            return (
              <label key={m.id} className="cmp-option">
                <input type="checkbox" checked={checked} disabled={checked && selected.length <= MIN_MODELS} onChange={() => toggle(m.id)} />
                <span className="cmp-swatch" style={{ background: MODEL_COLOR[m.id] }} aria-hidden="true" />
                {m.label}
              </label>
            );
          })}
        </div>
      </fieldset>

      <p className="cmp-scope">
        Cùng user <strong>{subjectLabel}</strong> · split <strong>{contextLabel}</strong> · bộ lọc: {describeFilters(base)} · Top-{base.k}.
        {' '}Chỉ so <Term id="rank"><strong>thứ hạng</strong></Term> và độ khó vì điểm mỗi model nằm trên thang khác nhau.
      </p>

      <p className="visually-hidden" aria-live="polite">{pending > 0 ? 'Đang tải danh sách các model.' : ''}</p>
      {pending > 0 && <p className="hint">Đang tải {loaded.length}/{ordered.length} model…</p>}
      {pending > 0 && lists.length < MIN_MODELS && (
        <div aria-hidden="true" className="cmp">
          <div className="skeleton-stats">{Array.from({ length: 4 }, (_, i) => <div key={i} className="skeleton skeleton--stat" />)}</div>
          <div className="skeleton skeleton--block" />
        </div>
      )}
      {failed.length > 0 && (
        <div className="notice notice--error" role="alert">
          <AlertIcon />
          <div>
            <ul>{failed.map((f) => <li key={f.id}><strong>{label(f.id)}:</strong> {f.message}</li>)}</ul>
            <button type="button" className="button button--secondary" onClick={retry}>Thử lại</button>
          </div>
        </div>
      )}

      {lists.length < MIN_MODELS
        ? (pending > 0 || failed.length > 0 ? null : <p className="hint">Chọn ít nhất {MIN_MODELS} model để so sánh.</p>)
        : <Comparison loaded={loaded} lists={lists} label={label} k={base.k} />}
    </div>
  );
}

function describeFilters(base: ComparisonBase): string {
  const parts: string[] = [];
  if (base.tags?.length) parts.push(`tags ${base.tags.join(', ')}`);
  if (base.rating_min !== undefined || base.rating_max !== undefined) parts.push(`rating ${base.rating_min ?? '…'}–${base.rating_max ?? '…'}`);
  return parts.length ? parts.join('; ') : 'không lọc';
}

function Comparison({ loaded, lists, label, k }: {
  loaded: { id: ModelId; data: RecommendationResponse }[]; lists: ModelList[]; label: (id: ModelId) => string; k: number;
}) {
  const rows = useMemo(() => buildRankRows(lists), [lists]);
  const pairs = useMemo(() => pairOverlaps(lists), [lists]);
  const summary = useMemo(() => overlapSummary(rows, lists), [rows, lists]);
  const axis = useMemo(() => difficultyAxis(lists), [lists]);
  const difficulty = useMemo(() => lists.map((l) => summarizeDifficulty(l, axis)), [lists, axis]);
  const maxBucket = Math.max(1, ...difficulty.flatMap((d) => d.buckets));

  const candidateCounts = new Set(loaded.map((l) => l.data.candidates_after_filter));
  const fallbacks = loaded.filter((l) => l.data.items.some((i) => i.score_source.startsWith('user_fallback')));

  return (
    <>
      {candidateCounts.size > 1 && (
        <div className="notice notice--warning">
          <AlertIcon />
          <p>Các model báo số ứng viên sau lọc khác nhau ({[...candidateCounts].join(' / ')}), nên danh sách có thể không cùng tập ứng viên.</p>
        </div>
      )}
      {fallbacks.map(({ id, data }) => (
        <div key={id} className="notice notice--warning">
          <AlertIcon />
          <p>
            <strong>{label(id)}</strong> dùng phương án dự phòng cho user này ({data.fallback_flags.map(flagLabel).join(' ') || 'Content'}),
            nên danh sách của nó không phải đầu ra của chính model {label(id)}.
          </p>
        </div>
      ))}
      <section className="cmp-section" aria-labelledby="cmp-overlap">
        <h3 id="cmp-overlap">Bài trùng nhau</h3>
        <p className="cmp-lead">
          <strong>{summary.inAll}</strong> bài có ở cả {lists.length} model · <strong>{summary.union}</strong> bài khác nhau trong tất cả danh sách
          {' '}· chỉ riêng một model: {lists.map((l) => `${label(l.model)} ${summary.only[l.model] ?? 0}`).join(', ')}
        </p>
        <ul className="cmp-pairs">
          {pairs.map((p) => (
            <li key={`${p.a}-${p.b}`}>
              <span className="cmp-pairs__name">{label(p.a)} ∩ {label(p.b)}</span>
              <span className="bar-row__track" role="img" aria-label={`${p.shared} trên ${p.possible} bài trùng`}>
                <span className="cmp-pairs__fill" style={{ width: `${p.possible ? (p.shared / p.possible) * 100 : 0}%` }} />
              </span>
              <span className="cmp-pairs__value">{p.shared}/{p.possible} bài</span>
            </li>
          ))}
        </ul>
      </section>

      <section className="cmp-section" aria-labelledby="cmp-band">
        <h3 id="cmp-band">Tỷ lệ dễ / vừa sức / khó</h3>
        <ul className="bandmix">
          {difficulty.map((d) => <BandRow key={d.model} d={d} label={label(d.model)} />)}
        </ul>
        <p className="bandmix__legend">
          {BANDS.filter((b) => b !== 'unknown' || difficulty.some((d) => d.band.unknown > 0)).map((b) => (
            <span key={b}><span className={`swatch band--${b}`} aria-hidden="true" />{BAND_NAME[b]}</span>
          ))}
        </p>
        <p className="chart__note">
          <Term id="band">Vùng thử thách</Term> lấy từ backend, tính theo năng lực ước lượng của user ở từng tag. Độ khó và năng lực chỉ là proxy.
        </p>
      </section>

      <section className="cmp-section" aria-labelledby="cmp-diff">
        <h3 id="cmp-diff">Phân bố độ khó</h3>
        {axis ? (
          <div className="cmp-dist" style={{ gridTemplateColumns: `minmax(90px, 130px) repeat(${axis.count}, minmax(0, 1fr))` }}>
            {difficulty.map((d) => <DistRow key={d.model} d={d} axis={axis} maxBucket={maxBucket} label={label(d.model)} />)}
            <span />
            {Array.from({ length: axis.count }, (_, i) => <span key={i} className="cmp-dist__tick">{axis.start + i * axis.size}</span>)}
          </div>
        ) : <p className="hint">Không có bài nào có rating để vẽ phân bố.</p>}
        {axis && <p className="chart__note">Mỗi cột là một khoảng rating rộng {axis.size}, nhãn là cận dưới; chiều cao dùng chung thang cho mọi model.</p>}
        <div className="cmp-scroll">
          <table className="cmp-table cmp-table--stats">
            <caption className="visually-hidden">Tóm tắt độ khó của từng danh sách</caption>
            <thead>
              <tr>
                <th scope="col">Model</th>
                <th scope="col">Rating trung vị</th>
                <th scope="col">Khoảng rating</th>
              </tr>
            </thead>
            <tbody>
              {difficulty.map((d) => (
                <tr key={d.model}>
                  <th scope="row"><ModelName id={d.model} label={label(d.model)} /></th>
                  <td>{d.median === null ? '—' : d.median}</td>
                  <td>{d.min === null ? '—' : d.min === d.max ? d.min : `${d.min}–${d.max}`}{d.unrated > 0 && ` (+${d.unrated} chưa có rating)`}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="cmp-section" aria-labelledby="cmp-rank">
        <h3 id="cmp-rank">Chi tiết thứ hạng từng bài</h3>
        <div className="cmp-scroll">
          <table className="cmp-table">
            <caption className="visually-hidden">Vị trí của mỗi bài trong Top-{k} của từng model</caption>
            <thead>
              <tr>
                <th scope="col">Bài</th>
                {lists.map((l) => <th key={l.model} scope="col" className="cmp-table__rank"><ModelName id={l.model} label={label(l.model)} /></th>)}
                <th scope="col" className="cmp-table__rank">Số model</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.problem.problem_id} className={row.count === lists.length ? 'is-shared' : undefined}>
                  <th scope="row">
                    <span className="problem__id">{row.problem.problem_id}</span> {row.problem.name}
                    <span className="cmp-table__sub">
                      <span className={`rating rating--${row.problem.band_position ?? 'none'}`}>
                        {row.problem.rating === null ? 'Chưa có rating' : row.problem.rating}
                        {row.problem.band_position && ` · ${BAND_LABEL[row.problem.band_position]}`}
                      </span>
                      {' '}
                      <a className="icon-link" href={row.problem.url} target="_blank" rel="noopener noreferrer"
                        aria-label={`Mở bài ${row.problem.problem_id} trên Codeforces (cần Internet)`}><ExternalLinkIcon /></a>
                    </span>
                  </th>
                  {lists.map((l) => {
                    const rank = row.ranks[l.model];
                    return (
                      <td key={l.model} className="cmp-table__rank">
                        {rank === undefined
                          ? <><span aria-hidden="true">—</span><span className="visually-hidden">không có trong top</span></>
                          : <span className="cmp-rank" style={{ borderColor: MODEL_COLOR[l.model] }}><span className="visually-hidden">hạng </span>{rank}</span>}
                      </td>
                    );
                  })}
                  <td className="cmp-table__rank">{row.count}/{lists.length}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}

const BANDS = ['below', 'within', 'above', 'unknown'] as const;
const BAND_NAME: Record<(typeof BANDS)[number], string> = { ...BAND_LABEL, unknown: 'Chưa xác định' };

/** Share of one list per difficulty band; counts are written out so color is not the only cue. */
function BandRow({ d, label }: { d: DifficultySummary; label: string }) {
  const share = (count: number) => (d.total ? (count / d.total) * 100 : 0);
  const shown = BANDS.filter((b) => d.band[b] > 0);
  const text = shown.map((b) => `${BAND_NAME[b]} ${d.band[b]}/${d.total}`).join(', ') || 'không có bài';
  return (
    <li className="bandmix__row">
      <ModelName id={d.model} label={label} />
      <span className="bandmix__bar" role="img" aria-label={`${label}: ${text}`}>
        {shown.map((b) => (
          <span key={b} className={`bandmix__seg band--${b}`} style={{ width: `${share(d.band[b])}%` }} title={`${BAND_NAME[b]}: ${d.band[b]}/${d.total}`}>
            {share(d.band[b]) >= 15 && `${Math.round(share(d.band[b]))}%`}
          </span>
        ))}
      </span>
      <span className="bandmix__text">{text}</span>
    </li>
  );
}

function ModelName({ id, label }: { id: ModelId; label: string }) {
  return (
    <span className="cmp-name">
      <span className="cmp-swatch" style={{ background: MODEL_COLOR[id] }} aria-hidden="true" />
      {label}
    </span>
  );
}

function DistRow({ d, axis, maxBucket, label }: { d: DifficultySummary; axis: DifficultyAxis; maxBucket: number; label: string }) {
  const description = d.buckets
    .map((count, i) => (count ? `${axis.start + i * axis.size}–${axis.start + (i + 1) * axis.size - 1}: ${count} bài` : null))
    .filter(Boolean)
    .join('; ');
  return (
    <>
      <span className="cmp-dist__label"><ModelName id={d.model} label={label} /></span>
      {d.buckets.map((count, i) => (
        <span key={i} className="cmp-dist__cell" role={i === 0 ? 'img' : undefined} aria-label={i === 0 ? `${label}: ${description || 'không có bài có rating'}` : undefined}
          aria-hidden={i === 0 ? undefined : true}>
          <span className="cmp-dist__count">{count || ''}</span>
          <span className="cmp-dist__bar" style={{ height: `calc((100% - var(--count-h)) * ${count / maxBucket})`, background: MODEL_COLOR[d.model] }} />
        </span>
      ))}
    </>
  );
}
