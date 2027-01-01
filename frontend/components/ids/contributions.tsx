import type { Factor } from '@/lib/types';
import { amount } from '@/lib/words';

/** How strongly each sign pushed the detector, and in which direction. */
export function Contributions({ factors, limit = 6, attack, flipped }: { factors: Factor[]; limit?: number; attack: string; flipped?: boolean }) {
  const rows = factors.slice(0, limit), top = Math.max(.01, ...rows.map(f => Math.abs(f.push)));
  return (
    <div className="contributions">
      <div className="scale small muted"><span>Points {flipped ? 'away' : 'to ordinary'}</span><span>Points to {/^(SYN|UDP)/.test(attack) ? attack : attack.toLowerCase()}</span></div>
      <ul>
        {rows.map(f => (
          <li key={f.feature} title={`Push ${f.push.toFixed(2)}`}>
            <span>{f.name}<small>{amount(f.value, f.unit)}, ordinary is {amount(f.normal, f.unit)}</small></span>
            <span className="bar" aria-label={`${f.push > 0 ? 'Towards' : 'Away from'} ${attack.toLowerCase()}, strength ${Math.abs(f.push).toFixed(1)}`}><i className={f.push > 0 ? 'toward' : 'away'} style={{ width: `${(Math.abs(f.push) / top) * 50}%` }} /></span>
          </li>
        ))}
      </ul>
    </div>
  );
}
