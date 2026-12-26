import { api } from '@/api/client';

/** Why notifications cannot be switched on here, or null when they can. */
export function pushProblem(): string | null {
  const iphone = /iPhone|iPad/.test(navigator.userAgent) || (/Macintosh/.test(navigator.userAgent) && navigator.maxTouchPoints > 1);
  const installed = window.matchMedia('(display-mode: standalone)').matches;
  if (!window.isSecureContext) return 'This needs a secure connection (https). See docs/iphone-access.md.';
  if (iphone && !installed) return 'On an iPhone, first add APEX AI to the Home Screen (Share, Add to Home Screen) and open it from there.';
  if (!('serviceWorker' in navigator) || !('PushManager' in window) || !('Notification' in window)) return 'This browser does not support notifications from web apps.';
  if (Notification.permission === 'denied') return 'Notifications are blocked for this site in the browser settings.';
  return null;
}

const registration = () => navigator.serviceWorker.getRegistration('/');
export async function pushActive(): Promise<boolean> {
  if (!('serviceWorker' in navigator) || !('PushManager' in window)) return false;
  return !!(await (await registration())?.pushManager.getSubscription());
}

export async function pushOn(): Promise<void> {
  // The permission question has to follow the tap directly, before anything else is awaited.
  if ((await Notification.requestPermission()) !== 'granted') throw new Error('Notifications were not allowed');
  const reg = await registration();
  if (!reg) throw new Error('The app is not fully installed yet. Reload the page and try again.');
  const { public_key } = await api<{ public_key: string }>('push');
  const raw = atob(public_key.replaceAll('-', '+').replaceAll('_', '/').padEnd(Math.ceil(public_key.length / 4) * 4, '='));
  const sub = await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: Uint8Array.from(raw, (c) => c.charCodeAt(0)) });
  await api('push/subscribe', { body: sub.toJSON() });
}

export async function pushOff(): Promise<void> {
  const sub = await (await registration())?.pushManager.getSubscription();
  if (!sub) return;
  await api('push/unsubscribe', { body: { endpoint: sub.endpoint } });
  await sub.unsubscribe();
}
