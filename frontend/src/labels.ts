import type { BandPosition, ReasonCode, ResultMode } from './types';

export const MODE_LABEL: Record<ResultMode, string> = {
  personalized: 'Gợi ý cá nhân hóa',
  fallback: 'Gợi ý dùng phương án dự phòng',
  generic_fallback: 'Danh sách chung (không cá nhân hóa)',
  unavailable_offline: 'Chưa có dữ liệu offline',
};

export const REASON_LABEL: Record<ReasonCode, string> = {
  cf: 'Người có lịch sử tương tự đã giải',
  topics: 'Khớp chủ đề thường làm',
  difficulty: 'Độ khó phù hợp vùng thử thách',
};

export const BAND_LABEL: Record<Exclude<BandPosition, null>, string> = {
  below: 'dưới vùng',
  within: 'trong vùng',
  above: 'trên vùng',
};

const FLAG_LABEL: Record<string, string> = {
  missing_user_factor: 'User chưa có user factor trong model, điểm lấy từ Content.',
  cold_item: 'Có bài chưa có trong model, được gán điểm sàn.',
  partial_components: 'Một số bài chỉ có một phần thành phần điểm, Hybrid chỉ dùng các thành phần có sẵn.',
  missing_score: 'Có bài thiếu điểm, được xếp cuối danh sách.',
  no_proficiency: 'Chưa đủ dữ liệu để ước lượng năng lực, nên không đánh dấu vùng thử thách.',
};

export function flagLabel(flag: string): string {
  return FLAG_LABEL[flag] ?? `Cờ fallback: ${flag}`;
}

const SOURCE_LABEL: Record<string, string> = {
  hybrid: 'Hybrid',
  bpr: 'BPR-MF',
  als: 'ALS',
  content: 'Content',
  popularity: 'Popularity',
};

export function sourceLabel(source: string): string {
  if (source.startsWith('user_fallback')) return 'Content (dự phòng)';
  if (source === 'cold_item') return 'Điểm sàn cho bài chưa có trong model';
  if (source.startsWith('hybrid_available_')) return 'Hybrid (thiếu thành phần)';
  return SOURCE_LABEL[source] ?? source;
}

export function formatDate(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return new Intl.DateTimeFormat('vi-VN', { timeZone: 'UTC', day: '2-digit', month: '2-digit', year: 'numeric' }).format(date);
}

export function formatSigned(value: number): string {
  return value > 0 ? `+${value}` : String(value);
}
