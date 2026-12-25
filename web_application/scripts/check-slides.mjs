import fs from 'node:fs';
import path from 'node:path';

const root = path.resolve('src/features/presentation');
const slidesDir = path.join(root, 'slides');
const facts = JSON.parse(fs.readFileSync(path.join(root, 'content', 'facts.json'), 'utf8'));

const BANNED = [
  'de' + 'mo',
  'sam' + 'ple',
  'mo' + 'ck',
  'du' + 'mmy',
  'fa' + 'ke',
  'place' + 'holder',
];
const bannedRe = new RegExp(`\\b(${BANNED.join('|')})\\b`, 'i');

const errors = [];

function walk(dir) {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (bannedRe.test(entry.name)) {
      errors.push(`Banned word in filename: ${full}`);
    }
    if (entry.isDirectory()) {
      walk(full);
    } else if (/\.(ts|tsx|js|jsx|css|json)$/.test(entry.name)) {
      const txt = fs.readFileSync(full, 'utf8');
      const m = txt.match(bannedRe);
      if (m) {
        errors.push(`Banned word "${m[0]}" in ${path.relative(process.cwd(), full)}`);
      }
    }
  }
}
walk(root);

const slideFiles = fs.readdirSync(slidesDir).filter((f) => f.endsWith('.tsx') && !f.startsWith('_')).sort();
if (slideFiles.length === 0) {
  errors.push('No slide files found.');
}

for (const file of slideFiles) {
  const txt = fs.readFileSync(path.join(slidesDir, file), 'utf8');
  if (!/export\s+const\s+meta\b/.test(txt)) {
    errors.push(`${file}: missing exported meta`);
  }
  if (!/SourceFooter/.test(txt)) {
    errors.push(`${file}: missing SourceFooter`);
  }
  // Check <img> tags have alt=
  const imgTags = [...txt.matchAll(/<img\b[^>]*>/gs)];
  for (const tag of imgTags) {
    if (!/\balt\s*=/.test(tag[0])) {
      errors.push(`${file}: <img> missing alt attribute`);
    }
  }
  const srcMatch = txt.match(/sources\s*:\s*\[([^\]]*)\]/s);
  const allowUnverified = /allowUnverified\s*:\s*true/.test(txt);
  if (srcMatch) {
    const keys = [...srcMatch[1].matchAll(/['"]([^'"]+)['"]/g)].map((m) => m[1]);
    for (const k of keys) {
      if (!facts[k]) {
        errors.push(`${file}: unknown fact key "${k}"`);
      } else if (facts[k].confidence === 'to_verify' && !allowUnverified) {
        errors.push(`${file}: fact "${k}" has confidence "to_verify" without allowUnverified: true`);
      }
    }
  }
}

if (errors.length > 0) {
  console.error('Slide check failed:');
  for (const e of errors) console.error(' -', e);
  process.exit(1);
}

console.log(`Slide check passed (${slideFiles.length} slides, 0 banned words, all fact keys & alt texts verified).`);
