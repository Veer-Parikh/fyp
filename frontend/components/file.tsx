'use client';
import { useId, useState } from 'react';
import { size } from '@/lib/words';

export function FilePick({ file, onPick, accept, label, hint }: { file: File | null; onPick: (f: File | null) => void; accept: string; label: string; hint: string }) {
  const id = useId();
  const [over, setOver] = useState(false);
  return (
    <div className={`pick${over ? ' over' : ''}${file ? ' full' : ''}`} onDragOver={e => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)}
      onDrop={e => { e.preventDefault(); setOver(false); if (e.dataTransfer.files[0]) onPick(e.dataTransfer.files[0]); }}>
      <input id={id} type="file" accept={accept} onChange={e => onPick(e.target.files?.[0] ?? null)} aria-describedby={`${id}-hint`} />
      <label htmlFor={id}>{file ? file.name : label}</label>
      <small id={`${id}-hint`}>{file ? `${size(file.size)}. Choose another to replace it.` : hint}</small>
    </div>
  );
}
