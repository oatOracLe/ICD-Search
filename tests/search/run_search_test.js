#!/usr/bin/env node
// Search-quality regression test: runs tests/search/queries.json through the app's own search
// (window.ICDAPP) in headless Chromium and compares ranks with tests/search/baseline.json.
// Usage: node tests/search/run_search_test.js [--update]     (env WEB_DIR overrides the web root)
const http = require('http');
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');

const UPDATE = process.argv.includes('--update');
const WEB = path.resolve(process.env.WEB_DIR || path.join(__dirname, '..', '..', 'web'));
const Q = JSON.parse(fs.readFileSync(path.join(__dirname, 'queries.json'), 'utf8'));
const BASE_FILE = path.join(__dirname, 'baseline.json');
const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.json': 'application/json',
  '.css': 'text/css', '.svg': 'image/svg+xml', '.png': 'image/png', '.webmanifest': 'application/manifest+json',
  '.txt': 'text/plain; charset=utf-8', '.wasm': 'application/wasm' };
const key = (t) => t.sys + '|' + t.q;

function serve() {
  return new Promise((resolve) => {
    const srv = http.createServer((req, res) => {
      let p = decodeURIComponent(req.url.split('?')[0]);
      if (p.endsWith('/')) p += 'index.html';
      const f = path.join(WEB, path.normalize(p));
      if (!f.startsWith(WEB) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { res.writeHead(404); return res.end(); }
      res.writeHead(200, { 'Content-Type': MIME[path.extname(f)] || 'application/octet-stream' });
      fs.createReadStream(f).pipe(res);
    });
    srv.listen(0, '127.0.0.1', () => resolve(srv));
  });
}

(async () => {
  const t0 = Date.now();
  const keys = new Set();
  for (const t of Q) { if (keys.has(key(t))) { console.error('duplicate query ' + key(t)); process.exit(2); } keys.add(key(t)); }
  const srv = await serve();
  const browser = await chromium.launch();
  let rows;
  try {
    const ctx = await browser.newContext({ serviceWorkers: 'block', viewport: { width: 1280, height: 900 } });
    const p = await ctx.newPage();
    await p.goto('http://127.0.0.1:' + srv.address().port + '/index.html');
    await p.waitForFunction(() => window.ICDAPP && ICDAPP.S.ready && ICDAPP.base().kw10 && ICDAPP.base().kw9, null, { timeout: 60000 });
    rows = [];
    for (const t of Q) {
      const rank = await p.evaluate((t) => {
        const S = ICDAPP.S;
        S.view = 'search'; S.sys = t.sys; S.q = t.q; S.abbrPick = {}; S.pane = 'list';
        ICDAPP.renderAll();
        const codes = [...document.querySelectorAll('#list button.res')].map((e) => e.getAttribute('data-code'));
        const match = (c) => t.ok.some((o) => (o.endsWith('*') ? c.indexOf(o.slice(0, -1)) === 0 : c === o));
        const i = codes.findIndex(match);
        return i === -1 ? null : i + 1;
      }, t);
      rows.push({ t, rank });
    }
  } finally {
    await browser.close();
    srv.close();
  }

  // table
  const cats = {};
  for (const { t, rank } of rows) {
    const c = cats[t.cat] || (cats[t.cat] = { n: 0, top1: 0, top5: 0 });
    c.n++; if (rank === 1) c.top1++; if (rank !== null && rank <= 5) c.top5++;
  }
  const tot = { n: 0, top1: 0, top5: 0 };
  console.log('category   n  top1  top5');
  for (const c of Object.keys(cats).sort()) {
    const v = cats[c]; tot.n += v.n; tot.top1 += v.top1; tot.top5 += v.top5;
    console.log(c.padEnd(8) + String(v.n).padStart(4) + String(v.top1).padStart(6) + String(v.top5).padStart(6));
  }
  console.log('TOTAL'.padEnd(8) + String(tot.n).padStart(4) + String(tot.top1).padStart(6) + String(tot.top5).padStart(6));
  console.log('\nper-query rank (- = not found):');
  console.log(rows.map(({ t, rank }) => `${t.cat}:${t.sys}:${t.q}=${rank === null ? '-' : rank}`).join('\n'));

  const current = {};
  for (const { t, rank } of rows) current[key(t)] = rank;

  if (UPDATE) {
    fs.writeFileSync(BASE_FILE, JSON.stringify(current, null, 1) + '\n');
    console.log('\nbaseline updated: ' + BASE_FILE);
    return;
  }
  if (!fs.existsSync(BASE_FILE)) { console.error('\nno baseline.json; run with --update'); process.exit(2); }
  const base = JSON.parse(fs.readFileSync(BASE_FILE, 'utf8'));
  const worse = [], better = [];
  const r = (x) => (x === null || x === undefined ? 'missing' : x);
  for (const k of Object.keys(current)) {
    if (!(k in base)) { console.log('note: new query not in baseline: ' + k); continue; }
    const b = base[k], c = current[k];
    if (b === c) continue;
    if (c === null || (b !== null && c > b)) worse.push(`${k}: ${r(b)} -> ${r(c)}`);
    else better.push(`${k}: ${r(b)} -> ${r(c)}`);
  }
  for (const k of Object.keys(base)) if (!(k in current)) console.log('note: baseline query no longer in set: ' + k);
  console.log(`\n${((Date.now() - t0) / 1000).toFixed(1)} s`);
  if (better.length) console.log('IMPROVED (consider --update):\n  ' + better.join('\n  '));
  if (worse.length) { console.error('REGRESSION:\n  ' + worse.join('\n  ')); process.exit(1); }
  console.log('OK: no query got worse than baseline');
})().catch((e) => { console.error(e); process.exit(2); });
