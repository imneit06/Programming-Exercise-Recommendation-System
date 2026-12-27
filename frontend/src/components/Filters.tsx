import { useState, type ReactNode } from 'react';

/** The filters in effect and the handlers to edit them; App owns the state because every page's request uses it. */
export interface FilterControls {
  allTags: string[];
  ratingRange: { min: number; max: number };
  tags: string[];
  onToggleTag: (tag: string) => void;
  rating: { min?: number; max?: number };
  ratingMin: string;
  ratingMax: string;
  onRatingMin: (value: string) => void;
  onRatingMax: (value: string) => void;
  onCommitRating: () => void;
  ratingError: string | null;
  onClearRating: () => void;
  onClearFilters: () => void;
}

function hasRating(filters: FilterControls): boolean {
  return filters.rating.min !== undefined || filters.rating.max !== undefined;
}

/** Removable chips for the active filters, shown wherever they change what is on screen. */
export function FilterChips({ filters }: { filters: FilterControls }) {
  const rating = hasRating(filters);
  if (filters.tags.length === 0 && !rating) return null;
  return (
    <>
      {filters.tags.map((tag) => (
        <button key={tag} type="button" className="chip chip--remove" onClick={() => filters.onToggleTag(tag)} aria-label={`Bỏ lọc tag ${tag}`}>
          {tag} <span aria-hidden="true">×</span>
        </button>
      ))}
      {rating && (
        <button type="button" className="chip chip--remove" onClick={filters.onClearRating} aria-label="Bỏ lọc rating">
          Rating {filters.rating.min ?? '…'}–{filters.rating.max ?? '…'} <span aria-hidden="true">×</span>
        </button>
      )}
      <button type="button" className="link-button" onClick={filters.onClearFilters}>Xóa bộ lọc</button>
    </>
  );
}

/** Toolbar above the recommendation list with the tag and rating filters folded away under it. */
export function FilterBar({ filters, summary, legend }: { filters: FilterControls; summary?: ReactNode; legend?: ReactNode }) {
  const [open, setOpen] = useState(false);
  const active = filters.tags.length + (hasRating(filters) ? 1 : 0);
  return (
    <>
      <div className="filterbar">
        <button type="button" className="button button--secondary button--filter" aria-expanded={open} aria-controls="filter-panel"
          onClick={() => setOpen((v) => !v)}>
          Bộ lọc {active > 0 && <span className="count--badge">{active}</span>} <span aria-hidden="true">{open ? '▴' : '▾'}</span>
        </button>
        {summary}
        <FilterChips filters={filters} />
        {legend}
      </div>
      {filters.ratingError && !open && <p className="field-error" role="alert">{filters.ratingError}</p>}
      <div id="filter-panel" className="filter-panel card" hidden={!open}>
        <fieldset className="field">
          <legend>Tags {filters.tags.length > 0 && <span className="count">({filters.tags.length} đã chọn)</span>}</legend>
          <div className="tag-grid">
            {filters.allTags.map((tag) => {
              const on = filters.tags.includes(tag);
              return (
                <button key={tag} type="button" className={on ? 'chip chip--toggle is-on' : 'chip chip--toggle'}
                  aria-pressed={on} onClick={() => filters.onToggleTag(tag)}>{tag}</button>
              );
            })}
          </div>
          <p className="help">Hiện bài có ít nhất một tag đã chọn.</p>
        </fieldset>

        <fieldset className="field">
          <legend>Rating</legend>
          <div className="inline">
            <label className="visually-hidden" htmlFor="rating-min">Rating tối thiểu</label>
            <input id="rating-min" type="number" inputMode="numeric" step={100} placeholder={String(filters.ratingRange.min)}
              value={filters.ratingMin} onChange={(e) => filters.onRatingMin(e.target.value)} onBlur={filters.onCommitRating}
              onKeyDown={(e) => { if (e.key === 'Enter') filters.onCommitRating(); }} aria-invalid={filters.ratingError !== null} />
            <span aria-hidden="true">–</span>
            <label className="visually-hidden" htmlFor="rating-max">Rating tối đa</label>
            <input id="rating-max" type="number" inputMode="numeric" step={100} placeholder={String(filters.ratingRange.max)}
              value={filters.ratingMax} onChange={(e) => filters.onRatingMax(e.target.value)} onBlur={filters.onCommitRating}
              onKeyDown={(e) => { if (e.key === 'Enter') filters.onCommitRating(); }} aria-invalid={filters.ratingError !== null} />
          </div>
          {filters.ratingError
            ? <p className="field-error" role="alert">{filters.ratingError}</p>
            : <p className="help">Để trống nếu không giới hạn. Bộ lọc này không thay đổi vùng thử thách.</p>}
        </fieldset>
      </div>
    </>
  );
}
