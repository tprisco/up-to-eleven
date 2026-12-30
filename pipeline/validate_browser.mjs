// validate_browser.mjs: run the EBU test signals through the meter on the "Check your own copy" page.
//
//     node pipeline/validate_browser.mjs            (reads docs/index.html)
//     node pipeline/validate_browser.mjs path/to/index.html
//
// The page measures a visitor's own file inside their browser, with its own copy of the algorithm.
// This pulls that code out of the page and runs the same signals as pipeline/validate.py through it.
// It covers what that page reports: integrated loudness (EBU Tech 3341 cases 1 to 5) and loudness
// range (EBU Tech 3342 cases 1 to 4). The page does not report true peak.
import fs from 'node:fs';

const file = process.argv[2] || 'docs/index.html';
const html = fs.readFileSync(file, 'utf8');
const start = html.indexOf('analyze(chs, fs) {');
if (start < 0) { console.error('Could not find the analyze function in ' + file); process.exit(2); }
let i = html.indexOf('{', start), depth = 0, end = -1;
for (let k = i; k < html.length; k++) {
  if (html[k] === '{') depth++;
  else if (html[k] === '}') { depth--; if (depth === 0) { end = k; break; } }
}
const analyze = new Function('chs', 'fs', html.slice(i + 1, end));

const tone = (fs, secs, dbfs) => { const n = Math.round(secs * fs), a = Math.pow(10, dbfs / 20), x = new Float64Array(n); for (let k = 0; k < n; k++) x[k] = a * Math.sin(2 * Math.PI * 1000 * k / fs); return x; };
const join = (parts) => { const n = parts.reduce((s, p) => s + p.length, 0), out = new Float64Array(n); let o = 0; for (const p of parts) { out.set(p, o); o += p.length; } return out; };
const stereo = (m) => [m, Float64Array.from(m)];

const cases = [
  ['3341 #1', 'integrated loudness', (fs) => [[20, -23]], 'integrated', -23.0, 0.1],
  ['3341 #2', 'integrated loudness', (fs) => [[20, -33]], 'integrated', -33.0, 0.1],
  ['3341 #3', 'integrated loudness', (fs) => [[10, -36], [60, -23], [10, -36]], 'integrated', -23.0, 0.1],
  ['3341 #4', 'integrated loudness', (fs) => [[10, -72], [10, -36], [60, -23], [10, -36], [10, -72]], 'integrated', -23.0, 0.1],
  ['3341 #5', 'integrated loudness', (fs) => [[20, -26], [20.1, -20], [20, -26]], 'integrated', -23.0, 0.1],
  ['3342 #1', 'loudness range', () => [[20, -20], [20, -30]], 'lra', 10, 1],
  ['3342 #2', 'loudness range', () => [[20, -20], [20, -15]], 'lra', 5, 1],
  ['3342 #3', 'loudness range', () => [[20, -40], [20, -20]], 'lra', 20, 1],
  ['3342 #4', 'loudness range', () => [[20, -50], [20, -35], [20, -20], [20, -35], [20, -50]], 'lra', 15, 1],
];

let failed = 0, total = 0;
console.log(`Testing the meter in ${file}\n`);
for (const rate of [44100, 48000]) {
  for (const [ref, what, segs, key, want, tol] of cases) {
    const x = stereo(join(segs(rate).map(([s, d]) => tone(rate, s, d))));
    const got = analyze(x, rate)[key], dev = got - want, ok = Math.abs(dev) <= tol + 1e-9;
    total++; if (!ok) failed++;
    console.log(`  ${ok ? 'PASS' : 'FAIL'}  ${ref.padEnd(9)} ${what.padEnd(20)} ${got.toFixed(3).padStart(8)} (want ${want.toFixed(1)}, off by ${dev >= 0 ? '+' : ''}${dev.toFixed(2)}, allowed +/-${tol})  ${rate / 1000}k`);
  }
}
console.log(`\n${total - failed} of ${total} checks passed.` + (failed ? `  ${failed} FAILED.` : ''));
process.exit(failed ? 1 : 0);
