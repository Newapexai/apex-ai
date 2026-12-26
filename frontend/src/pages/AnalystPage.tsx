import { Trash2 } from 'lucide-react';
import { api } from '@/api/client';
import { PHONE } from '@/lib/phone';
import { useAction, useConversations } from '@/api/hooks';
import { AnalystChat, StatementMark, useAnalyst, type Mark } from '@/components/Analyst';
import { Load } from '@/components/data';
import { Button, cx, IconButton } from '@/components/ui';
import { dateTime } from '@/lib/format';

const LEGEND: [Mark, string, string][] = [
  ['fact', 'Fact', 'A provider reported it. The source and time stand next to it.'],
  ['calculation', 'Calculation', 'APEX AI computed it from reported data.'],
  ['interpretation', 'Interpretation', `A reading by fixed rules${PHONE ? '' : ' or by the local model'}. It can be wrong.`],
  ['unknown', 'Unknown', 'No source answers it, so nobody guesses.'],
];

export default function AnalystPage() {
  const list = useConversations();
  const { conversation, open, fresh } = useAnalyst();
  const remove = useAction<number>((id) => api(`analyst/conversations/${id}`, { method: 'DELETE' }), ['conversations']);
  return (
    <div className="flex h-full min-h-0">
      <title>Analyst · APEX AI</title>
      <section className="flex min-w-0 flex-1 flex-col">
        <h1 className="sr-only">Analyst</h1>
        <AnalystChat className="mx-auto w-full max-w-3xl flex-1" />
      </section>
      <aside className="flex w-72 shrink-0 flex-col gap-4 overflow-y-auto border-l border-line bg-panel p-3 max-lg:hidden">
        <section>
          <h2 className="mb-1.5 text-sm">How to read an answer</h2>
          <ul className="space-y-1.5">
            {LEGEND.map(([k, word, text]) => (
              <li key={k} className="flex gap-2 text-xs text-soft">
                <span className="pt-0.5">
                  <StatementMark kind={k} />
                </span>
                <span>
                  <strong className="text-ink">{word}.</strong> {text}
                </span>
              </li>
            ))}
          </ul>
        </section>
        <section>
          <div className="mb-1 flex items-center justify-between">
            <h2 className="text-sm">Conversations</h2>
            <Button tone="quiet" onClick={fresh}>
              New
            </Button>
          </div>
          <Load query={list}>
            {(rows) =>
              rows.length ? (
                <ul>
                  {rows.map((c) => (
                    <li key={c.id} className={cx('group flex items-center rounded-md', conversation === c.id && 'bg-raised')}>
                      <button type="button" onClick={() => void open(c.id)} className="min-w-0 flex-1 px-2 py-1.5 text-left hover:text-brass">
                        <span className="block truncate text-sm">{c.title}</span>
                        <span className="text-2xs text-faint">{dateTime(c.created_at)}</span>
                      </button>
                      <IconButton
                        label={`Delete conversation ${c.title}`}
                        onClick={() => {
                          remove.mutate(c.id);
                          if (conversation === c.id) fresh();
                        }}
                        className="opacity-0 group-hover:opacity-100 focus-visible:opacity-100"
                      >
                        <Trash2 size={14} />
                      </IconButton>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-sm text-soft">Your questions are kept here, on this {PHONE ? 'phone' : 'PC'} only.</p>
              )
            }
          </Load>
        </section>
      </aside>
    </div>
  );
}
