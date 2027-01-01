'use client';
import { useEffect, useMemo, useState } from 'react';
import { Loading, Notice } from '@/components/chrome';
import { Contributions } from '@/components/inspector';
import { Anaglyph } from '@/components/logo';
import { api, useApi } from '@/lib/api';
import type { Explanation } from '@/lib/types';
import { amount, ATTACK, capital, plural, sure } from '@/lib/words';

interface Row { name: string; origin: string; set: string; truth: string; windows: number; correct: number; detected: boolean; note: string }
interface Model {
  features: string[]; normal: Record<string, number>; limits: Record<string, number>; training_windows: Record<string, number>; catalogue: Record<string, { name: string; unit: string }>; attacks: Record<string, { title: string; meaning: string }>;
  evaluation: {
    real_attacks: Row[]; real_normal: { name: string; windows: number; false_alarms: number }[]; false_alarms: number; normal_windows: number; windows_per_second: number;
    faithfulness: { cases: number; top3_drop: number; random3_drop: number }; examples: Record<string, { name: string; features: Record<string, number> }>;
    blind_rounds: { round: number; cases: { name: string; truth: string; caught: boolean }[] }[];
  };
}
type Verdict = Explanation & { label: string; confidence: number };

export default function DetectorPage() {
  const { data: model, error } = useApi<Model>('model');
  if (!model) return error ? <div className="page"><Notice tone="bad">{error}</Notice></div> : <Loading />;
  const e = model.evaluation, last = e.blind_rounds.at(-1)!, caught = last.cases.filter(c => c.caught).length;
  const missed = e.real_attacks.filter(r => !r.detected);
  return (
    <div className="page detector">
      <title>Detector, Parallax</title>
      <section className="headline">
        <div><h1>It judges behaviour, and it shows its misses</h1><p>The detector looks at what one machine did to another over ten seconds. It learned from simulated attacks and ordinary traffic, then faced recordings of real tools it had never met.</p></div>
        <p className="risk-big"><Anaglyph apart={2}>{`${caught}/${last.cases.length}`}</Anaglyph><span>real tools caught in the<br />last blind test</span></p>
      </section>
      <section>
        <h2>Three blind tests</h2>
        <p>Each round used tools the detector had not seen. After a miss it was improved, which spoils that round for testing, so the next round needed new tools. All three results stay here.</p>
        <ol className="rounds">
          {e.blind_rounds.map(r => {
            const n = r.cases.filter(c => c.caught).length;
            return <li key={r.round}><h3>Round {r.round}: {n} of {r.cases.length}</h3><ul>{r.cases.map(c => <li key={c.name} className={c.caught ? 'caught' : 'missed'}><span>{c.name}<small>{c.caught ? 'Caught' : 'Missed'}</small></span></li>)}</ul></li>;
          })}
        </ol>
      </section>
      <section className="facts-row">
        <div><h2>{e.false_alarms === 0 ? 'No false alarms' : plural(e.false_alarms, 'false alarm')} in {e.normal_windows} samples</h2><p>of real ordinary traffic: browsing, calls, downloads and file transfers it had not trained on. A bigger or busier network will differ, so expect some.</p></div>
        <div><h2>Its reasons are the real reasons</h2><p>Undo the three reasons it gives and its confidence falls by {Math.round(e.faithfulness.top3_drop * 100)} points. Undo three others at random and it falls by {Math.round(e.faithfulness.random3_drop * 100)}. Tested on {e.faithfulness.cases} attacks.</p></div>
      </section>
      <section>
        <h2>What it still misses</h2>
        <ul className="misses">{missed.map(r => <li key={r.name}><strong>{r.name}</strong><p>{r.note}</p></li>)}<li><strong>Attacks hidden in the contents</strong><p>Parallax never reads what packets contain, so it can’t see a harmful request that looks like a normal one. The exposure side shows where such a request would work.</p></li></ul>
      </section>
      <WhatIf model={model} />
      <section>
        <h2>Every recording it was checked on</h2>
        <div className="scroll"><table>
          <thead><tr><th>Recording</th><th>Attack</th><th className="num">Samples</th><th>Result</th><th>What was learned</th></tr></thead>
          <tbody>{e.real_attacks.map(r => <tr key={r.name}><td>{r.name}<small>{r.origin}</small></td><td>{ATTACK[r.truth]}</td><td className="num">{r.correct} of {r.windows}</td><td>{r.detected ? 'Caught' : 'Missed'}</td><td>{r.note || (r.set.startsWith('round') ? `Used in blind ${r.set}` : 'Caught without changes')}</td></tr>)}</tbody>
        </table></div>
      </section>
    </div>
  );
}

const SHOWN = ['ports_tried', 'connections_per_s', 'logins_per_s', 'web_requests_per_s', 'packets_per_connection', 'bytes_per_packet', 'reply_ratio', 'sources'];

function WhatIf({ model }: { model: Model }) {
  const examples = model.evaluation.examples;
  const [from, setFrom] = useState('password_guessing');
  const [row, setRow] = useState<Record<string, number>>(examples.password_guessing?.features ?? model.normal);
  const [said, say] = useState<Verdict | null>(null);
  const body = useMemo(() => JSON.stringify(row), [row]);
  useEffect(() => {
    const control = new AbortController(), wait = setTimeout(() => api<Verdict>('model/explain', { method: 'POST', json: { features: JSON.parse(body) }, signal: control.signal }).then(say).catch(() => {}), 60);
    return () => { clearTimeout(wait); control.abort(); };
  }, [body]);
  const pick = (k: string) => { setFrom(k); setRow(k === 'normal' ? model.normal : examples[k].features); };
  const top = (f: string) => (model.catalogue[f].unit === 'share' ? 1 : f === 'reply_ratio' ? 5 : Math.max(10, model.limits[f], row[f]));
  const toSlider = (f: string, v: number) => (top(f) <= 5 ? v / top(f) : Math.log1p(v) / Math.log1p(top(f))) * 1000;
  const toValue = (f: string, s: number) => { const v = top(f) <= 5 ? (s / 1000) * top(f) : Math.expm1((s / 1000) * Math.log1p(top(f))); return v >= 20 ? Math.round(v) : Math.round(v * 100) / 100; };
  const quiet = !said || said.label === 'normal';
  return (
    <section className="whatif">
      <h2>Change its mind</h2>
      <p>Start from a real recording, then move a value and watch the verdict.</p>
      <div className="picker" role="group" aria-label="Start from">{['normal', ...Object.keys(examples)].map(k => <button key={k} aria-pressed={from === k} onClick={() => pick(k)}>{ATTACK[k]}</button>)}</div>
      <div className="whatif-grid">
        <div className="knobs">{SHOWN.map(f => <label key={f}><span>{model.catalogue[f].name}<b>{amount(row[f], model.catalogue[f].unit)}</b></span><input type="range" min={0} max={1000} value={toSlider(f, row[f])} aria-valuetext={amount(row[f], model.catalogue[f].unit)} onChange={e => setRow({ ...row, [f]: toValue(f, Number(e.target.value)) })} /></label>)}</div>
        {said && <div aria-live="polite" className={`verdict-panel ${quiet ? '' : 'attack'}`}>
          <h3>{quiet ? 'Looks ordinary' : said.label === 'unclear' ? 'Not sure' : ATTACK[said.label]}</h3>
          <p className="muted">{capital(sure(said.confidence))}{said.label === 'unclear' ? `. Closest to ${ATTACK[said.leading].toLowerCase()}, but below the 60% needed to name it` : ''}.</p>
          {said.leading !== 'normal' && <p>{said.flip_sentence}</p>}
          <Contributions factors={said.factors} attack={said.leading === 'normal' ? 'ordinary' : ATTACK[said.leading]} flipped={said.leading === 'normal'} />
        </div>}
      </div>
    </section>
  );
}
