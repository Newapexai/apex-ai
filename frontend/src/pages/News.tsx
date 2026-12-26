import { Globe, RotateCw } from 'lucide-react';
import { useDeferredValue, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { api, enc } from '@/api/client';
import { useAction, useFeeds, useNews } from '@/api/hooks';
import type { Story } from '@/api/types';
import { Empty, Load, Notice, Page, Panel } from '@/components/data';
import { StoryLine } from '@/components/feeds';
import { Button, Segmented } from '@/components/ui';
import { ago, dateTime } from '@/lib/format';
import { useNow } from '@/lib/ui-settings';

type Category = '' | 'crypto' | 'stocks' | 'economy' | 'companies';
interface Web {
  stories: Story[];
  error?: string | null;
}

export default function News() {
  const [category, setCategory] = useState<Category>('');
  const [level, setLevel] = useState<'' | 'relevant' | 'high'>('relevant');
  const [text, setText] = useState('');
  const query = useDeferredValue(text.trim());
  const q = useNews({ category, relevance: level, q: query.length > 1 ? query : undefined }, 100);
  const feeds = useFeeds().data ?? [];
  const now = useNow();
  const refresh = useAction<void>(() => api('news/refresh', { method: 'POST' }), ['news', 'feeds']);
  const [asked, setAsked] = useState('');
  const web = useQuery<Web, Error>({ queryKey: ['news', 'web', asked], queryFn: () => api(`news/web?q=${enc(asked)}`), enabled: asked !== '', retry: false });
  const failing = feeds.filter((f) => f.enabled && f.error);
  return (
    <Page
      title="News"
      intro="Headlines from public feeds. Each story links to its original source, and its relevance label names the rule behind it."
      actions={
        <Button icon={<RotateCw size={14} />} busy={refresh.isPending} onClick={() => refresh.mutate()}>
          Refresh
        </Button>
      }
    >
      <div className="mb-3 flex flex-wrap gap-2">
        <Segmented label="Category" value={category} onChange={setCategory} options={[['', 'All'], ['crypto', 'Crypto'], ['stocks', 'Stocks'], ['economy', 'Economy'], ['companies', 'Companies']]} />
        <Segmented label="Relevance" value={level} onChange={setLevel} options={[['relevant', 'Market news'], ['high', 'High relevance'], ['', 'All stories']]} />
        <input type="search" aria-label="Search headlines" placeholder="Search headlines" className="field max-w-72" value={text} onChange={(e) => (setText(e.target.value), setAsked(''))} />
        {query.length > 2 && (
          <Button icon={<Globe size={14} />} busy={web.isFetching} onClick={() => setAsked(query)}>
            Search the web for “{query}”
          </Button>
        )}
      </div>
      {refresh.error && <Notice tone="warn">{refresh.error.message}</Notice>}
      {asked && (
        <Panel title={`From the web, through GDELT: “${asked}”`} className="mb-3">
          <Load query={web}>
            {(d) => (d.stories.length ? d.stories.map((s) => <StoryLine key={s.url} story={s} />) : <p className="text-sm text-soft">{d.error ?? 'No story found.'}</p>)}
          </Load>
        </Panel>
      )}
      <Panel
        title="Stories"
        aside={q.data?.refreshed_at ? <span className="text-xs text-faint">Feeds read {ago(q.data.refreshed_at, now)}</span> : undefined}
        footer={failing.length ? `No answer from: ${failing.map((f) => `${f.name} (last worked ${f.last_success ? dateTime(f.last_success) : 'never'})`).join(', ')}` : undefined}
      >
        <Load query={q} rows={10}>
          {(d) =>
            d.stories.length ? (
              d.stories.map((s) => <StoryLine key={s.id} story={s} detail />)
            ) : (
              <Empty title="No matching stories">{query || category || level ? 'Change the filters or search the web.' : 'The feeds are read every ten minutes. Press Refresh to read them now.'}</Empty>
            )
          }
        </Load>
      </Panel>
    </Page>
  );
}
