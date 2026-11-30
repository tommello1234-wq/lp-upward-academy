// Renderiza blocos de texto (fundo transparente) com a fonte do print e devolve medidas.
// Uso: node render.mjs jobs.json  → grava cada png e imprime JSON com {id, lines, baseline, lastRight, w, h}
import { chromium } from 'playwright';
// O Chrome não entende -apple-system (cai em Times): troca por system-ui, que no Mac é a SF.
const mapaFonte = (f) => String(f).replace(/-apple-system/g, 'system-ui');
import fs from 'node:fs';
const jobs = JSON.parse(fs.readFileSync(process.argv[2], 'utf8')).map(j => ({ ...j, font: mapaFonte(j.font) }));
const b = await chromium.launch({ channel: 'chrome' });
const p = await b.newPage({ deviceScaleFactor: 1 });
await p.setContent(`<html><head><link href="https://fonts.googleapis.com/css2?family=Roboto:wght@400;500&family=Noto+Color+Emoji&display=block" rel="stylesheet">
<style>body{margin:0;background:transparent} #c{position:absolute;left:0;top:0;white-space:pre-wrap;overflow-wrap:break-word} .hl{border-radius:5px}</style></head><body><div id="c"></div></body></html>`);
await p.waitForLoadState('networkidle');
await p.evaluate(async (fams) => { for (const f of fams) await document.fonts.load(`28px ${f}`, 'aãçé🔥'); await document.fonts.ready; }, [...new Set(jobs.map(j => j.font))]);
const out = [];
for (const j of jobs) {
  const m = await p.evaluate((j) => {
    const c = document.getElementById('c');
    c.style.cssText += `;font-family:${j.font};font-size:${j.size}px;letter-spacing:${j.ls || 0}px;color:${j.color};width:${j.width}px;line-height:${j.lh}px;font-weight:${j.weight || 400};-webkit-font-smoothing:antialiased;${j.css || ''}`;
    c.innerHTML = '<span id="b0" style="display:inline-block;width:0;height:0;vertical-align:baseline"></span>' + j.html + '<span id="b1"></span>';
    const top = c.getBoundingClientRect().top;
    const baseline = document.getElementById('b0').getBoundingClientRect().bottom - top;
    const rr = c.getBoundingClientRect();
    const fim = document.getElementById('b1').getBoundingClientRect();
    return { lines: Math.round(rr.height / j.lh), baseline, lastRight: fim.left - rr.left - (j.ls || 0), w: Math.ceil(rr.width), h: Math.ceil(rr.height), font: getComputedStyle(c).fontFamily, ok: document.fonts.check(`${j.size}px ${j.font}`) };
  }, j);
  const el = await p.$('#c');
  await el.screenshot({ path: j.out, omitBackground: true });
  out.push({ id: j.id, ...m });
}
console.log(JSON.stringify(out));
await b.close();
