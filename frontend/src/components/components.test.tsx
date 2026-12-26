import { cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, beforeAll, expect, test, vi } from 'vitest';
import type { Provenance } from '@/api/types';
import { Change, Freshness } from './data';
import { Table } from './Table';

let phone = false;
vi.mock('@/lib/ui-settings', () => ({ usePhone: () => phone, useNow: () => Date.UTC(2026, 11, 26, 12) / 1000 }));
beforeAll(() => {
  Element.prototype.scrollIntoView = vi.fn();
});
afterEach(() => {
  cleanup();
  phone = false;
});

const rows = [
  { id: 'a', name: 'Alpha', cap: 5 },
  { id: 'b', name: 'Beta', cap: null },
  { id: 'c', name: 'Gamma', cap: 9 },
];
const table = (
  <Table
    label="Coins"
    rows={rows}
    rowKey={(r) => r.id}
    initial={{ key: 'cap', down: true }}
    columns={[
      { key: 'name', label: 'Name', left: true, sort: (r) => r.name, render: (r) => r.name },
      { key: 'cap', label: 'Value', sort: (r) => r.cap, render: (r) => r.cap ?? '–' },
    ]}
    mobile={(r) => r.name}
  />
);
const names = () => screen.getAllByRole('row').slice(1).map((r) => within(r).getAllByRole('cell')[0]!.textContent);

test('a missing value is last in both directions, never treated as zero', () => {
  render(table);
  expect(names()).toEqual(['Gamma', 'Alpha', 'Beta']);
  fireEvent.click(screen.getByRole('button', { name: /Value/ }));
  expect(names()).toEqual(['Alpha', 'Gamma', 'Beta']);
  expect(screen.getByRole('columnheader', { name: /Value/ }).getAttribute('aria-sort')).toBe('ascending');
});

test('a phone gets a list that can be sorted too', () => {
  phone = true;
  render(table);
  expect(screen.queryByRole('table')).toBeNull();
  fireEvent.change(screen.getByLabelText('Sort by'), { target: { value: 'name' } });
  expect(screen.getAllByRole('listitem').map((x) => x.textContent)).toEqual(['Alpha', 'Beta', 'Gamma']);
});

const from = (extra: Partial<Provenance>) =>
  ({ source: 'Yahoo Finance', fetched_at: Date.UTC(2026, 11, 26, 11) / 1000, as_of: null, status: 'live', synthetic: false, delay_minutes: null, note: null, ...extra }) as Provenance;

test('says when a value is delayed, stale or simulated', () => {
  const { container, rerender } = render(<Freshness of={from({ status: 'delayed', delay_minutes: 15 })} />);
  expect(container.textContent).toContain('delayed');
  expect(container.textContent).toContain('Delayed by about 15 minutes');
  rerender(<Freshness of={from({ status: 'stale' })} />);
  expect(container.textContent).toContain('This is the last known value.');
  rerender(<Freshness of={from({ synthetic: true })} />);
  expect(container.textContent).toContain('(simulated)');
});

test('direction is readable without colour', () => {
  const { container, rerender } = render(<Change value={1.5} />);
  expect(container.textContent).toBe('+1.50%');
  rerender(<Change value={-1.5} />);
  expect(container.textContent).toBe('−1.50%');
  rerender(<Change value={null} />);
  expect(container.textContent).not.toContain('0');
});
