export type Severity = 'critical' | 'high' | 'medium' | 'low' | 'info';
export type Level = 'critical' | 'high' | 'medium' | 'low';
export interface Factor { feature: string; name: string; unit: string; value: number; normal: number; push: number }
export interface Explanation {
  reasons: string[]; factors: Factor[]; base: number; raw: number; probabilities: Record<string, number>; leading: string;
  flip: { feature: string; from: number; to: number } | null; flip_sentence: string; features: Record<string, number>; unfamiliar: string[];
}
export interface Detection {
  id: string; label: string; title: string; stage: string; technique: [string, string] | null; meaning: string; source: string; source_count: number; target: string;
  start: number; end: number; offset: number; capture: string; capture_name: string; packets: number; bytes: number; connections: number; ports_tried: number; main_port: number;
  confidence: number; headline: string; explanation: Explanation; active?: boolean;
}
export interface Door {
  id: string; host: string; port: number; label: string; service: string; product: string; version: string; seen_by: string[]; activity: string[]; weaknesses: string[];
  risk: number; pressure: number; pressure_words: string;
}
export interface Weakness {
  id: string; door: string; port: number; kind: string; severity: Severity; title: string; detail: string; evidence: string; source: string; consequence: string;
  cve?: string; score?: number | null; remedy?: string; detection?: string; url?: string; scan?: string;
}
export interface Path { door: string; weakness: string; consequence: string; detection: string | null; pressure: number; severity: number; chance: number }
export interface Fix {
  id: string; kind: string; effort: number; effort_words: string; title: string; why: string; steps: string[]; closes: string[]; removes: string[]; blocks: string[];
  before: number; after: number; alone: number; alternative: boolean;
}
export interface Scan {
  id: string; kind: string; name: string; target: string; address: string; added: number; covered: string; weakness_count: number; incomplete?: boolean; shortened?: boolean; file?: string; site?: string;
  services: { port: number; label: string }[]; pages?: { path: string; status: number; title: string; sign_in: boolean }[];
}
export interface Consequence { id: string; title: string; chance: number }
export interface Story {
  host: string | null; hosts: { host: string; risk: number; attacks: number; doors: number }[]; headline: string; summary: string; risk: { score: number; level: Level };
  doors: Door[]; hidden_doors?: number; weaknesses: Weakness[]; detections: Detection[]; scans: Scan[]; paths: Path[]; consequences: Consequence[]; fixes: Fix[];
  possible: { port: number; product: string; count: number }[]; gaps: { no_scan: boolean; no_capture: boolean; different_systems: boolean; hosts_not_shown: number };
}
export interface Timeline { start: number; end: number; ordinary: number[]; attacks: Record<string, number[]> }
export interface Conversation { source: string; target: string; packets: number; replies: number; bytes: number; start: number; end: number; ports: number[]; port_count: number; protocols: string[]; verdict: string }
export interface Capture {
  id: string; name: string; added: number; packets: number; start: number; end: number; hosts: number; windows: number; timeline: Timeline; conversations: Conversation[];
  reading: { total: number; skipped: number; truncated: boolean; limited: boolean; crowded?: boolean; unlisted?: number };
}
export interface Job { id: string; kind: string; investigation: string; status: 'waiting' | 'running' | 'done' | 'failed'; stage: string; error: string | null }
export interface Investigation { id: string; title: string; origin: string; created: number; updated: number; same_system: boolean; captures: Capture[]; story: Story; jobs: Job[]; zap: boolean; gemini: boolean }
export interface Summary {
  id: string; title: string; origin: string; updated: number; headline: string; risk: { score: number; level: Level }; host: string | null; captures: number; scans: number;
  attacks: string[]; weaknesses: number; next: string | null;
}
export interface Live {
  feed: string; title: string; now: number; started: number | null; packets: number; dropped: number; full: boolean; rate: number; quiet: boolean; waiting: boolean;
  series: ({ t: number; ordinary: number } & Record<string, number>)[]; detections: Detection[]; unlisted: number; conversations: Conversation[];
  replay?: { running: boolean; progress: number; speed: number };
}
