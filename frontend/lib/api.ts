'use client';
import { useCallback, useEffect, useRef, useState } from 'react';
import type { Job } from './types';

export class ApiError extends Error {}

export async function api<T = unknown>(path: string, init: RequestInit & { json?: unknown } = {}): Promise<T> {
  const { json, ...rest } = init;
  let answer: Response;
  try {
    answer = await fetch(`/api/${path}`, { ...rest, ...(json === undefined ? {} : { body: JSON.stringify(json), headers: { 'Content-Type': 'application/json' } }) });
  } catch (error) {
    if ((error as Error).name === 'AbortError') throw error;
    throw new ApiError('Parallax cannot be reached. Check that it is still running.');
  }
  const body = await answer.json().catch(() => null);
  if (!answer.ok) throw new ApiError(typeof body?.detail === 'string' ? body.detail : 'Something in that request was not accepted. Check what you entered.');
  return body as T;
}

/** Load a path, and again every `every` milliseconds when given. Keeps the last good answer on screen if a later one fails. */
export function useApi<T>(path: string | null, every = 0) {
  const [state, set] = useState<{ path: string | null; data: T | null; error: string | null }>({ path, data: null, error: null });
  const [round, again] = useState(0);
  const waiting = useRef<(() => void)[]>([]);
  useEffect(() => {
    if (!path) return;
    const control = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    const load = async () => {
      try {
        const data = await api<T>(path, { signal: control.signal });
        set({ path, data, error: null });
      } catch (error) {
        if (control.signal.aborted) return;
        set(old => ({ path, data: old.path === path ? old.data : null, error: (error as Error).message }));
      }
      waiting.current.splice(0).forEach(done => done());
      if (every && !control.signal.aborted) timer = setTimeout(load, every);
    };
    load();
    return () => { control.abort(); clearTimeout(timer); };
  }, [path, every, round]);
  const reload = useCallback(() => new Promise<void>(done => { waiting.current.push(done); again(n => n + 1); }), []);
  const fresh = state.path === path;
  return { data: fresh ? state.data : null, error: fresh ? state.error : null, reload };
}

export async function follow(job: Job, tell: (stage: string) => void): Promise<void> {
  for (let now = job; ; now = await api<Job>(`jobs/${job.id}`)) {
    if (now.status === 'done') return;
    if (now.status === 'failed') throw new ApiError(now.error ?? 'This check did not finish.');
    tell(now.stage);
    await new Promise(r => setTimeout(r, 400));
  }
}

export function useWidth<T extends HTMLElement>() {
  const ref = useRef<T>(null);
  const [width, set] = useState(0);
  useEffect(() => {
    if (!ref.current) return;
    const watch = new ResizeObserver(([e]) => set(Math.round(e.contentRect.width)));
    watch.observe(ref.current);
    return () => watch.disconnect();
  }, []);
  return [ref, width] as const;
}
