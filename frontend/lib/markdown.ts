/** The little Markdown an answer needs, as plain data. Nothing in an answer can become HTML or a working link. */
export interface Inline { kind: 'text' | 'strong' | 'em' | 'code'; text: string }
export type Part = { kind: 'p'; line: Inline[] } | { kind: 'ul'; items: Inline[][] } | { kind: 'ol'; start: number; items: Inline[][] } | { kind: 'pre'; text: string };

const MARKS = /`([^`]+)`|\*\*(.+?)\*\*|\*([^*\s](?:[^*]*[^*\s])?)\*|\[([^\]]+)\]\([^)]*\)/g;

export function inline(text: string): Inline[] {
  const out: Inline[] = [];
  let last = 0;
  for (const m of text.matchAll(MARKS)) {
    if (m.index > last) out.push({ kind: 'text', text: text.slice(last, m.index) });
    out.push(m[1] !== undefined ? { kind: 'code', text: m[1] } : m[2] !== undefined ? { kind: 'strong', text: m[2].replaceAll('`', '') } : m[3] !== undefined ? { kind: 'em', text: m[3] } : { kind: 'text', text: m[4] });
    last = m.index + m[0].length;
  }
  if (last < text.length) out.push({ kind: 'text', text: text.slice(last) });
  return out;
}

export function parse(source: string): Part[] {
  const parts: Part[] = [], lines = source.replaceAll('\r', '').split('\n');
  let paragraph: string[] = [];
  const flush = () => { if (paragraph.length) parts.push({ kind: 'p', line: inline(paragraph.join(' ')) }); paragraph = []; };
  for (let n = 0; n < lines.length; n++) {
    const line = lines[n];
    if (/^\s*```/.test(line)) {
      flush();
      const code: string[] = [];
      while (++n < lines.length && !/^\s*```/.test(lines[n])) code.push(lines[n]);
      parts.push({ kind: 'pre', text: code.join('\n') });
      continue;
    }
    const item = line.match(/^\s*(?:([-*+])|(\d{1,3})[.)])\s+(.*)$/), head = line.match(/^#{1,6}\s+(.*)$/);
    if (item) {
      flush();
      const kind = item[1] ? 'ul' : 'ol', before = parts.at(-1);
      if (before?.kind === kind) before.items.push(inline(item[3]));
      else parts.push(kind === 'ul' ? { kind, items: [inline(item[3])] } : { kind, start: Number(item[2]), items: [inline(item[3])] });
    } else if (head) {
      flush();
      parts.push({ kind: 'p', line: [{ kind: 'strong', text: head[1].replace(/[*`]/g, '') }] });
    } else if (!line.trim()) flush();
    else paragraph.push(line.trim());
  }
  flush();
  return parts;
}
