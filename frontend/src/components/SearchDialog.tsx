import { Search } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { useSearch } from '@/api/hooks';
import type { Asset } from '@/api/types';
import { useSettled } from '@/lib/ui-settings';
import { AssetIcon, Failure, kindLabel } from './data';
import { cx } from './ui';

/** Input with suggestions. Used by the search dialog and by every form that needs an asset. */
export function AssetSearch({ onPick, autoFocus, placeholder = 'Name or symbol', id, filter }: { onPick: (a: Asset) => void; autoFocus?: boolean; placeholder?: string; id?: string; filter?: (a: Asset) => boolean }) {
  const [text, setText] = useState('');
  const [active, setActive] = useState(0);
  const asked = useSettled(text.trim());
  const query = useSearch(asked);
  const list = text.trim() && asked ? (query.data ?? []).filter(filter ?? (() => true)) : [];
  useEffect(() => setActive(0), [text]);
  // Results of the previous word stay visible for a moment. They must not be picked for the new one.
  const old = asked !== text.trim() || query.isPlaceholderData || (query.data === undefined && !query.error);
  const enter = useRef(false);
  const choose = (a: Asset) => {
    enter.current = false;
    setText('');
    onPick(a);
  };
  // Enter pressed before the answer arrived: take its first result.
  useEffect(() => {
    if (enter.current && !old && list[0]) choose(list[0]);
  });
  return (
    <div className="relative">
      <Search size={16} aria-hidden className="absolute top-1/2 left-2.5 -translate-y-1/2 text-faint" />
      <input
        id={id}
        autoFocus={autoFocus}
        role="combobox"
        aria-expanded={list.length > 0}
        aria-controls="asset-options"
        aria-activedescendant={list[active] ? `option-${active}` : undefined}
        aria-label={id ? undefined : 'Search for an asset'}
        autoComplete="off"
        autoCorrect="off"
        spellCheck={false}
        className="field"
        style={{ paddingLeft: '2rem' }}
        placeholder={placeholder}
        value={text}
        onChange={(e) => ((enter.current = false), setText(e.target.value))}
        onKeyDown={(e) => {
          if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
            e.preventDefault();
            setActive((n) => (list.length ? (n + (e.key === 'ArrowDown' ? 1 : -1) + list.length) % list.length : 0));
          } else if (e.key === 'Enter' && text.trim()) {
            e.preventDefault();
            if (!old && list[active]) choose(list[active]);
            else enter.current = old;
          }
        }}
      />
      {text.trim() && (
        <div className="absolute inset-x-0 top-full z-20 mt-1 max-h-80 overflow-y-auto rounded-md border border-edge bg-raised shadow-lg shadow-black/50">
          {query.error ? (
            <div className="px-3">
              <Failure error={query.error} />
            </div>
          ) : (
            <ul id="asset-options" role="listbox" aria-label="Results" aria-busy={old} className={cx(old && 'pointer-events-none opacity-50')}>
              {list.map((a, i) => (
                <li
                  key={a.id}
                  id={`option-${i}`}
                  role="option"
                  aria-selected={i === active}
                  onMouseEnter={() => setActive(i)}
                  onMouseDown={(e) => e.preventDefault()}
                  onClick={() => choose(a)}
                  className={cx('flex min-h-9 cursor-pointer items-center gap-2.5 px-3 text-sm pointer-coarse:min-h-12', i === active && 'bg-hover')}
                >
                  <AssetIcon symbol={a.symbol} image={a.image} />
                  <span className="font-semibold">{a.symbol}</span>
                  <span className="min-w-0 flex-1 truncate text-soft">{a.name}</span>
                  <span className="text-xs text-faint">{kindLabel(a.id)}</span>
                </li>
              ))}
            </ul>
          )}
          {!query.error && !list.length && <p className="px-3 py-2.5 text-sm text-soft">{query.isFetching || old ? 'Searching…' : `Nothing found for “${text.trim()}”.`}</p>}
        </div>
      )}
    </div>
  );
}

export function SearchDialog({ onClose, onPick }: { onClose: () => void; onPick: (a: Asset) => void }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    if (!ref.current!.open) ref.current!.showModal();
  }, []);
  return createPortal(
    <dialog
      ref={ref}
      aria-label="Search"
      onCancel={(e) => (e.preventDefault(), onClose())}
      onMouseDown={(e) => e.target === e.currentTarget && onClose()}
      className="sheet mx-auto mt-[max(10vh,env(safe-area-inset-top))] h-96 w-full max-w-lg overflow-visible bg-transparent px-3"
    >
      <AssetSearch autoFocus placeholder="Search coins, stocks, ETFs and indices" onPick={onPick} />
    </dialog>,
    document.body,
  );
}
