import { useState } from 'react';
import type { ProfileSkill, UserProfile } from '../types';
import { InfoIcon } from './Icons';

const numbers = new Intl.NumberFormat('vi-VN');
const percent = new Intl.NumberFormat('vi-VN', { style: 'percent', maximumFractionDigits: 1 });
const decimals = new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 1 });
const evidenceNumber = new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 2 });
const SKILLS_COLLAPSED = 10;

/** Evidence weight for display. The backend rounds to 2 decimals, so a tag just under the threshold must never read as having reached it. */
function formatEvidence(value: number, need: number, sufficient: boolean): string {
  if (sufficient) return evidenceNumber.format(value);
  const justBelow = Math.round((need - 0.01) * 100) / 100;
  return evidenceNumber.format(Math.min(Math.floor(value * 100) / 100, justBelow));
}

// Codeforces ratings start at 800; bars start there so that short bars still read as "near the floor".
const RATING_FLOOR = 800;

const WINDOW_LABEL: Record<string, string> = { all: 'toàn bộ lịch sử trước mốc dữ liệu', '12_months': '12 tháng trước mốc dữ liệu' };

function ratingDomain(profile: UserProfile): [number, number] {
  const values = profile.skills.map((skill) => skill.value);
  if (profile.global_proficiency !== null) values.push(profile.global_proficiency);
  const top = Math.max(RATING_FLOOR + 800, ...values);
  return [RATING_FLOOR, Math.ceil((top + 50) / 100) * 100];
}

function position(value: number, [low, high]: [number, number]): number {
  return Math.min(100, Math.max(0, ((value - low) / (high - low)) * 100));
}

export function ProfileStats({ profile, subjectLabel, contextId }: { profile: UserProfile; subjectLabel: string; contextId: string }) {
  const { counts, estimator } = profile;
  const quantile = decimals.format(estimator.quantile * 100);
  return (
    <section className="profile-stats" aria-label="Thống kê hồ sơ người dùng">
      <p className="profile__scope">
        {subjectLabel} · chỉ gồm lịch sử trước mốc dữ liệu
        {contextId === 'random_ac' && ', đã ẩn các cặp AC bị giữ lại để đánh giá'}
      </p>
      <dl className="stats">
        <Stat label="Năng lực toàn cục (proxy)" value={profile.global_proficiency === null ? 'Chưa đủ dữ liệu' : String(profile.global_proficiency)}
          note={profile.global_proficiency === null ? `Cần ≥ ${estimator.min_evidence} bài AC khác nhau có rating` : `Phân vị ${quantile}% rating các bài AC`} muted={profile.global_proficiency === null} />
        <Stat label="Bài đã AC" value={numbers.format(counts.accepted)}
          note={counts.accepted_unrated > 0 ? `${numbers.format(counts.accepted_unrated)} bài chưa có rating` : 'Mọi bài đều có rating'} />
        <Stat label="Bài đã thử" value={numbers.format(counts.attempted)} note="Gồm cả bài đã AC" />
        <Stat label="Đã thử, chưa AC" value={numbers.format(counts.attempted_not_accepted)} note="Có nộp bài nhưng chưa Accepted" />
      </dl>
    </section>
  );
}

export function ProfileCharts({ profile }: { profile: UserProfile }) {
  const { estimator } = profile;
  return (
    <div className="profile">
      <div className="profile__grid">
        <SkillChart profile={profile} />
        <TopicChart profile={profile} />
      </div>
      <RatingHistogram profile={profile} />

      <p className="profile__method">
        <InfoIcon />
        <span>
          <strong>Năng lực</strong> (thanh xanh navy) đo mức rating thường giải được ở từng tag, tính từ bài đã AC có rating trong {WINDOW_LABEL[estimator.window] ?? estimator.window}.{' '}
          <strong>Mức độ quan tâm</strong> (thanh xanh lục) chỉ là tỷ lệ tag trong các bài đã thử, không cho biết người dùng giỏi hay yếu tag đó.
          Cả hai là giá trị ước lượng (proxy) tại mốc dữ liệu, không phải trạng thái hiện tại của tài khoản.
        </span>
      </p>
    </div>
  );
}

function Stat({ label, value, note, muted = false }: { label: string; value: string; note: string; muted?: boolean }) {
  return (
    <div className={muted ? 'stat stat--muted' : 'stat'}>
      <dt className="stat__label">{label}</dt>
      <dd className="stat__value">{value}</dd>
      <dd className="stat__note">{note}</dd>
    </div>
  );
}

function SkillChart({ profile }: { profile: UserProfile }) {
  const [expanded, setExpanded] = useState(false);
  const { estimator } = profile;
  const domain = ratingDomain(profile);
  const marker = profile.global_proficiency === null ? null : position(profile.global_proficiency, domain);
  const total = profile.skill_tags.sufficient + profile.skill_tags.insufficient;
  const rows = expanded ? profile.skills : profile.skills.slice(0, SKILLS_COLLAPSED);
  const more = profile.skills.length - SKILLS_COLLAPSED;
  const need = decimals.format(estimator.tag_min_evidence);
  return (
    <div className="chart" aria-labelledby="skill-title">
      <h4 id="skill-title" className="chart__title">Năng lực theo chủ đề</h4>
      <p className="chart__sub">Rating ước lượng theo tag (thang {domain[0]}–{domain[1]})</p>
      {profile.skills.length === 0 ? (
        <p className="chart__empty">Chưa có tag nào đủ dữ liệu: cần ≥ {estimator.min_evidence} bài AC khác nhau có rating để ước lượng năng lực.</p>
      ) : (
        <>
          <ul className="bars">
            {rows.map((skill) => <SkillRow key={skill.tag} skill={skill} domain={domain} marker={marker} need={estimator.tag_min_evidence} />)}
          </ul>
          {more > 0 && (
            <button type="button" className="button button--secondary button--small" aria-expanded={expanded} onClick={() => setExpanded((v) => !v)}>
              {expanded ? 'Thu gọn' : `Xem thêm ${more} tag`}
            </button>
          )}
          <p className="chart__legend">
            <span className="swatch swatch--skill" aria-hidden="true" /> Đủ bằng chứng
            <span className="swatch swatch--thin" aria-hidden="true" /> Thiếu bằng chứng
            {marker !== null && <><span className="swatch swatch--marker" aria-hidden="true" /> Năng lực toàn cục</>}
          </p>
          <p className="chart__note">
            <strong>Trọng số bằng chứng:</strong> mỗi bài AC có rating đóng góp 1, chia đều cho các tag của bài (bài có 2 tag cho mỗi tag 0,5).
            Tag đủ bằng chứng khi trọng số ≥ {need}.
          </p>
          <p className="chart__note">
            Tổng {total} tag: {profile.skill_tags.sufficient} đủ bằng chứng, {profile.skill_tags.insufficient} thiếu bằng chứng.
            Với tag thiếu bằng chứng, giá trị chỉ là số đã kéo về năng lực toàn cục và xếp hạng dùng năng lực toàn cục thay cho nó.
            {total > profile.skills.length && ` Danh sách có ${profile.skills.length} tag nhiều bằng chứng nhất.`}
          </p>
        </>
      )}
    </div>
  );
}

function SkillRow({ skill, domain, marker, need }: { skill: ProfileSkill; domain: [number, number]; marker: number | null; need: number }) {
  const width = position(skill.value, domain);
  const weight = formatEvidence(skill.evidence, need, skill.sufficient);
  return (
    <li className="bar-row">
      <span className="bar-row__label">{skill.tag}</span>
      <span className="bar-row__track" aria-hidden="true">
        <span className={skill.sufficient ? 'bar bar--skill' : 'bar bar--thin'} style={{ width: `${width}%` }} />
        {marker !== null && <span className="bar-row__marker" style={{ left: `${marker}%` }} />}
      </span>
      <span className="bar-row__value">
        {skill.sufficient ? skill.value : <span className="muted">≈{skill.value}</span>}
        {skill.sufficient
          ? <span className="bar-row__hint">Trọng số {weight}</span>
          : <span className="bar-row__flag">Thiếu: {weight} / {decimals.format(need)}</span>}
      </span>
    </li>
  );
}

function TopicChart({ profile }: { profile: UserProfile }) {
  const rows = profile.topic_preferences;
  const top = Math.max(0.01, ...rows.map((row) => row.share), profile.topic_other_share ?? 0);
  return (
    <div className="chart" aria-labelledby="topic-title">
      <h4 id="topic-title" className="chart__title">Mức độ quan tâm theo chủ đề</h4>
      <p className="chart__sub">Tỷ lệ tag trong các bài đã thử (tổng 100%)</p>
      {rows.length === 0 ? (
        <p className="chart__empty">Chưa có lịch sử tương tác nên chưa tính được mức độ quan tâm.</p>
      ) : (
        <ul className="bars">
          {rows.map((row) => <TopicRow key={row.tag} label={row.tag} share={row.share} top={top} />)}
          {profile.topic_other_share !== null && profile.topic_other_share > 0 && (
            <TopicRow label="Các tag khác" share={profile.topic_other_share} top={top} other />
          )}
        </ul>
      )}
    </div>
  );
}

function TopicRow({ label, share, top, other = false }: { label: string; share: number; top: number; other?: boolean }) {
  return (
    <li className="bar-row">
      <span className="bar-row__label">{label}</span>
      <span className="bar-row__track" aria-hidden="true">
        <span className={other ? 'bar bar--other' : 'bar bar--interest'} style={{ width: `${(share / top) * 100}%` }} />
      </span>
      <span className="bar-row__value">{percent.format(share)}</span>
    </li>
  );
}

function RatingHistogram({ profile }: { profile: UserProfile }) {
  const { buckets, bucket_size: size } = profile.rating_distribution;
  const { accepted_rated: rated, accepted_unrated: unrated } = profile.counts;
  const peak = Math.max(1, ...buckets.map((bucket) => bucket.count));
  const every = Math.max(1, Math.ceil(buckets.length / 12));
  return (
    <div className="chart chart--wide" aria-labelledby="hist-title">
      <h4 id="hist-title" className="chart__title">Phân bố rating của các bài đã AC</h4>
      <p className="chart__sub">Số bài theo khoảng {size} điểm rating</p>
      {buckets.length === 0 ? (
        <p className="chart__empty">Chưa có bài AC nào có rating tại mốc dữ liệu.</p>
      ) : (
        <>
          <ol className="hist" style={{ gridTemplateColumns: `repeat(${buckets.length}, minmax(0, 1fr))` }}>
            {buckets.map((bucket, index) => (
              <li key={bucket.rating} className="hist__col" title={`${bucket.rating}–${bucket.rating + size - 1}: ${bucket.count} bài`}>
                <span className="hist__count">{bucket.count > 0 ? bucket.count : ''}</span>
                <span className="hist__bar" style={{ height: `${(bucket.count / peak) * 100}%` }} />
                <span className="hist__tick">{index % every === 0 ? bucket.rating : ''}</span>
                <span className="visually-hidden">{`${bucket.rating} đến ${bucket.rating + size - 1}: ${bucket.count} bài`}</span>
              </li>
            ))}
          </ol>
          <p className="chart__note">
            Tổng {numbers.format(rated)} bài có rating{unrated > 0 && `; ${numbers.format(unrated)} bài AC chưa có rating nên không nằm trong biểu đồ`}.
          </p>
        </>
      )}
    </div>
  );
}
