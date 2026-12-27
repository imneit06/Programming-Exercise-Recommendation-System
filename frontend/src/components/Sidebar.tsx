import { PAGES, pageHref, type PageId } from '../nav';
import { NavIcon } from './Icons';

export function Sidebar({ page, bundleId }: { page: PageId; bundleId: string }) {
  return (
    <div className="sidebar">
      <h1 className="brand">
        <span className="brand__mark" aria-hidden="true">&lt;/&gt;</span>
        Gợi ý bài tập Codeforces
      </h1>
      <nav className="nav" aria-label="Điều hướng chính">
        {PAGES.map((item) => (
          <a key={item.id} className="nav__link" href={pageHref(item.id)} aria-current={item.id === page ? 'page' : undefined}>
            <NavIcon page={item.id} />
            <span className="nav__long">{item.label}</span>
            <span className="nav__short">{item.short}</span>
          </a>
        ))}
      </nav>
      <p className="sidebar__meta">
        {import.meta.env.MODE === 'mock' && <span className="badge badge--mock">Dữ liệu giả (mock)</span>}
        <span>Bundle <code>{bundleId}</code></span>
      </p>
    </div>
  );
}
