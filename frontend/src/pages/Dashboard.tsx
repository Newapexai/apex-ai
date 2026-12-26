import { ArrowDown, ArrowUp, EyeOff, GripVertical, LayoutDashboard, Plus } from 'lucide-react';
import { useQueryClient } from '@tanstack/react-query';
import { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '@/api/client';
import { useSettings } from '@/api/hooks';
import type { Settings, WidgetState } from '@/api/types';
import { Page, Panel } from '@/components/data';
import { Button, cx, IconButton, Segmented, useToast } from '@/components/ui';
import { usePhone } from '@/lib/ui-settings';
import { defaults, merge, WIDGETS } from './widgets';

const SPAN = { s: 'md:col-span-6 xl:col-span-3', m: 'md:col-span-6 xl:col-span-6', l: 'md:col-span-12' };
const PAIR = ['bitcoin', 'ethereum'];

export default function Dashboard() {
  const phone = usePhone();
  const device = phone ? 'mobile' : 'desktop';
  const client = useQueryClient();
  const toast = useToast();
  const saved = useSettings().data?.layouts?.[device];
  const layout = useMemo(() => merge(saved, phone), [saved, phone]);
  const [editing, setEditing] = useState(false);
  const [dragged, setDragged] = useState<string | null>(null);

  const save = (next: WidgetState[]) => {
    client.setQueryData<Settings>(['settings'], (old) => old && { ...old, layouts: { ...old.layouts, [device]: next } });
    api(`settings/layout/${device}`, { method: 'PUT', body: { widgets: next } }).catch((e: Error) => toast({ title: 'The layout was not saved', body: e.message, tone: 'bad' }));
  };
  const patch = (id: string, part: Partial<WidgetState>) => save(layout.map((w) => (w.id === id ? { ...w, ...part } : w)));
  const visible = layout.filter((w) => w.visible);
  const move = (id: string, to: string) => {
    if (id === to) return;
    const rest = layout.filter((w) => w.id !== id);
    const from = layout.findIndex((w) => w.id === id);
    const target = layout.findIndex((w) => w.id === to);
    rest.splice(rest.findIndex((w) => w.id === to) + (from < target ? 1 : 0), 0, layout[from]!);
    save(rest);
  };
  const step = (id: string, by: number) => {
    const other = visible[visible.findIndex((w) => w.id === id) + by];
    if (other) move(id, other.id);
  };
  const hidden = layout.filter((w) => !w.visible);

  return (
    <Page
      title="Dashboard"
      actions={
        <>
          {editing && (
            <Button tone="quiet" onClick={() => save(defaults(phone))}>
              Reset layout
            </Button>
          )}
          <Button tone={editing ? 'primary' : 'normal'} aria-pressed={editing} icon={<LayoutDashboard size={14} />} onClick={() => setEditing(!editing)}>
            {editing ? 'Done' : 'Customise'}
          </Button>
        </>
      }
    >
      {editing && (
        <div className="mb-3 rounded-lg border border-brass/50 px-3 py-2.5">
          <p className="text-sm text-soft">
            {phone ? 'Use the arrows to move a panel.' : 'Drag a panel or use its arrows to move it.'} This layout applies to {phone ? 'phones' : 'larger screens'}.
          </p>
          {hidden.length > 0 && (
            <div className="mt-2 flex flex-wrap items-center gap-1.5">
              {hidden.map((w) => (
                <Button key={w.id} icon={<Plus size={13} />} onClick={() => patch(w.id, { visible: true })}>
                  {WIDGETS[w.id]!.title}
                </Button>
              ))}
            </div>
          )}
        </div>
      )}
      <div className="grid auto-rows-min grid-cols-2 gap-3 md:auto-rows-[minmax(15.5rem,auto)] md:grid-cols-12">
        {visible.map((w, i) => {
          const spec = WIDGETS[w.id]!;
          return (
            <div
              key={w.id}
              draggable={editing && !phone}
              onDragStart={(e) => (e.dataTransfer.setData('text/plain', w.id), (e.dataTransfer.effectAllowed = 'move'), setDragged(w.id))}
              onDragEnd={() => setDragged(null)}
              onDragOver={(e) => editing && e.preventDefault()}
              onDrop={(e) => (e.preventDefault(), dragged && move(dragged, w.id), setDragged(null))}
              className={cx('flex min-w-0', phone && PAIR.includes(w.id) && w.size === 's' ? 'max-[22rem]:col-span-2' : 'col-span-2', SPAN[w.size], editing && 'cursor-grab', dragged === w.id && 'opacity-40')}
            >
              <Panel
                className={cx('w-full', editing && 'border-brass/60')}
                title={spec.to && !editing ? <Link to={spec.to} className="hover:text-brass">{spec.title}</Link> : spec.title}
                aside={
                  editing && (
                    <span className="flex items-center">
                      {!phone && <Segmented label={`Width of ${spec.title}`} value={w.size} onChange={(size) => patch(w.id, { size })} options={[['s', 'S'], ['m', 'M'], ['l', 'L']]} />}
                      <IconButton label={`Move ${spec.title} up`} disabled={i === 0} onClick={() => step(w.id, -1)}>
                        <ArrowUp size={14} />
                      </IconButton>
                      <IconButton label={`Move ${spec.title} down`} disabled={i === visible.length - 1} onClick={() => step(w.id, 1)}>
                        <ArrowDown size={14} />
                      </IconButton>
                      <IconButton label={`Hide ${spec.title}`} onClick={() => patch(w.id, { visible: false })}>
                        <EyeOff size={14} />
                      </IconButton>
                      {!phone && <GripVertical size={14} aria-hidden className="text-faint" />}
                    </span>
                  )
                }
              >
                {spec.body(w.size)}
              </Panel>
            </div>
          );
        })}
      </div>
    </Page>
  );
}
