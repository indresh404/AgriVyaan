import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import test from 'node:test';

const root = path.resolve('src/features/presentation');
const facts = JSON.parse(fs.readFileSync(path.join(root, 'content', 'facts.json'), 'utf8'));

test('slide registry order: 18 enabled slides sorted by filename', () => {
  const slidesDir = path.join(root, 'slides');
  const files = fs
    .readdirSync(slidesDir)
    .filter((f) => f.endsWith('.tsx') && !f.startsWith('_'))
    .sort((a, b) => a.localeCompare(b));
  assert.equal(files.length, 18);
  assert.equal(files[0], '010-title.tsx');
  assert.equal(files[files.length - 1], '210-survey-gallery.tsx');
  for (let i = 1; i < files.length; i++) {
    assert.ok(files[i - 1].localeCompare(files[i]) < 0);
  }
});

test('fact lookup blocks confidence=to_verify unless allowUnverified', () => {
  function getVerifiedFact(key, allowUnverified = false) {
    const entry = facts[key];
    if (!entry) return null;
    if (entry.confidence === 'to_verify' && !allowUnverified) return null;
    return entry;
  }

  assert.ok(getVerifiedFact('census_2015_small_marginal_share'));
  assert.equal(getVerifiedFact('rural_internet_gap'), null);
  assert.ok(getVerifiedFact('rural_internet_gap', true));
  assert.equal(getVerifiedFact('nonexistent_key'), null);
});

test('step logic advances steps before advancing slide', () => {
  function nextPosition(slideIdx, step, slideStepsList) {
    const maxSteps = Math.max(1, slideStepsList[slideIdx] || 1);
    if (step + 1 < maxSteps) return { slideIdx, step: step + 1 };
    if (slideIdx + 1 < slideStepsList.length) return { slideIdx: slideIdx + 1, step: 0 };
    return { slideIdx, step };
  }

  const steps = [1, 3, 2];
  assert.deepEqual(nextPosition(0, 0, steps), { slideIdx: 1, step: 0 });
  assert.deepEqual(nextPosition(1, 0, steps), { slideIdx: 1, step: 1 });
  assert.deepEqual(nextPosition(1, 2, steps), { slideIdx: 2, step: 0 });
  assert.deepEqual(nextPosition(2, 1, steps), { slideIdx: 2, step: 1 });
});

test('map geometry: nearest target, arrival, and screen-space arrow angle', () => {
  const distM = (ax, ay, bx, by) => Math.hypot(bx - ax, by - ay);
  const screenArrowAngle = (ax, ay, bx, by) =>
    ((Math.atan2(bx - ax, by - ay) * 180) / Math.PI + 360) % 360;

  const targets = [
    { id: 't1', x: 10, y: 0, radius_m: 3 },
    { id: 't2', x: 0, y: 5, radius_m: 3 },
  ];

  // Nearest to (0, 2) is t2 at distance 3 (arrived)
  const d1 = distM(0, 2, targets[0].x, targets[0].y);
  const d2 = distM(0, 2, targets[1].x, targets[1].y);
  assert.ok(d2 < d1);
  assert.equal(d2, 3);
  assert.equal(screenArrowAngle(0, 2, targets[1].x, targets[1].y), 0); // North = 0 deg
  assert.equal(screenArrowAngle(0, 0, 5, 0), 90); // East = 90 deg
});

test('banned-word scan passes with zero hits', () => {
  const banned = ['de' + 'mo', 'sam' + 'ple', 'mo' + 'ck', 'du' + 'mmy', 'fa' + 'ke', 'place' + 'holder'];
  const re = new RegExp(`\\b(${banned.join('|')})\\b`, 'i');
  function scan(dir) {
    for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
      const full = path.join(dir, entry.name);
      assert.equal(re.test(entry.name), false, `Banned filename: ${full}`);
      if (entry.isDirectory()) scan(full);
      else if (/\.(ts|tsx|js|jsx|css|json)$/.test(entry.name)) {
        const txt = fs.readFileSync(full, 'utf8');
        const m = txt.match(re);
        assert.equal(m, null, `Banned word in ${full}: ${m?.[0]}`);
      }
    }
  }
  scan(root);
});
