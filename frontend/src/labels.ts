import type { BandPosition } from './types';

export const BAND_LABEL: Record<Exclude<BandPosition, null>, string> = {
  below: 'Dễ hơn',
  within: 'Vừa sức',
  above: 'Khó hơn',
};

const FLAG_LABEL: Record<string, string> = {
  missing_user_factor: 'User chưa có vector trong model lọc cộng tác.',
  cold_item: 'Có bài chưa có trong model, không có bằng chứng lọc cộng tác.',
  partial_components: 'Một số bài chỉ có một phần thành phần điểm; Hybrid dùng các phần có sẵn.',
  missing_score: 'Có bài thiếu điểm, được xếp cuối danh sách.',
  no_proficiency: 'Thiếu dữ liệu năng lực.',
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
