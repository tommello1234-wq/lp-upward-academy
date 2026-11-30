"""Grupo A: geometria do balão (canto direito arredondado) e papel de parede sintético."""
import numpy as np, cv2

def alpha_cap(x0, y0, x1, y1, yt, yb, xr, R, ss=8):
    """Cobertura (0..1) do balão {yt<=y<=yb, x<=xr, cantos direitos de raio R} na janela [x0,x1)x[y0,y1)."""
    R = min(R, (yb - yt) / 2)
    o = (np.arange(ss) + 0.5) / ss
    xs = (np.arange(x0, x1)[:, None] + o[None, :]).ravel()
    ys = (np.arange(y0, y1)[:, None] + o[None, :]).ravel()
    X, Y = np.meshgrid(xs, ys)
    cy = np.clip(Y, yt + R, yb - R)
    dentro = (Y >= yt) & (Y <= yb) & ((X <= xr - R) | ((X - (xr - R)) ** 2 + (Y - cy) ** 2 <= R * R))
    return dentro.reshape(y1 - y0, ss, x1 - x0, ss).mean(axis=(1, 3))

def fit_cap(L, C, Wd, yt, yb, xr0, x0, x1, Rs, dxs):
    """Ajusta xr e R comparando com a cobertura observada (robusto a desenhos do fundo)."""
    y0, y1 = int(np.floor(yt)) - 2, int(np.ceil(yb)) + 2
    obs = np.clip((L[y0:y1, x0:x1] - Wd) / (C - Wd), 0, 1.2)
    best = None
    for R in Rs:
        for d in dxs:
            a = alpha_cap(x0, y0, x1, y1, yt, yb, xr0 + d, R)
            err = np.abs(a - obs); e = np.median(err[(a > 0.02) & (a < 0.98)]) if ((a > 0.02) & (a < 0.98)).any() else 9
            e2 = np.mean(np.minimum(err, 0.3))
            if best is None or e2 < best[0]: best = (e2, R, xr0 + d, e)
    return best

def mascara_parede(L, C, extra_bloqueio=(), dil=15):
    """Pixels que são só papel de parede (nem balão, nem texto, nem imagem)."""
    bub = (np.abs(L - C) < 5).astype(np.uint8)
    bub = cv2.morphologyEx(bub, cv2.MORPH_OPEN, np.ones((9, 9), np.uint8))
    claro = (L > 70).astype(np.uint8)
    ruim = cv2.dilate(np.maximum(bub, claro), np.ones((dil, dil), np.uint8))
    m = ruim == 0
    for (a, b, c, d) in extra_bloqueio: m[b:d, a:c] = False
    return m

def sintetiza(img, alvo, fontes, anel=10, feather=4, conhecido=None):
    """Preenche alvo (máscara bool) com papel de parede copiado de outro lugar, escolhendo o pedaço
    cuja borda (anel) mais combina com o que está em volta. fontes: lista de (imagem RGB float, máscara de parede).
    img: RGB float (H,W,3), alterada no lugar. Pixels do anel que não são parede devem estar fora de 'conhecido'."""
    ys, xs = np.where(alvo)
    y0, y1, x0, x1 = ys.min() - anel, ys.max() + anel + 1, xs.min() - anel, xs.max() + anel + 1
    H, W = img.shape[:2]
    y0c, x0c = max(0, y0), max(0, x0); y1c, x1c = min(H, y1), min(W, x1)
    patch_alvo = alvo[y0c:y1c, x0c:x1c]
    dist = cv2.distanceTransform((~patch_alvo).astype(np.uint8), cv2.DIST_L2, 3)
    ok_viz = conhecido[y0c:y1c, x0c:x1c] if conhecido is not None else np.ones_like(patch_alvo)
    conhecido = (~patch_alvo) & (dist <= anel) & ok_viz
    tpl = img[y0c:y1c, x0c:x1c].astype(np.float32)
    msk = np.repeat(conhecido[:, :, None], 3, axis=2).astype(np.float32)
    ph, pw = tpl.shape[:2]
    melhor = None
    for fi, (src, sm) in enumerate(fontes):
        if src.shape[0] < ph or src.shape[1] < pw: continue
        r = cv2.matchTemplate(src.astype(np.float32), tpl, cv2.TM_SQDIFF, mask=msk)
        # posição válida: pedaço todo dentro da parede
        ok = cv2.erode(sm.astype(np.uint8), np.ones((ph, pw), np.uint8), anchor=(0, 0), borderType=cv2.BORDER_CONSTANT, borderValue=0)
        ok = ok[:r.shape[0], :r.shape[1]].astype(bool)
        r = np.where(ok, r, np.inf)
        if fi == 0:  # na própria imagem, não copiar de perto demais (evita repetir o vizinho)
            yy, xx = np.indices(r.shape)
            r = np.where((np.abs(yy - y0c) < ph) & (np.abs(xx - x0c) < pw), np.inf, r)
        idx = np.argmin(r); v = r.ravel()[idx]
        if np.isfinite(v) and (melhor is None or v < melhor[0]):
            yy, xx = np.unravel_index(idx, r.shape); melhor = (v, fi, yy, xx)
    if melhor is None: raise SystemExit('sem fonte de papel de parede')
    v, fi, yy, xx = melhor
    src = fontes[fi][0][yy:yy + ph, xx:xx + pw].astype(np.float32)
    dif = (tpl - src)[conhecido]
    if len(dif): src = src + np.median(dif, axis=0)[None, None, :]
    # mistura: dentro do alvo = fonte; no anel, transição suave
    w = np.clip(1 - dist / feather, 0, 1); w[~(patch_alvo | ok_viz)] = 0; w[patch_alvo] = 1
    w = w[:, :, None]
    img[y0c:y1c, x0c:x1c] = w * src + (1 - w) * img[y0c:y1c, x0c:x1c]
    return {'erro_medio': float(np.sqrt(v / max(1, conhecido.sum() * 3))), 'fonte': fi, 'pos': (int(xx), int(yy))}
