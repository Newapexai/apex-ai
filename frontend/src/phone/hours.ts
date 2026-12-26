/** Opening hours of the New York Stock Exchange, calculated rather than downloaded. Same calendar as backend/apex/market/hours.py. */
import type { MarketHours } from '@/api/types';

const DAY = 86400_000;
/** A calendar day is kept as midnight UTC of that date. */
const day = (y: number, m: number, d: number) => Date.UTC(y, m - 1, d);
const weekday = (t: number) => (new Date(t).getUTCDay() + 6) % 7; // Monday is 0
const nth = (y: number, m: number, wd: number, n: number) => day(y, m, 1) + (((wd - weekday(day(y, m, 1)) + 7) % 7) + 7 * (n - 1)) * DAY;
const observed = (t: number) => (weekday(t) === 5 ? t - DAY : weekday(t) === 6 ? t + DAY : t);

function easter(y: number): number {
  const a = y % 19, b = Math.floor(y / 100), c = y % 100, d = Math.floor(b / 4), e = b % 4;
  const g = Math.floor((8 * b + 13) / 25), h = (19 * a + b - d - g + 15) % 30, i = Math.floor(c / 4), k = c % 4;
  const m = (32 + 2 * e + 2 * i - h - k) % 7, n = Math.floor((a + 11 * h + 22 * m) / 451), x = h + m - 7 * n + 114;
  return day(y, Math.floor(x / 31), (x % 31) + 1);
}
const cache = new Map<number, Map<number, string>>();
function holidays(y: number): Map<number, string> {
  let out = cache.get(y);
  if (!out) {
    out = new Map([
      [nth(y, 1, 0, 3), 'Martin Luther King Jr. Day'], [nth(y, 2, 0, 3), "Presidents' Day"], [easter(y) - 2 * DAY, 'Good Friday'],
      [day(y, 5, 31) - weekday(day(y, 5, 31)) * DAY, 'Memorial Day'], [observed(day(y, 7, 4)), 'Independence Day'], [nth(y, 9, 0, 1), 'Labor Day'],
      [nth(y, 11, 3, 4), 'Thanksgiving'], [observed(day(y, 12, 25)), 'Christmas'], [observed(day(y, 6, 19)), 'Juneteenth'],
    ]);
    // The exchange does not move New Year's Day to a Friday in the old year.
    if (weekday(day(y, 1, 1)) !== 5) out.set(observed(day(y, 1, 1)), "New Year's Day");
    cache.set(y, out);
  }
  return out;
}
/** Closing time in minutes after midnight in New York, or null when the exchange stays closed. */
function closing(t: number): number | null {
  const d = new Date(t);
  const y = d.getUTCFullYear();
  if (weekday(t) >= 5 || holidays(y).has(t)) return null;
  const half = `${d.getUTCMonth() + 1}-${d.getUTCDate()}`;
  return half === '7-3' || half === '12-24' || t === nth(y, 11, 3, 4) + DAY ? 13 * 60 : 16 * 60;
}
const OPEN = 9 * 60 + 30;

const format = new Intl.DateTimeFormat('en-US', { timeZone: 'America/New_York', hourCycle: 'h23', year: 'numeric', month: 'numeric', day: 'numeric', hour: 'numeric', minute: 'numeric', second: 'numeric' });
function newYork(ms: number): { day: number; minutes: number } {
  const p = Object.fromEntries(format.formatToParts(ms).map((x) => [x.type, Number(x.value)])) as Record<string, number>;
  return { day: day(p.year!, p.month!, p.day!), minutes: p.hour! * 60 + p.minute! + p.second! / 60 };
}
/** New York wall time to seconds since 1970. */
function stamp(t: number, minutes: number): number {
  const wall = t + minutes * 60_000;
  for (const offset of [5, 4]) {
    const ms = wall + offset * 3600_000;
    const back = newYork(ms);
    if (back.day === t && Math.abs(back.minutes - minutes) < 0.01) return ms / 1000;
  }
  return (wall + 5 * 3600_000) / 1000;
}

export function marketStatus(at = Date.now() / 1000): MarketHours {
  const now = newYork(at * 1000);
  const close = closing(now.day);
  const open = close !== null && now.minutes >= OPEN && now.minutes < close;
  let next = now.day;
  if (close === null || now.minutes >= OPEN) do next += DAY; while (closing(next) === null);
  const year = new Date(now.day).getUTCFullYear();
  const reason = open ? '' : (holidays(year).get(now.day) ?? (weekday(now.day) >= 5 ? 'Weekend' : 'Outside trading hours'));
  return { open, reason, next_open: open ? null : stamp(next, OPEN), closes_at: open ? stamp(now.day, close) : null };
}
/** When the newest finished session had its final prices: 16:30 in New York, which includes the delay of free sources. */
export function lastSettled(at = Date.now() / 1000): number {
  const now = newYork(at * 1000);
  let d = now.minutes >= 16.5 * 60 ? now.day : now.day - DAY;
  while (closing(d) === null) d -= DAY;
  return stamp(d, 16.5 * 60);
}
