// Inline SVG icons (no icon font or CDN). Decorative unless a label is given.

import type { PageId } from '../nav';

interface IconProps {
  label?: string;
}

function a11y(label?: string) {
  return label ? { role: 'img', 'aria-label': label } : { 'aria-hidden': true };
}

export function ExternalLinkIcon({ label }: IconProps) {
  return (
    <svg {...a11y(label)} width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M14 4h6v6" />
      <path d="M20 4l-9 9" />
      <path d="M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5" />
    </svg>
  );
}

export function AlertIcon({ label }: IconProps) {
  return (
    <svg {...a11y(label)} width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M12 3l10 18H2L12 3z" />
      <path d="M12 10v5" />
      <path d="M12 18h.01" />
    </svg>
  );
}

export function InfoIcon({ label }: IconProps) {
  return (
    <svg {...a11y(label)} width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="12" cy="12" r="9" />
      <path d="M12 11v6" />
      <path d="M12 7h.01" />
    </svg>
  );
}

const NAV_PATHS: Record<PageId, string> = {
  'tong-quan': 'M4 4h7v7H4zM13 4h7v4h-7zM13 10h7v10h-7zM4 13h7v7H4z',
  'khuyen-nghi': 'M9 6h11M9 12h11M9 18h11M4 6h.01M4 12h.01M4 18h.01',
  'ky-nang': 'M4 20V4M4 20h16M8 16v-5M12 16V8M16 16v-3',
  'so-sanh': 'M7 4v16M17 4v16M4 8h6M14 15h6',
};

export function NavIcon({ page }: { page: PageId }) {
  return (
    <svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d={NAV_PATHS[page]} />
    </svg>
  );
}
