import { ChevronDown, ChevronUp } from 'lucide-react';
import { useMemo, useState, type ReactNode } from 'react';
import { usePhone } from '@/lib/ui-settings';
import { Button, cx } from './ui';

export interface Column<R> {
  key: string;
  label: string;
  render: (row: R) => ReactNode;
  /** Sort value. Missing values always go last. */
  sort?: (row: R) => number | string | null | undefined;
  left?: boolean;
  /** Takes the remaining width and shortens its text instead of widening the table. */
  flex?: boolean;
  /** Room the table needs to show this column: it depends on the panel, not on the screen. */
  from?: 'md' | 'lg' | 'xl';
  title?: string;
}

const FROM = { md: '@max-2xl:hidden', lg: '@max-4xl:hidden', xl: '@max-[70rem]:hidden' };

export function Table<R>({
  rows,
  columns,
  rowKey,
  initial,
  mobile,
  label,
  page = 100,
  selected,
}: {
  rows: R[];
  columns: Column<R>[];
  rowKey: (row: R) => string | number;
  initial?: { key: string; down: boolean };
  /** A phone gets one compact line per row instead of a squeezed table. */
  mobile?: (row: R) => ReactNode;
  label: string;
  page?: number;
  selected?: (row: R) => boolean;
}) {
  const phone = usePhone();
  const [order, setOrder] = useState(initial);
  const [shown, setShown] = useState(page);
  const sorted = useMemo(() => {
    const value = columns.find((c) => c.key === order?.key)?.sort;
    if (!value || !order) return rows;
    const sign = order.down ? -1 : 1;
    return [...rows].sort((a, b) => {
      const x = value(a);
      const y = value(b);
      if (x == null || y == null) return x == null ? (y == null ? 0 : 1) : -1;
      return sign * (typeof x === 'string' ? x.localeCompare(String(y)) : x - (y as number));
    });
  }, [rows, columns, order]);
  const visible = sorted.slice(0, shown);
  const more = sorted.length > shown && (
    <div className="flex justify-center border-t border-line p-2">
      <Button onClick={() => setShown((n) => n + page)}>
        Show {Math.min(page, sorted.length - shown)} more of {sorted.length}
      </Button>
    </div>
  );

  if (phone && mobile)
    return (
      <>
        <div className="flex items-center gap-2 px-(--pad) pb-2">
          <label className="flex items-center gap-2 text-xs text-soft">
            Sort by
            <select
              className="field w-auto"
              value={`${order?.key ?? ''}${order?.down ? '-' : ''}`}
              onChange={(e) => setOrder({ key: e.target.value.replace(/-$/, ''), down: e.target.value.endsWith('-') })}
            >
              {columns
                .filter((c) => c.sort)
                .flatMap((c) =>
                  c.left
                    ? [<option key={c.key} value={c.key}>{`${c.label}, A to Z`}</option>]
                    : [
                        <option key={`${c.key}-`} value={`${c.key}-`}>{`${c.label}, high to low`}</option>,
                        <option key={c.key} value={c.key}>{`${c.label}, low to high`}</option>,
                      ],
                )}
            </select>
          </label>
        </div>
        <ul aria-label={label}>
          {visible.map((r) => (
            <li key={rowKey(r)} className="relative border-t border-line px-(--pad) py-2.5 active:bg-hover">
              {mobile(r)}
            </li>
          ))}
        </ul>
        {more}
      </>
    );

  return (
    <>
      <div className="@container overflow-x-auto" tabIndex={0} role="region" aria-label={label}>
        <table className="dense w-full border-collapse text-sm" aria-label={label}>
          <thead>
            <tr className="border-b border-line text-xs text-soft">
              {columns.map((c) => {
                const on = order?.key === c.key;
                return (
                  <th
                    key={c.key}
                    scope="col"
                    title={c.title}
                    aria-sort={on ? (order!.down ? 'descending' : 'ascending') : undefined}
                    className={cx('h-8 px-2 font-medium whitespace-nowrap first:pl-(--pad) last:pr-(--pad)', c.left ? 'text-left' : 'text-right', c.from && FROM[c.from])}
                  >
                    {c.sort ? (
                      <button type="button" onClick={() => setOrder({ key: c.key, down: on ? !order!.down : !c.left })} className={cx('inline-flex items-center gap-0.5 hover:text-ink pointer-coarse:min-h-8', on && 'text-ink')}>
                        {c.label}
                        {on && (order!.down ? <ChevronDown size={13} aria-hidden /> : <ChevronUp size={13} aria-hidden />)}
                      </button>
                    ) : (
                      c.label
                    )}
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody>
            {visible.map((r) => (
              <tr key={rowKey(r)} className={cx('relative h-(--row) border-b border-line transition-colors last:border-0 hover:bg-hover', selected?.(r) && 'bg-raised')}>
                {columns.map((c) => (
                  <td key={c.key} className={cx('px-2 first:pl-(--pad) last:pr-(--pad)', 'whitespace-nowrap', c.left ? 'text-left' : 'text-right', c.flex && 'w-full max-w-0 truncate', c.from && FROM[c.from])}>
                    {c.render(r)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {more}
    </>
  );
}
