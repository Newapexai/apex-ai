import { Bitcoin, BriefcaseBusiness, ChartCandlestick, FlaskConical, House, MessageSquareText, Newspaper, PawPrint, Radar, Settings, Star, Target, type LucideIcon } from 'lucide-react';

export interface Place {
  to: string;
  label: string;
  icon: LucideIcon;
}
export const PLACES: Place[] = [
  { to: '/', label: 'Dashboard', icon: House },
  { to: '/crypto', label: 'Crypto', icon: Bitcoin },
  { to: '/stocks', label: 'Stocks', icon: ChartCandlestick },
  { to: '/memes', label: 'Meme coins', icon: PawPrint },
  { to: '/scanner', label: 'Scanner', icon: Radar },
  { to: '/news', label: 'News', icon: Newspaper },
  { to: '/analyst', label: 'Analyst', icon: MessageSquareText },
  { to: '/paper', label: 'Paper trading', icon: BriefcaseBusiness },
  { to: '/backtest', label: 'Backtesting', icon: FlaskConical },
  { to: '/lab', label: 'Forecast lab', icon: Target },
  { to: '/watchlists', label: 'Watchlists', icon: Star },
  { to: '/settings', label: 'Settings', icon: Settings },
];
export const place = (to: string) => PLACES.find((p) => p.to === to)!;
