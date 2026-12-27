import { useState } from 'react';
import { BAND_LABEL, formatSigned } from '../labels';
import type { RecommendedProblem } from '../types';
import { ExternalLinkIcon } from './Icons';
import { ScoreBar, ScoreBreakdown, score3 } from './ScoreBreakdown';

interface Props {
  rank: number;
  problem: RecommendedProblem;
  /** Display name of the requested model, for the score explanation. */
  modelName: string;
  /** True when the list is a cold-start fallback or the generic list rather than the model's personalized output. */
  fallback?: boolean;
  /** Preview row: no score column or explanation, which live on the full list. */
  compact?: boolean;
}

export function ProblemItem({ rank, problem, modelName, fallback = false, compact = false }: Props) {
  const band = problem.band_position;
  const [open, setOpen] = useState(false);
  const panelId = `breakdown-${rank}`;
  const breakdown = compact ? null : problem.breakdown;
  // ALS/BPR return one raw CF score: there is no 0-1 bar and no component mix to show for them.
  const mix = breakdown && breakdown.model !== 'cf' ? breakdown.components.filter((c) => (c.contribution ?? 0) > 0) : [];
  return (
    <li className={fallback ? 'problem problem--fallback' : 'problem'}>
      <span className="problem__rank" aria-hidden="true">{rank}</span>
      <div className="problem__body">
        <h3 className="problem__title">
          <a href={problem.url} target="_blank" rel="noopener noreferrer"
            aria-label={`Mở bài ${problem.problem_id} ${problem.name} trên Codeforces (cần Internet)`}>
            <span className="problem__id">{problem.problem_id}</span> {problem.name} <ExternalLinkIcon />
          </a>
        </h3>
        <div className="problem__meta">
          {problem.tags.map((tag) => <span key={tag} className="chip">{tag}</span>)}
        </div>
      </div>
      <div className={`challenge challenge--${band ?? 'none'}`}>
        <strong className="challenge__rating"><span className="visually-hidden">Rating </span>{problem.rating ?? '—'}</strong>
        <span className="challenge__band">
          {problem.rating === null ? 'Chưa có rating' : !band ? 'Chưa rõ mức'
            : <>{BAND_LABEL[band]}{problem.gap !== null && <span className="challenge__gap"> {formatSigned(Math.round(problem.gap))}</span>}</>}
        </span>
      </div>
      {breakdown && (
        <div className="problem__score">
          {mix.length > 0 && breakdown.score !== null && (
            <>
              <span className="problem__points">Điểm <strong>{score3.format(breakdown.score)}</strong></span>
              <ScoreBar components={mix} />
            </>
          )}
          <button type="button" className="link-button" aria-expanded={open} aria-controls={panelId} onClick={() => setOpen((v) => !v)}>
            {open ? 'Ẩn giải thích ▴' : 'Vì sao có điểm này ▾'}
          </button>
        </div>
      )}
      {breakdown && open && <ScoreBreakdown breakdown={breakdown} modelName={modelName} id={panelId} />}
    </li>
  );
}
