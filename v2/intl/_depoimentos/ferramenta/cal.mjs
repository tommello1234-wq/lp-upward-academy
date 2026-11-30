// mede a largura (sem espaçamento) de um texto já com a fonte carregada
import { chromium } from 'playwright';
// O Chrome não entende -apple-system (cai em Times): troca por system-ui, que no Mac é a SF.
const mapaFonte = (f) => String(f).replace(/-apple-system/g, 'system-ui');
const [texto, familia0, tam] = process.argv.slice(2); const familia = mapaFonte(familia0);
const b = await chromium.launch({ channel: 'chrome' }); const p = await b.newPage();
await p.setContent(`<link href="https://fonts.googleapis.com/css2?family=Roboto:wght@400;500&display=block" rel="stylesheet"><body></body>`);
await p.waitForLoadState('networkidle');
const w = await p.evaluate(async ([texto, familia, tam]) => { await document.fonts.load(`${tam}px ${familia}`); const s = document.createElement('span'); s.style.cssText = `font-family:${familia};font-size:${tam}px;white-space:nowrap`; s.textContent = texto; document.body.appendChild(s); return [s.getBoundingClientRect().width, document.fonts.check(`${tam}px ${familia}`)]; }, [texto, familia, tam]);
console.log(w); await b.close();
