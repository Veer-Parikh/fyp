export type Severity = 'critical' | 'high' | 'medium' | 'low' | 'info';
export type Level = 'critical' | 'high' | 'medium' | 'low';
export interface Risk { score: number; level: Level }
/** `subject` is the recording or system the work is about. */
export interface Job { id: string; kind: string; subject: string; status: 'waiting' | 'running' | 'done' | 'failed'; stage: string; error: string | null }

/* ---- intrusion detection ---- */
export interface Factor { feature: string; name: string; unit: string; value: number; normal: number; push: number }
export interface Explanation {
  reasons: string[]; factors: Factor[]; base: number; raw: number; probabilities: Record<string, number>; leading: string;
  flip: { feature: string; from: number; to: number } | null; flip_sentence: string; features: Record<string, number>; unfamiliar: string[];
}
export interface Detection {
  label: string; title: string; stage: string; technique: [string, string] | null; meaning: string; source: string; source_count: number; target: string; start: number; end: number;
  packets: number; bytes: number; connections: number; ports_tried: number; main_port: number; answered: number[]; confidence: number; headline: string; explanation: Explanation; active?: boolean;
}
/** A detection inside a saved recording, with what it led to and what to do. */
export interface Attack extends Detection { id: string; offset: number; outcome: string; response: string[]; place: { port: number | null; name: string; note: string } }
export interface Lanes { start: number; end: number; ordinary: number[]; attacks: Record<string, number[]> }
export interface Conversation { source: string; target: string; packets: number; replies: number; bytes: number; start: number; end: number; ports: number[]; port_count: number; protocols: string[]; verdict: string; attacks?: string[] }
export interface RecordingRow { id: string; title: string; origin: string; created: number; name: string; headline: string; attacks: string[]; detections: number; packets: number; hosts: number; start: number; end: number; timeline: Lanes }
export interface Incident { headline: string; summary: string; detections: Attack[]; targets: string[]; stages: { id: string; title: string; detections: string[] }[]; first: string | null }
export interface Recording {
  id: string; title: string; origin: string; created: number; name: string; packets: number; hosts: number; windows: number; start: number; end: number; timeline: Lanes; conversations: Conversation[]; incident: Incident;
  reading: { total: number; skipped: number; truncated: boolean; limited: boolean; crowded?: boolean; unlisted?: number };
}
export interface Live {
  feed: string; title: string; now: number; started: number | null; packets: number; dropped: number; full: boolean; rate: number; quiet: boolean; waiting: boolean;
  series: ({ t: number; ordinary: number } & Record<string, number>)[]; detections: Detection[]; unlisted: number; conversations: Conversation[];
  replay?: { running: boolean; progress: number; speed: number };
}

/* ---- vulnerability scanner ---- */
export interface Door { id: string; port: number; label: string; service: string; product: string; version: string; weaknesses: string[]; risk: number }
export interface Weakness {
  id: string; door: string; port: number | null; kind: string; severity: Severity; title: string; detail: string; evidence: string; source: string; consequence: string; cve?: string; score?: number | null; url?: string; scan?: string;
}
export interface Fix { id: string; kind: string; effort: number; effort_words: string; title: string; why: string; steps: string[]; closes: string[]; removes: string[]; before: number; after: number; alternative: boolean }
export interface Scan {
  id: string; kind: string; name: string; target: string; address: string; added: number; covered: string; weakness_count: number; replaced: boolean; incomplete?: boolean; shortened?: boolean; file?: string; site?: string;
  services: { port: number; label: string }[];
}
export interface Consequence { id: string; title: string; severity: Severity; weaknesses: string[] }
export interface Plan { chosen: string[]; score: number; level: Level; closed_doors: string[]; left: string[] }
export interface Assessment {
  headline: string; summary: string; risk: Risk; doors: Door[]; hidden_doors: number; weaknesses: Weakness[]; consequences: Consequence[]; fixes: Fix[]; scans: Scan[];
  possible: { port: number; product: string; count: number }[]; changes: { gone: number; new: number } | null; plan: Plan;
}
export interface Problem { text: string; when: number }
export interface SystemRow { id: string; title: string; origin: string; updated: number; target: string; address: string; problem: Problem | null; headline: string; risk: Risk; doors: number; severities: Partial<Record<Severity, number>>; checks: number; next: string | null; job: Job | null }
export interface System { id: string; title: string; origin: string; created: number; updated: number; target: string; address: string; problem: Problem | null; assessment: Assessment; job: Job | null; zap: boolean }

/* ---- the assistant ---- */
export interface Block { text: string; cites: string[] }
export interface Source { id: string; kind: 'guidance' | 'vulnerability' | 'record'; title: string; text: string }
export interface Reply { blocks: Block[]; sources: Source[]; by: 'gemini' | 'library'; note: string | null }
export interface ChatStart { gemini: boolean; covers: string; record: { noun: string; title: string } | null; suggestions: string[] }
