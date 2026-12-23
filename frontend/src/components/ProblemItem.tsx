import { useState } from 'react';
import { BAND_LABEL, formatSigned, REASON_LABEL } from '../labels';
import type { RecommendedProblem } from '../types';
import { ExternalLinkIcon } from './Icons';
import { ScoreBreakdown } from './ScoreBreakdown';

interface Props {
  rank: number;
  problem: RecommendedProblem;
  /** True when the list is a cold-start fallback or the generic list rather than the model's personalized output. */
  fallback?: boolean;
}

export function ProblemItem({ rank, problem, fallback = false }: Props) {
  const band = problem.band_position;
  const [open, setOpen] = useState(false);
  const panelId = `breakdown-${rank}`;
  return (
    <li className={fallback ? 'problem problem--fallback' : 'problem'}>
      <span className="problem__rank" aria-hidden="true">{rank}</span>
      <div className="problem__body">
        <div className="problem__head">
          <h3 className="problem__title">
            <span className="problem__id">{problem.problem_id}</span> {problem.name}
          </h3>
          <a className="icon-link" href={problem.url} target="_blank" rel="noopener noreferrer"
            aria-label={`Mở bài ${problem.problem_id} trên Codeforces (cần Internet)`}>
            <ExternalLinkIcon />
          </a>
        </div>
        <div className="problem__meta">
          <span className={`rating rating--${band ?? 'none'}`}>
            {problem.rating === null ? 'Chưa có rating' : `Rating ${problem.rating}`}
            {band && (
              <span className="rating__band">
                {' · '}{BAND_LABEL[band]}{problem.gap !== null && `, ${formatSigned(Math.round(problem.gap))}`}
              </span>
            )}
          </span>
          {problem.tags.map((tag) => <span key={tag} className="chip">{tag}</span>)}
        </div>
        {problem.reasons.length > 0 && (
          <p className="problem__reasons">
            <span className="visually-hidden">Lý do gợi ý: </span>
            {problem.reasons.map((r) => REASON_LABEL[r]).join(' · ')}
          </p>
        )}
        {problem.breakdown && (
          <>
            <button type="button" className="breakdown-toggle" aria-expanded={open} aria-controls={panelId} onClick={() => setOpen((v) => !v)}>
              <span aria-hidden="true">{open ? '▾' : '▸'}</span> {open ? 'Ẩn điểm thành phần' : 'Xem điểm thành phần'}
            </button>
            {open && <ScoreBreakdown breakdown={problem.breakdown} id={panelId} />}
          </>
        )}
      </div>
    </li>
  );
}
