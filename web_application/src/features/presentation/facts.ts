import rawFacts from './content/facts.json';
import type { FactEntry } from './types';

export const FACTS = rawFacts as Record<string, FactEntry>;

export function getVerifiedFact(key: string, allowUnverified = false): FactEntry | null {
  const entry = FACTS[key];
  if (!entry) return null;
  if (entry.confidence === 'to_verify' && !allowUnverified) {
    return null;
  }
  return entry;
}

export function formatSourceFooter(keys: string[] | undefined, allowUnverified = false): string[] {
  if (!keys || keys.length === 0) return [];
  const out: string[] = [];
  const seen = new Set<string>();
  for (const k of keys) {
    const f = getVerifiedFact(k, allowUnverified);
    if (!f) continue;
    const line = `${f.source} (${f.year}, ${f.geography})`;
    if (!seen.has(line)) {
      seen.add(line);
      out.push(line);
    }
  }
  return out;
}
