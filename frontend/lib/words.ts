import type { Severity } from './types.ts';

export const ATTACK: Record<string, string> = {
  port_scan: 'Port scan', password_guessing: 'Password guessing', syn_flood: 'SYN flood', udp_flood: 'UDP flood', web_flood: 'Web flood', unclear: 'Unclear', normal: 'Ordinary',
};
export const CONSEQUENCE: Record<string, string> = {
  takeover: 'Someone else controls the system', data: 'Private data is read', account: 'Someone signs in as a real user', outage: 'The service stops for everyone', visitors: 'Visitors are tricked or tracked',
};
export const plural = (n: number, one: string, many = `${one}s`) => `${n.toLocaleString('en')} ${n === 1 ? one : many}`;
export const clock = (s: number) => `${Math.floor(Math.max(0, s) / 60)}:${String(Math.floor(Math.max(0, s) % 60)).padStart(2, '0')}`;
export const size = (bytes: number) => (bytes < 1e3 ? `${bytes} B` : bytes < 1e6 ? `${(bytes / 1e3).toFixed(0)} KB` : `${(bytes / 1e6).toFixed(1)} MB`);
export const capital = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);
export function ago(seconds: number, now = Date.now() / 1000) {
  const s = Math.max(0, now - seconds);
  if (s < 60) return 'just now';
  if (s < 3600) return `${plural(Math.round(s / 60), 'minute')} ago`;
  if (s < 86400) return `${plural(Math.round(s / 3600), 'hour')} ago`;
  return new Date(seconds * 1000).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' });
}
export function amount(value: number, unit: string) {
  const n = unit === 'share' ? (value > 0 && value < .005 ? 'under 1%' : `${Math.round(value * 100)}%`) : value >= 100 || Number.isInteger(value) ? Math.round(value).toLocaleString('en') : value >= 1 ? value.toFixed(1).replace(/\.0$/, '') : value.toPrecision(2).replace(/0+$/, '').replace(/\.$/, '');
  return unit === 'share' || unit === 'ratio' ? n : `${n} ${n === '1' ? unit.replace(/^(\S+?)s\b/, '$1') : unit}`;
}
/** Door 0 is not a port. It holds findings in source code. */
export const doorTag = (port: number) => (port > 0 ? String(port) : 'Code');
export const doorName = (d: { label: string; port: number }) => (d.port > 0 ? `${d.label}, port ${d.port}` : d.label);
/** Rounding must never turn a strong guess into certainty. */
export const sure = (p: number) => (p > .99 ? 'over 99% sure' : `${Math.round(p * 100)}% sure`);
/** "3 critical, 9 high" */
export const severities = (counts: Partial<Record<Severity, number>>) => (Object.entries(counts) as [Severity, number][]).filter(([k]) => k !== 'info').slice(0, 3).map(([k, n]) => `${n} ${k}`).join(', ');
