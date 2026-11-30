// Cópia do grupo C: igual ao render.mjs, mais
//  - dpr por trabalho (desenha em alta e o compose reduz: imita print reduzido);
//  - margem de 8px em volta (letras que passam da caixa não são cortadas);
//  - medidas extras: retângulo de cada linha (left/right), maxRight.
// Uso: node render-c.mjs jobs.json → grava cada png e imprime JSON
import { chromium } from 'playwright';
import fs from 'node:fs';
const mapaFonte = (f) => String(f).replace(/-apple-system/g, 'system-ui');
const jobs = JSON.parse(fs.readFileSync(process.argv[2], 'utf8')).map(j => ({ ...j, font: mapaFonte(j.font) }));
const M = 8;
const b = await chromium.launch({ channel: 'chrome' });
const pages = {};
async function pagina(dpr) {
  if (pages[dpr]) return pages[dpr];
  const p = await b.newPage({ deviceScaleFactor: dpr, viewport: { width: 1800, height: 1400 } });
  await p.setContent(`<html><head><link href="https://fonts.googleapis.com/css2?family=Roboto:wght@400;500&display=block" rel="stylesheet">
<style>html,body{margin:0;background:transparent} #c{position:absolute;left:${M}px;top:${M}px;white-space:pre-wrap;overflow-wrap:break-word}</style></head><body><div id="c"></div></body></html>`);
  await p.waitForLoadState('networkidle');
  await p.evaluate(async (fams) => { for (const f of fams) await document.fonts.load(`28px ${f}`, 'aãçé'); await document.fonts.ready; }, [...new Set(jobs.map(j => j.font))]);
  pages[dpr] = p; return p;
}
const out = [];
for (const j of jobs) {
  const dpr = j.dpr || 1;
  const p = await pagina(dpr);
  const m = await p.evaluate((j) => {
    const c = document.getElementById('c');
    c.removeAttribute('style');
    c.style.cssText = `font-family:${j.font};font-size:${j.size}px;letter-spacing:${j.ls || 0}px;color:${j.color};width:${j.width}px;line-height:${j.lh}px;font-weight:${j.weight || 400};-webkit-font-smoothing:antialiased;${j.css || ''}`;
    c.innerHTML = '<span id="b0" style="display:inline-block;width:0;height:0;vertical-align:baseline"></span>' + j.html + '<span id="b1"></span>';
    const rr = c.getBoundingClientRect();
    const baseline = document.getElementById('b0').getBoundingClientRect().bottom - rr.top;
    const fim = document.getElementById('b1').getBoundingClientRect();
    const rg = document.createRange(); rg.selectNodeContents(c);
    const linhas = {};
    for (const r of rg.getClientRects()) {
      if (r.width < 0.5) continue;
      const k = Math.round((r.top - rr.top + r.height / 2) / j.lh);
      const L = linhas[k] || (linhas[k] = { l: 1e9, r: -1e9 });
      L.l = Math.min(L.l, r.left - rr.left); L.r = Math.max(L.r, r.right - rr.left);
    }
    const ls = Object.keys(linhas).sort((a, b) => a - b).map(k => linhas[k]);
    return { lines: Math.round(rr.height / j.lh), baseline, lastRight: fim.left - rr.left - (j.ls || 0), maxRight: Math.max(...ls.map(l => l.r)) - (j.ls || 0),
      linhas: ls, w: Math.ceil(rr.width), h: Math.ceil(rr.height), font: getComputedStyle(c).fontFamily, ok: document.fonts.check(`${j.size}px ${j.font}`) };
  }, j);
  await p.screenshot({ path: j.out, omitBackground: true, clip: { x: 0, y: 0, width: Math.ceil(j.width + 2 * M), height: Math.ceil(m.h + 2 * M) } });
  out.push({ id: j.id, margem: M, dpr, ...m });
}
console.log(JSON.stringify(out));
await b.close();
