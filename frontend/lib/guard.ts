/** Decides whether a request may reach the API. Parallax has no accounts, so these checks are what keeps other websites out. */

const LOCAL = new Set(['localhost', '127.0.0.1', '[::1]']);

export function hostOf(value: string | null): string {
  try {
    return value ? new URL(value.includes('://') ? value : `http://${value}`).hostname : '';
  } catch {
    return '';
  }
}

export function refuse(method: string, path: string, headers: Headers, extraHosts = ''): string | null {
  const host = headers.get('host');
  const allowed = new Set([...LOCAL, ...extraHosts.split(',').map(h => h.trim()).filter(Boolean)]);
  // A page elsewhere can point its own name at this machine. Its name is not on this list.
  if (!allowed.has(hostOf(host))) return 'Open Parallax from the address it was started on.';
  if (method === 'GET' || method === 'HEAD') return headers.get('sec-fetch-site') === 'cross-site' ? 'This request came from another website.' : null;
  if (/^sensor\/(host|lab)$/.test(path)) return headers.get('origin') ? 'Sensors do not run in a browser.' : null;
  const origin = headers.get('origin');
  if (!origin || origin === 'null') return 'This request did not come from Parallax.';
  try {
    return new URL(origin).host === host ? null : 'This request came from another website.';
  } catch {
    return 'This request did not come from Parallax.';
  }
}
