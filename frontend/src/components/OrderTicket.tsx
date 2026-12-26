import { useQuery } from '@tanstack/react-query';
import { useState } from 'react';
import { api } from '@/api/client';
import { useAction, useAsset, usePortfolio, useStatus } from '@/api/hooks';
import type { OrderInput, PaperOrder, Preview } from '@/api/types';
import { dateTime, money, price, quantity } from '@/lib/format';
import { useSettled } from '@/lib/ui-settings';
import { Failure, Freshness, Line, Loading, Notice } from './data';
import { Button, Dialog, Field, Segmented, useToast } from './ui';

/** Buys and sells with virtual money. The preview comes from the same code that later fills the order. */
export function OrderTicket({ assetId, side: startSide = 'buy', onClose }: { assetId: string; side?: 'buy' | 'sell'; onClose: () => void }) {
  const [side, setSide] = useState(startSide);
  const [type, setType] = useState<'market' | 'limit'>('market');
  const [unit, setUnit] = useState<'amount' | 'quantity'>(startSide === 'sell' ? 'quantity' : 'amount');
  const [value, setValue] = useState('');
  const [limit, setLimit] = useState('');
  const phone = useStatus().data?.phone;
  const [strategy, setStrategy] = useState('');
  const [note, setNote] = useState('');
  const info = useAsset(assetId);
  const portfolio = usePortfolio().data;
  const toast = useToast();
  const held = portfolio?.positions.find((p) => p.asset_id === assetId);
  const order: OrderInput = { asset_id: assetId, side, type, [unit]: value, ...(type === 'limit' && { limit_price: limit }) };
  const complete = Number(value.replaceAll(',', '')) > 0 && (type === 'market' || Number(limit.replaceAll(',', '')) > 0);
  const current = JSON.stringify(order);
  const asked = useSettled(current);
  const preview = useQuery<Preview, Error>({
    queryKey: ['preview', asked],
    queryFn: ({ signal }) => api('paper/preview', { body: JSON.parse(asked), signal }),
    enabled: complete && asked === current,
    refetchInterval: 15000,
    retry: false,
  });
  const place = useAction<OrderInput, PaperOrder & { status: string }>((o) => api('paper/orders', { body: o }), ['paper', 'alerts']);
  const symbol = info.data?.asset.symbol ?? '';
  const p = complete && asked === current ? preview.data : undefined;

  return (
    <Dialog title={`Paper trade ${symbol}`} onClose={onClose}>
      <form
        className="space-y-4"
        onSubmit={(e) => {
          e.preventDefault();
          place.mutate(
            { ...order, strategy, note },
            {
              onSuccess: () => {
                toast({ title: p?.waits_for ? `Order placed: it waits for the ${p.waits_for}` : `${side === 'buy' ? 'Bought' : 'Sold'} ${quantity(p?.quantity)} ${symbol}`, body: 'Simulated trade', link: '/paper' });
                onClose();
              },
            },
          );
        }}
      >
        <div className="flex items-baseline justify-between">
          <span className="text-lg">{price(info.data?.quote.price)}</span>
          <Freshness of={info.data?.quote.provenance} />
        </div>
        {info.error && <Failure error={info.error} retry={() => void info.refetch()} />}
        <div className="flex flex-wrap gap-2">
          <Segmented label="Side" value={side} onChange={(s) => (setSide(s), setUnit(s === 'sell' ? 'quantity' : 'amount'), setValue(''))} options={[['buy', 'Buy'], ['sell', 'Sell']]} className="flex-1" />
          <Segmented label="Order type" value={type} onChange={setType} options={[['market', 'Market'], ['limit', 'Limit']]} className="flex-1" />
        </div>
        <Field label={unit === 'amount' ? 'Amount in USD' : `Quantity of ${symbol}`} help={side === 'sell' ? `You hold ${quantity(held?.quantity ?? 0)}` : `Available: ${money(portfolio?.available_cash)}`}>
          {(f) => (
            <div className="flex gap-2">
              <input {...f} autoFocus inputMode="decimal" autoComplete="off" className="field" value={value} onChange={(e) => setValue(e.target.value)} placeholder="0" />
              <Segmented label="Enter as" value={unit} onChange={(u) => (setUnit(u), setValue(''))} options={[['amount', 'USD'], ['quantity', symbol || 'Units']]} className="shrink-0" />
            </div>
          )}
        </Field>
        <div className="flex gap-2">
          {[25, 50, 75, 100].map((n) => {
            const whole = side === 'sell' ? held?.quantity : portfolio && String(portfolio.available_cash);
            return (
              <Button
                key={n}
                className="flex-1"
                disabled={!whole || Number(whole) <= 0}
                onClick={() => {
                  setUnit(side === 'sell' ? 'quantity' : 'amount');
                  // A full sale keeps every digit of the position; partial ones are rounded down.
                  setValue(side === 'sell' ? (n === 100 ? whole! : (Math.floor(Number(whole) * n * 1e6) / 1e8).toString()) : (Math.floor(Number(whole) * n) / 100).toFixed(2));
                }}
              >
                {n}%
              </Button>
            );
          })}
        </div>
        {type === 'limit' && (
          <Field label="Limit price in USD" help={side === 'buy' ? 'Fills when the price is at or below this.' : 'Fills when the price is at or above this.'}>
            {(f) => <input {...f} inputMode="decimal" autoComplete="off" className="field" value={limit} onChange={(e) => setLimit(e.target.value)} />}
          </Field>
        )}
        <div className="min-h-44 rounded-md bg-ground px-3 py-1.5">
          {!complete ? (
            <p className="py-2 text-sm text-soft">Enter an amount to see price, fee and slippage before you decide.</p>
          ) : preview.error && asked === current ? (
            <Failure error={preview.error} />
          ) : !p ? (
            <Loading />
          ) : (
            <dl>
              <Line label="Quantity">{quantity(p.quantity)}</Line>
              <Line label="Simulated fill price" title={`Quote ${price(p.quote)} plus slippage`}>
                {price(p.price)}
              </Line>
              <Line label={`Slippage (${p.slippage_pct.toFixed(3)}%)`}>{money(p.slippage_cost)}</Line>
              <Line label="Fee">{money(p.fee)}</Line>
              <Line label={side === 'buy' ? 'Total cost' : 'You receive'}>
                <strong>{money(p.total)}</strong>
              </Line>
              <Line label="Cash afterwards">{money(p.cash_after)}</Line>
            </dl>
          )}
        </div>
        {p?.problem && <Notice tone="warn">{p.problem}</Notice>}
        {p?.waits_for && (
          <Notice>
            {p.waits_for === 'market open' ? `The US market is closed. The order waits until ${dateTime(p.next_open)}.` : 'The order stays open until the price reaches your limit.'}
            {phone && !phone.live && ' This page shows saved prices, so it can only fill when the app has newer ones.'}
          </Notice>
        )}
        <details>
          <summary className="text-sm text-soft">Strategy and note</summary>
          <div className="mt-2 space-y-3">
            <Field label="Strategy" help="Results are compared by strategy on the paper trading page.">
              {(f) => <input {...f} maxLength={60} className="field" value={strategy} onChange={(e) => setStrategy(e.target.value)} />}
            </Field>
            <Field label="Note">{(f) => <input {...f} maxLength={300} className="field" value={note} onChange={(e) => setNote(e.target.value)} />}</Field>
          </div>
        </details>
        {place.error && <Notice tone="warn">{place.error.message}</Notice>}
        <Button type="submit" tone="primary" className="w-full" busy={place.isPending} disabled={!p || !!p.problem}>
          {side === 'buy' ? 'Buy' : 'Sell'} {symbol} with virtual money
        </Button>
        <p className="text-xs text-faint">Simulation only. APEX AI has no connection to any exchange, broker or wallet.</p>
      </form>
    </Dialog>
  );
}
