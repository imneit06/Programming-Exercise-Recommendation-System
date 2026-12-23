import { useRef, useState, type KeyboardEvent, type ReactNode } from 'react';

type TabId = 'recommendations' | 'profile' | 'compare';

const TABS: { id: TabId; label: string }[] = [
  { id: 'recommendations', label: 'Khuyến nghị' },
  { id: 'profile', label: 'Hồ sơ người dùng' },
  { id: 'compare', label: 'So sánh mô hình' },
];

/**
 * All panels stay mounted so a profile view (e.g. an expanded skill list) survives a trip to another tab.
 * `compare` is told whether its tab is the visible one, so it only calls the API when someone looks at it.
 */
export function ResultTabs({ recommendations, profile, compare }: {
  recommendations: ReactNode; profile: ReactNode; compare: (active: boolean) => ReactNode;
}) {
  const [active, setActive] = useState<TabId>('recommendations');
  const refs = useRef<Record<string, HTMLButtonElement | null>>({});

  const onKey = (event: KeyboardEvent<HTMLButtonElement>, index: number) => {
    const step = event.key === 'ArrowRight' ? 1 : event.key === 'ArrowLeft' ? -1 : 0;
    if (!step) return;
    event.preventDefault();
    const next = TABS[(index + step + TABS.length) % TABS.length];
    setActive(next.id);
    refs.current[next.id]?.focus();
  };

  return (
    <div className="result-tabs">
      <div className="subtabs" role="tablist" aria-label="Nội dung kết quả">
        {TABS.map((tab, index) => (
          <button key={tab.id} ref={(el) => { refs.current[tab.id] = el; }} type="button" role="tab" id={`rtab-${tab.id}`}
            aria-selected={tab.id === active} aria-controls={`rpanel-${tab.id}`} tabIndex={tab.id === active ? 0 : -1}
            className={tab.id === active ? 'subtab is-active' : 'subtab'} onClick={() => setActive(tab.id)}
            onKeyDown={(e) => onKey(e, index)}>
            {tab.label}
          </button>
        ))}
      </div>
      <div role="tabpanel" id="rpanel-recommendations" aria-labelledby="rtab-recommendations" hidden={active !== 'recommendations'}>
        {recommendations}
      </div>
      <div role="tabpanel" id="rpanel-profile" aria-labelledby="rtab-profile" hidden={active !== 'profile'}>
        {profile}
      </div>
      <div role="tabpanel" id="rpanel-compare" aria-labelledby="rtab-compare" hidden={active !== 'compare'}>
        {compare(active === 'compare')}
      </div>
    </div>
  );
}
