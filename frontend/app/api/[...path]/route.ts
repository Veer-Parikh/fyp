import type { NextRequest } from 'next/server';
import { refuse } from '@/lib/guard';

export const dynamic = 'force-dynamic';
const API = process.env.API_URL ?? 'http://127.0.0.1:9000';
const PASS = ['content-type', 'x-sensor-key'];

const say = (detail: string, status: number) => Response.json({ detail }, { status });

async function forward(request: NextRequest, { params }: { params: Promise<{ path: string[] }> }) {
  const path = (await params).path;
  const reason = refuse(request.method, path.join('/'), request.headers, process.env.PARALLAX_HOSTS);
  if (reason) return say(reason, 403);
  const headers = new Headers();
  for (const name of PASS) {
    const value = request.headers.get(name);
    if (value) headers.set(name, value);
  }
  try {
    const answer = await fetch(`${API}/api/${path.map(encodeURIComponent).join('/')}${request.nextUrl.search}`, {
      method: request.method, headers, cache: 'no-store', redirect: 'manual', signal: request.signal,
      ...(request.body ? { body: request.body, duplex: 'half' } : {}),
    } as RequestInit);
    const out = new Headers({ 'Cache-Control': 'no-store' });
    for (const name of ['content-type', 'content-disposition']) {
      const value = answer.headers.get(name);
      if (value) out.set(name, value);
    }
    return new Response(answer.body, { status: answer.status, headers: out });
  } catch {
    return say('Parallax is starting up or has stopped. Wait a few seconds and try again.', 502);
  }
}
export { forward as GET, forward as POST, forward as PATCH, forward as DELETE };
