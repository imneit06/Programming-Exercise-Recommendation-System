import { useId, useState, type ReactNode } from 'react';

/** Short, neutral definitions of the terms the dashboard uses. Static text: nothing here comes from a model run. */
const GLOSSARY = {
  proficiency: 'Năng lực ước lượng: phân vị rating của các bài Accepted khác nhau có rating hợp lệ. Không phải năng lực thật của người dùng.',
  band: 'Vùng thử thách: khoảng chênh lệch (rating bài trừ năng lực ở tag của bài) mà bài được coi là vừa sức. Chỉ là giá trị ước lượng.',
  coldstart: 'Cold-start: user thiếu dữ liệu để dùng model cá nhân hóa (ví dụ chưa có user factor), nên hệ thống dùng phương án dự phòng.',
  cf: 'CF (lọc cộng tác): điểm dựa trên những người có lịch sử giải bài tương tự.',
  rank: 'Chỉ thứ hạng mới so sánh được giữa các model; điểm của mỗi model nằm trên thang khác nhau.',
} as const;

export type TermId = keyof typeof GLOSSARY;

/** Keyboard- and pointer-reachable definition. Escape hides it without moving focus. */
export function Term({ id, children }: { id: TermId; children: ReactNode }) {
  const tipId = useId();
  const [dismissed, setDismissed] = useState(false);
  return (
    <span className="term" onMouseLeave={() => setDismissed(false)}>
      <span className="term__label" tabIndex={0} aria-describedby={tipId} onBlur={() => setDismissed(false)}
        onKeyDown={(e) => { if (e.key === 'Escape') setDismissed(true); }}>
        {children}
      </span>
      <span role="tooltip" id={tipId} className={dismissed ? 'term__tip is-dismissed' : 'term__tip'}>{GLOSSARY[id]}</span>
    </span>
  );
}
