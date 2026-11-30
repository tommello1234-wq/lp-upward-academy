// mede larguras de linhas (sem quebra) com a SF calibrada. uso: node wrapw.mjs size ls css "linha1|linha1 prox" ...
import { chromium } from 'playwright';
const [size, ls, css, ...ts] = process.argv.slice(2);
const b = await chromium.launch({ channel: 'chrome' }); const p = await b.newPage();
await p.setContent('<body></body>');
const r = await p.evaluate(async ([size, ls, css, ts]) => {
  await document.fonts.load(`${size}px system-ui`);
  return ts.map(t => { const s = document.createElement('span'); s.style.cssText = `font-family:system-ui;font-size:${size}px;letter-spacing:${ls}px;white-space:pre;${css}`; s.textContent = t; document.body.appendChild(s); const w = s.getBoundingClientRect().width - Number(ls); s.remove(); return [t, Math.round(w * 10) / 10]; });
}, [size, ls, css, ts]);
for (const [t, w] of r) console.log(w, t);
await b.close();
