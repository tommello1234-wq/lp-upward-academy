/* intl/es (27/11/2026): cópia de core/offer.js com a oferta em dólar e o checkout da Hotmart */
/* core/offer.js — OFFER (fonte única dos valores; o offer-lock do build lê o JSON entre os marcadores),
   formatação pt-BR, repasse de parâmetros (desligado) e o estado offerSeen/offerRevealed (§5.6, §6.6). */
const WDF = window.WDF, core = WDF.core, d = document;

const OFFER = /*OFFER*/{
  "checkoutUrl": "https://pay.hotmart.com/R108605886E?checkoutMode=10",
  "currency": "USD",
  "currencySymbol": "US$ ",
  "installments": null,
  "cash": {
    "value": 27
  },
  "anchor": 198,
  "from": null,
  "items": [
    {
      "key": "item-0",
      "label": "Archive-01 // Core",
      "title": "El Método Completo",
      "value": 97
    },
    {
      "key": "item-1",
      "label": "Archive-02 // Bono Exclusivo",
      "title": "Biblioteca de Assets",
      "value": 27
    },
    {
      "key": "item-2",
      "label": "Archive-03 // Bono Exclusivo",
      "title": "Plantillas Design System",
      "value": 47
    },
    {
      "key": "item-3",
      "label": "Archive-04 // Clase Extra",
      "title": "Mis Principales Skills",
      "value": 27
    }
  ],
  "bonus": [
    {
      "key": "bonus-0",
      "title": "BIBLIOTECA PREMIUM DE ASSETS",
      "value": 27
    },
    {
      "key": "bonus-1",
      "title": "DESIGN SYSTEM: LA PLANTILLA MAESTRA",
      "value": 47
    },
    {
      "key": "bonus-2",
      "title": "ACCESO A MIS PRINCIPALES SKILLS",
      "value": 27
    }
  ],
  "whatsapp": null,
  "forwardParams": true,
  "lpCheckoutEvent": "CliqueCheckout"
}/*/OFFER*/;

function deepFreeze(o) { Object.values(o).forEach((v) => { if (v && typeof v === 'object') deepFreeze(v); }); return Object.freeze(o); }
deepFreeze(OFFER);

/* formatação pt-BR sem Intl (sem NBSP, idêntica ao HTML): 2088 → '2.088'; 61.74 → '61,74' */
function num(n, dec = 0) {
  const neg = n < 0; const fixed = Math.abs(+n).toFixed(dec);
  const [int, frac] = fixed.split('.');
  const s = int.replace(/\B(?=(\d{3})+(?!\d))/g, '.') + (dec ? ',' + frac : '');   // es: 1.000 · 27,00
  return neg ? '-' + s : s;
}
const brl = (n, dec = 0) => OFFER.currencySymbol + num(n, dec);   // intl: em dólar
const fmt = Object.freeze({ brl, num });

/* valor esperado de cada [data-offer="k"] (mesma regra do offer-lock do build) */
function offerText(k) {
  let m;
  if ((m = /^item-(\d+)$/.exec(k)) && OFFER.items[+m[1]]) return brl(OFFER.items[+m[1]].value, 0);
  if ((m = /^bonus-(\d+)$/.exec(k)) && OFFER.bonus[+m[1]]) return brl(OFFER.bonus[+m[1]].value, 0);
  if (k === 'anchor') return brl(OFFER.anchor, 0);
  if (k === 'installment') return OFFER.installments ? num(OFFER.installments.value, 2) : null;
  if (k === 'cash') return num(OFFER.cash.value, 2);
  if (k === 'from') return OFFER.from ? brl(OFFER.from, 2) : null;                                   // âncora do card, igual ao checkout: R$ 997,00
  if (k === 'price') return num(OFFER.cash.value, OFFER.cash.value % 1 ? 2 : 0);   // preço à vista em destaque: 97
  return null;
}

/* soma honesta (assert no boot) */
const sum = OFFER.items.reduce((a, it) => a + it.value, 0);
if (sum !== OFFER.anchor) console.error('[WDF] OFFER: soma dos itens (' + sum + ') ≠ anchor (' + OFFER.anchor + ')');

/* repasse de parâmetros ao checkout — função pura (WDF.debug.forward); só é APLICADA com OFFER.forwardParams */
const FWD = ['utm_source', 'utm_medium', 'utm_campaign', 'utm_content', 'utm_term', 'fbclid', 'src', 'sck'];
function forward(search) {
  // 29/11: o link da Hotmart já tem "?checkoutMode=10" (abre o checkout com o bump); por isso new URL + set, nunca + '?'
  let q, u; try { q = new URLSearchParams(search || ''); u = new URL(OFFER.checkoutUrl); } catch (e) { return OFFER.checkoutUrl; }
  const vistos = new Set();
  q.forEach((v, k) => {
    if (!FWD.includes(k) || vistos.has(k) || !v) return;
    if (v.length <= (k === 'fbclid' ? 500 : 200)) { u.searchParams.set(k, v); vistos.add(k); }
  });
  return u.toString();
}

WDF.offer = OFFER;
WDF.fmt = fmt;
core.forward = forward;

/* intl (27/11/2026, pedido do dono via Tráfego): no clique para o checkout da Hotmart, leva a origem do anúncio.
   Repassa utm_*, fbclid, src e sck da URL (forward) e, se não vierem, monta src = utm_content (o criativo) e
   sck = utm_campaign + "__" + utm_term (lote e conjunto), que a Hotmart devolve no webhook (purchase.origin).
   Sem UTM na URL, o link fica como está. Não toca no Pixel. */
function hotmartUrl(href) {
  let u, q;
  try { u = new URL(forward(window.location.search)); q = new URLSearchParams(window.location.search); } catch (e) { return href; }
  // sem UTM na URL desta visita (ex.: o anúncio em inglês não manda src/sck), vale a 1ª origem guardada pelo track.js
  let acq = {};
  try { acq = JSON.parse(window.localStorage.getItem('upw_acquisition_v1') || '{}') || {}; } catch (_) { /* sem storage */ }
  const utm = (k) => q.get(k) || acq[k] || '';
  const limpa = (s) => String(s).replace(/[^A-Za-z0-9_-]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 200);
  if (!u.searchParams.get('src') && utm('utm_content')) u.searchParams.set('src', limpa(utm('utm_content')));
  if (!u.searchParams.get('sck') && utm('utm_campaign')) u.searchParams.set('sck', limpa(utm('utm_campaign') + (utm('utm_term') ? '__' + utm('utm_term') : '')));
  return u.toString();
}
const ehHotmart = (a) => { try { return /(^|\.)hotmart\.com$/.test(new URL(a.href).hostname); } catch (_) { return false; } };
d.addEventListener('click', (e) => {
  const a = e.target && e.target.closest && e.target.closest('a[data-checkout]');
  if (!a || !ehHotmart(a)) return;
  a.href = hotmartUrl(a.href);
}, true);
/* xcod (29/11, pedido do dono via Tráfego): a Hotmart ignora o client_reference_id e devolve só o xcod na venda
   (purchase.origin.xcod). Na fase de bolha, depois do track.js (captura) pôr o client_reference_id=j_<uuid>, o mesmo
   código vai também em xcod, e o lead tracker liga venda → visita → anúncio. Não toca no Pixel nem no track.js. */
d.addEventListener('click', (e) => {
  try {
    const a = e.target && e.target.closest && e.target.closest('a[data-checkout]');
    if (!a || !ehHotmart(a)) return;
    const u = new URL(a.href), j = u.searchParams.get('client_reference_id') || '';
    if (/^j_[0-9a-f-]{36}$/.test(j)) { u.searchParams.set('xcod', j); a.href = u.toString(); }
  } catch (_) { /* nunca impede o checkout */ }
});
core.hotmartUrl = hotmartUrl;
core.offerText = offerText;
core.offerSum = sum;

/* offerSeen: bloco de preço ≥50% visível UMA vez (§5.6). offerRevealed: emitido pela seção da oferta. */
function markSeen() {
  if (WDF.state.offerSeen) return;
  WDF.state.offerSeen = true;
  core.store.set('session', 'wdf-seen', '1');
  WDF.bus.emit('offer:seen');
}
WDF.bus.on('offer:revealed', () => { WDF.state.offerRevealed = true; });
WDF.layer('offer', {
  setup(lc) {
    const price = d.querySelector('#preco [data-offer-block="price"]');
    if (!price || WDF.state.offerSeen || !('IntersectionObserver' in window)) return;
    const io = new IntersectionObserver((es) => {
      if (es.some((e) => e.isIntersecting && e.intersectionRatio >= .5)) { io.disconnect(); markSeen(); }
    }, { threshold: [0, .5, 1] });
    io.observe(price);
    return () => io.disconnect();
  },
});
