import { useEffect, useState } from 'react';

export type PageId = 'tong-quan' | 'khuyen-nghi' | 'ky-nang' | 'so-sanh';

/** `short` is the label of the bottom bar on phones. */
export const PAGES: { id: PageId; label: string; short: string }[] = [
  { id: 'tong-quan', label: 'Tổng quan', short: 'Tổng quan' },
  { id: 'khuyen-nghi', label: 'Khuyến nghị', short: 'Gợi ý' },
  { id: 'ky-nang', label: 'Phân tích kỹ năng', short: 'Kỹ năng' },
  { id: 'so-sanh', label: 'So sánh mô hình', short: 'So sánh' },
];

export function pageHref(id: PageId): string {
  return `#/${id}`;
}

function readPage(): PageId {
  return PAGES.find((page) => window.location.hash === pageHref(page.id))?.id ?? PAGES[0].id;
}

/** The page lives in the URL hash: the built demo serves static files, so a path route would 404 on reload. */
export function usePage(): PageId {
  const [page, setPage] = useState<PageId>(readPage);
  useEffect(() => {
    const sync = () => { setPage(readPage()); window.scrollTo(0, 0); };
    window.addEventListener('hashchange', sync);
    return () => window.removeEventListener('hashchange', sync);
  }, []);
  return page;
}
