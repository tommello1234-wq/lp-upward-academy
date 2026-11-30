// Cópia do grupo B: igual à ferramenta/render.mjs, mais a família 'SFV' (SF do sistema, /System/Library/Fonts/SFNS.ttf,
// variável, servida pelo Playwright), para poder fixar o tamanho óptico ('opsz') como no iPhone.
// Uso: node render.mjs jobs.json  → grava cada png e imprime JSON com {id, lines, baseline, lastRight, w, h}
import { chromium } from 'playwright';
import fs from 'node:fs';
const jobs = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const b = await chromium.launch({ channel: 'chrome' });
const p = await b.newPage({ deviceScaleFactor: 1 });
const html = `<html><head><link href="https://fonts.googleapis.com/css2?family=Roboto:wght@400;500&family=Noto+Color+Emoji&display=block" rel="stylesheet">
<style>@font-face{font-family:'SFV';src:url(/SFNS.ttf) format('truetype');font-weight:1 1000;font-display:block}
body{margin:0;background:transparent} #c{position:absolute;left:0;top:0;white-space:pre-wrap;overflow-wrap:break-word} .hl{border-radius:5px}</style></head><body><div id="c"></div></body></html>`;
await p.route('http://fonte.local/**', (r) => {
  const u = r.request().url();
  if (u.endsWith('/SFNS.ttf')) return r.fulfill({ body: fs.readFileSync('/System/Library/Fonts/SFNS.ttf'), contentType: 'font/ttf' });
  return r.fulfill({ body: html, contentType: 'text/html' });
});
await p.goto('http://fonte.local/');
await p.waitForLoadState('networkidle');
await p.evaluate(async (fams) => { for (const f of fams) await document.fonts.load(`28px ${f}`, 'aãçé🔥'); await document.fonts.ready; }, [...new Set(jobs.map(j => j.font))]);
const out = [];
for (const j of jobs) {
  const m = await p.evaluate((j) => {
    const c = document.getElementById('c');
    c.style.cssText = `font-family:${j.font};font-size:${j.size}px;letter-spacing:${j.ls || 0}px;color:${j.color};width:${j.width}px;line-height:${j.lh}px;font-weight:${j.weight || 400};-webkit-font-smoothing:antialiased;${j.css || ''}`;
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
