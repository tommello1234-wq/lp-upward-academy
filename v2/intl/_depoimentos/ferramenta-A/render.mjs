// Grupo A: renderiza blocos de texto (fundo transparente) e devolve medidas.
// Diferenças da ferramenta original:
//  - deviceScaleFactor (job.dsf, padrão 1): renderiza em alta e o compose reduz, como o print do iPhone;
//  - posição subpixel: job.x e job.base1 (floats) viram preenchimento, e a colagem é em pixel inteiro (pasteX, pasteY);
//  - imagens embutidas (<img data-k=...>): ficam invisíveis no render e o compose cola os pixels do print original.
// Uso: node render.mjs jobs.json
import { chromium } from 'playwright';
import fs from 'node:fs';
const mapaFonte = (f) => String(f).replace(/-apple-system/g, 'system-ui');
const jobs = JSON.parse(fs.readFileSync(process.argv[2], 'utf8')).map(j => ({ ...j, font: mapaFonte(j.font) }));
const b = await chromium.launch({ channel: 'chrome' });
const porDsf = {};
for (const j of jobs) (porDsf[j.dsf || 1] ||= []).push(j);
const out = [];
for (const [dsf, lista] of Object.entries(porDsf)) {
  const p = await b.newPage({ deviceScaleFactor: Number(dsf) });
  await p.setContent(`<html><head><link href="https://fonts.googleapis.com/css2?family=Roboto:wght@400;500&family=Noto+Color+Emoji&display=block" rel="stylesheet">
<style>body{margin:0;background:transparent} #c{position:absolute;left:0;top:0;white-space:pre-wrap;overflow-wrap:break-word;box-sizing:content-box} #c img{visibility:hidden}</style></head><body><div id="c"></div></body></html>`);
  await p.waitForLoadState('networkidle');
  await p.evaluate(async (fams) => { for (const f of fams) { await document.fonts.load(`28px ${f}`, 'aãçé🔥'); await document.fonts.load(`500 28px ${f}`, 'aãçé'); } await document.fonts.ready; }, [...new Set(lista.map(j => j.font))]);
  for (const j of lista) {
    const m = await p.evaluate(async (j) => {
      const c = document.getElementById('c');
      c.removeAttribute('style');
      c.style.cssText = `font-family:${j.font};font-size:${j.size}px;letter-spacing:${j.ls || 0}px;color:${j.color};width:${j.width}px;line-height:${j.lh}px;font-weight:${j.weight || 400};-webkit-font-smoothing:antialiased;padding:0;${j.css || ''}`;
      c.innerHTML = '<span id="b0" style="display:inline-block;width:0;height:0;vertical-align:baseline"></span>' + j.html + '<span id="b1"></span>';
      for (const im of c.querySelectorAll('img')) { if (!im.complete) await new Promise(r => { im.onload = r; im.onerror = r; }); }
      const B0 = document.getElementById('b0').getBoundingClientRect().bottom - c.getBoundingClientRect().top;
      const x = j.x ?? 0, base1 = j.base1 ?? B0 + 4;
      const pasteX = Math.floor(x) - 4, padL = x - pasteX;
      const pasteY = Math.floor(base1 - B0) - 4, padT = base1 - pasteY - B0;
      c.style.paddingLeft = padL + 'px'; c.style.paddingTop = padT + 'px';
      const r0 = c.getBoundingClientRect();
      const H = Math.ceil(r0.height) + 4, W = Math.ceil(padL + j.width) + 6;
      c.style.height = (H - padT) + 'px'; c.style.paddingRight = (W - padL - j.width) + 'px';
      const rr = c.getBoundingClientRect();
      const baseline = document.getElementById('b0').getBoundingClientRect().bottom - rr.top;
      const fim = document.getElementById('b1').getBoundingClientRect();
      // linhas: pelas linhas de base distintas dos pedaços de texto
      const rg = document.createRange(); rg.selectNodeContents(c);
      const tops = new Set([...rg.getClientRects()].filter(q => q.width > 0.5).map(q => Math.round(q.top)));
      const lines = Math.round((fim.bottom - document.getElementById('b0').getBoundingClientRect().bottom) / j.lh) + 1;
      const imgs = [...c.querySelectorAll('img')].map(im => { const q = im.getBoundingClientRect(); return { k: im.dataset.k, x: q.left - rr.left, y: q.top - rr.top, w: q.width, h: q.height }; });
      return { lines, baseline, lastRight: fim.left - rr.left - padL - (j.ls || 0), w: W, h: H, pasteX, pasteY, imgs, font: getComputedStyle(c).fontFamily, ok: document.fonts.check(`${j.size}px ${j.font}`) };
    }, j);
    const el = await p.$('#c');
    await el.screenshot({ path: j.out, omitBackground: true });
    out.push({ id: j.id, dsf: Number(dsf), ...m });
  }
  await p.close();
}
console.log(JSON.stringify(out));
await b.close();
