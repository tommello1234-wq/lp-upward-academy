"""Grupo A: troca o texto de um print de conversa mantendo o resto (balão, fundo, hora, reações).
Uso: python3 compose.py spec.json <idioma> <saida.png> [--dx-teste N]
Base: ferramenta/compose.py. Acréscimos desta cópia:
  - x, base1 e pitch aceitam frações (render em alta resolução, "dsf", e redução);
  - "imgs": {"nome": {"rect":[x0,y0,x1,y1], "base": y, "ml":0, "mr":0}} + "[[nome]]" no texto = pixels do print
    original colados no lugar (emoji no meio da frase, menção @, etc.);
  - "hb" no bloco: balão de uma linha que encolhe/estica na horizontal junto com o texto
    {"yt","yb","xr","R","C","Wd","time":[x0,y0,x1,y1]}; quando encolhe, o papel de parede é refeito com
    pedaços de parede de verdade (bolha.sintetiza);
  - "blur" com alfa pré-multiplicado.
Blocos são processados de baixo para cima, para as coordenadas de cima continuarem valendo."""
import json, subprocess, sys, os, base64, io, glob
import numpy as np
from PIL import Image, ImageFilter
import statistics as st
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bolha

spec = json.load(open(sys.argv[1])); lang = sys.argv[2]; saida = sys.argv[3]
dx_teste = float(sys.argv[sys.argv.index('--dx-teste') + 1]) if '--dx-teste' in sys.argv else None
base = os.path.dirname(os.path.abspath(sys.argv[1]))
im = Image.open(os.path.join(base, spec['src'])).convert('RGB')
orig = im.copy()
tmp = os.path.join(base, '_tmp', os.path.splitext(os.path.basename(sys.argv[1]))[0] + '-' + lang); os.makedirs(tmp, exist_ok=True)
DSF = spec.get('dsf', 3)
REDUZ = {'lanczos': Image.LANCZOS, 'box': Image.BOX, 'bicubic': Image.BICUBIC, 'hamming': Image.HAMMING}[spec.get('reducao', 'lanczos')]

def data_uri(img):
    b = io.BytesIO(); img.save(b, 'PNG'); return 'data:image/png;base64,' + base64.b64encode(b.getvalue()).decode()

def montar_html(txt):
    for k, v in spec.get('estilos', {}).items(): txt = txt.replace(f'<{k}>', f'<span style="{v}">').replace(f'</{k}>', '</span>')
    for k, d in spec.get('imgs', {}).items():
        x0, y0, x1, y1 = d['rect']; w, h = x1 - x0, y1 - y0
        tag = (f'<img data-k="{k}" src="{data_uri(orig.crop((x0, y0, x1, y1)))}" style="width:{w}px;height:{h}px;vertical-align:baseline;'
               f'margin:{-(h - 1)}px {d.get("mr", 0)}px 0 {d.get("ml", 0)}px;position:relative;top:{y1 - d["base"]}px">')
        txt = txt.replace(f'[[{k}]]', tag)
    return txt

jobs = []
for b in spec['blocks']:
    comum = {'font': b['font'], 'size': b['size'], 'ls': b.get('ls', 0), 'color': b['color'], 'width': b['width'], 'lh': b['pitch'],
             'weight': b.get('weight', 400), 'css': b.get('css', ''), 'x': b['x'], 'base1': b['base1'], 'dsf': DSF}
    jobs.append({'id': b['id'], 'out': os.path.join(tmp, f"{b['id']}-{lang}.png"), 'html': montar_html(b['text'][lang]), **comum})
    if b.get('hb') and lang != 'pt':
        jobs.append({'id': b['id'] + '_pt', 'out': os.path.join(tmp, f"{b['id']}-pt-ref.png"), 'html': montar_html(b['text']['pt']), **comum})
json.dump(jobs, open(os.path.join(tmp, 'jobs.json'), 'w'))
r = subprocess.run(['node', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'render.mjs'), os.path.join(tmp, 'jobs.json')], capture_output=True, text=True, cwd=os.path.dirname(os.path.abspath(__file__)))
if r.returncode: print(r.stderr); sys.exit(1)
med = {m['id']: m for m in json.loads(r.stdout)}

def cor_media(img, rect, aprox):
    px = img.load(); x0, y0, x1, y1 = rect; cs = []
    for y in range(y0, y1, 2):
        for x in range(x0, x1, 2):
            c = px[x, y]
            if sum(abs(c[i] - aprox[i]) for i in range(3)) < 24: cs.append(c)
    return tuple(int(st.median([c[i] for c in cs])) for i in range(3)) if cs else tuple(aprox)

def camada_texto(b, m):
    t = Image.open(os.path.join(tmp, f"{b['id']}-{lang}.png")).convert('RGBA')
    if m['dsf'] != 1: t = t.resize((m['w'], m['h']), REDUZ)
    if b.get('blur'):  # desfoque com alfa pré-multiplicado (não escurece a borda)
        a = np.asarray(t).astype(np.float32) / 255; al = a[..., 3:4]
        pm = Image.fromarray((np.concatenate([a[..., :3] * al, al], axis=2) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(b['blur']))
        q = np.asarray(pm).astype(np.float32) / 255; al2 = q[..., 3:4]
        rgb = np.where(al2 > 1e-4, q[..., :3] / np.maximum(al2, 1e-4), 0)
        t = Image.fromarray((np.clip(np.concatenate([rgb, al2], axis=2), 0, 1) * 255 + 0.5).astype(np.uint8))
    return t

def fontes_parede(C):
    """Imagens de onde copiar papel de parede: a própria (índice 0, refeita na hora) e as de "fontes_parede".
    Cada fonte pode ser "arquivo" ou {"src": arquivo, "bloqueio": [[x0,y0,x1,y1], ...]} (vídeos, fotos)."""
    if not hasattr(fontes_parede, 'cache'):
        lst = [None]
        for f in spec.get('fontes_parede', []):
            f = f if isinstance(f, dict) else {'src': f}
            a = np.asarray(Image.open(os.path.join(base, f['src'])).convert('RGB')).astype(np.float32)
            lst.append((a, bolha.mascara_parede(a.mean(axis=2), C[0] if isinstance(C, list) else C, extra_bloqueio=f.get('bloqueio', []))))
        fontes_parede.cache = lst
    return fontes_parede.cache

def aplica_hb(img, hb, dx):
    """Move a ponta direita do balão (e a hora) dx px; refaz o canto e, onde o balão saiu, o papel de parede."""
    import cv2
    A = np.asarray(img).astype(np.float32).copy()
    C = np.array(hb['C'], np.float32); Cm = float(C.mean())
    yt, yb, xr, R = hb['yt'], hb['yb'], hb['xr'], hb['R']
    tx0, ty0, tx1, ty1 = hb['time']
    hora = A[ty0:ty1, tx0:tx1].copy()
    A[ty0:ty1, tx0:tx1] = C
    y0, y1 = int(np.floor(yt)) - 6, int(np.ceil(yb)) + 6
    zl = int(min(xr, xr + dx) - R - 6); zr = int(max(xr, xr + dx) + 6)
    sg = hb.get('suave', 0.35)
    def al(x_):
        a = bolha.alpha_cap(zl, y0, zr, y1, yt, yb, x_, R)
        return cv2.GaussianBlur(a.astype(np.float32), (0, 0), sg) if sg else a
    a_old, a_new = al(xr), al(xr + dx)
    P = A[y0:y1, zl:zr].copy()
    mudou = (np.abs(a_new - a_old) > 0.01) & (a_old > 0.003)
    k = hb.get('margem', 2)
    alvo_z = cv2.dilate(mudou.astype(np.uint8), np.ones((2 * k + 1, 2 * k + 1), np.uint8)).astype(bool) & (a_new < 0.99)
    Bg = P.copy()
    info = None
    if alvo_z.any():
        alvo = np.zeros(A.shape[:2], bool); alvo[y0:y1, zl:zr] = alvo_z
        A2 = A.copy()
        conhecido = bolha.mascara_parede(A2.mean(axis=2), Cm, dil=5) & ~alvo
        zona_bolha = np.zeros(A.shape[:2], bool); zona_bolha[y0:y1, zl:zr] = (a_old > 0.003) | (a_new > 0.003)
        conhecido &= ~(zona_bolha & ~alvo & (np.zeros_like(alvo) | True))
        conhecido[y0:y1, zl:zr] |= (a_old <= 0.003) & (a_new <= 0.003) & ~alvo_z
        fontes = fontes_parede(hb['C'])
        f0 = (A2, bolha.mascara_parede(A2.mean(axis=2), Cm, extra_bloqueio=spec.get('bloqueio_parede', [])) & ~alvo)
        info = bolha.sintetiza(A2, alvo, [f0] + fontes[1:], anel=hb.get('anel', 10), feather=hb.get('feather', 3), conhecido=conhecido)
        zona = np.zeros(A.shape[:2], bool); zona[y0:y1, zl:zr] = True
        A = np.where(zona[..., None], A, A2)  # mistura do anel fora da zona
        Bg = np.where(zona[y0:y1, zl:zr][..., None] & True, A2[y0:y1, zl:zr], Bg)
    toca = alvo_z | (np.abs(a_new - a_old) > 0.01)
    out = a_new[..., None] * C + (1 - a_new[..., None]) * Bg
    A[y0:y1, zl:zr] = np.where(toca[..., None], out, np.where((a_new >= 0.99)[..., None] & (a_old >= 0.99)[..., None], C, P))
    dxi = int(round(dx))
    A[ty0:ty1, tx0 + dxi:tx1 + dxi] = hora
    return Image.fromarray(np.clip(A + 0.5, 0, 255).astype(np.uint8)), info

for b in sorted(spec['blocks'], key=lambda b: -b['erase'][1]):
    m = med[b['id']]
    keeps = [(k, im.crop(tuple(k))) for k in b.get('keep', [])]
    emo = orig.crop(tuple(b['emoji'])) if b.get('emoji') else None
    if b.get('hb'):  # a hora do balão de uma linha anda com a ponta; não entra no apagar
        pass
    fill = cor_media(im, b['erase'], b['fill'])
    im.paste(fill, tuple(b['erase']))
    n_new = m['lines']; extra = 0
    if b.get('ts_x0') is not None and b['x'] + m['lastRight'] > b['ts_x0'] - 10: extra = b.get('ts_extra', b['pitch'])
    if b.get('ts_abaixo'): extra -= b.get('ts_extra', b['pitch'])  # no original a hora já estava numa linha só dela
    d = int(round((n_new - b['n_old']) * b['pitch'] + extra))
    W, H = im.size; y = b['ins_y']
    if isinstance(y, list) and d != 0:  # escolhe a linha de corte onde a emenda do papel de parede some
        A_ = np.asarray(im).astype(np.float32); lo, hi = y; melhor = None
        for yy in range(lo, hi + 1):
            if d > 0: c_ = ((A_[yy - 1] - A_[yy - d]) ** 2).sum() + 0.5 * ((A_[yy - 2] - A_[yy - d - 1]) ** 2).sum()
            else: c_ = ((A_[yy - 1] - A_[yy - d]) ** 2).sum() + 0.5 * ((A_[yy - 2] - A_[yy - d - 1]) ** 2).sum()
            if melhor is None or c_ < melhor[0]: melhor = (c_, yy)
        y = melhor[1]
    elif isinstance(y, list): y = y[0]
    if d > 0:
        novo = Image.new('RGB', (W, H + d)); novo.paste(im.crop((0, 0, W, y)), (0, 0))
        novo.paste(im.crop((0, y - d, W, y)), (0, y)); novo.paste(im.crop((0, y, W, H)), (0, y + d)); im = novo
        if b.get('gutters'):  # nas laterais, a faixa nova vira papel de parede de verdade (sem repetir desenho)
            A2 = np.asarray(im).astype(np.float32).copy()
            alvo = np.zeros(A2.shape[:2], bool)
            for g0, g1 in b['gutters']: alvo[y:y + d, g0:g1] = True
            Cm = float(np.mean(b['fill']))
            conhecido = bolha.mascara_parede(A2.mean(axis=2), Cm, dil=5) & ~alvo
            fontes = fontes_parede(b['fill'])
            f0 = (A2, bolha.mascara_parede(A2.mean(axis=2), Cm, extra_bloqueio=spec.get('bloqueio_parede', [])) & ~alvo)
            info_g = []
            for g0, g1 in b['gutters']:
                al_ = np.zeros_like(alvo); al_[y:y + d, g0:g1] = True
                info_g.append(bolha.sintetiza(A2, al_, [f0] + fontes[1:], anel=b.get('anel', 10), feather=3, conhecido=conhecido))
            im = Image.fromarray(np.clip(A2 + 0.5, 0, 255).astype(np.uint8)); print('laterais', info_g)
    elif d < 0:
        novo = Image.new('RGB', (W, H + d)); novo.paste(im.crop((0, 0, W, y)), (0, 0)); novo.paste(im.crop((0, y - d, W, H)), (0, y)); im = novo
    dx = 0; info = None
    if b.get('hb'):
        dx = m['lastRight'] - med[b['id'] + '_pt']['lastRight'] if lang != 'pt' else 0
        if dx_teste is not None: dx = dx_teste
        if abs(dx) >= 0.5: im, info = aplica_hb(im, b['hb'], dx)
    txt = camada_texto(b, m)
    im.paste(txt, (m['pasteX'], m['pasteY']), txt)
    for q in m['imgs']:
        d_ = spec['imgs'][q['k']]; x0, y0, x1, y1 = d_['rect']
        im.paste(orig.crop((x0, y0, x1, y1)), (m['pasteX'] + int(round(q['x'])), m['pasteY'] + int(round(q['y']))))
    for k, c in keeps: im.paste(c, (k[0], k[1] + (d if k[1] >= y else 0)))
    if emo:
        last_base = b['base1'] + (n_new - 1) * b['pitch']
        ex = int(round(b['x'] + m['lastRight'])) + b.get('emoji_gap', 12)
        im.paste(emo, (ex, int(round(last_base - (b['emoji_base'] - b['emoji'][1])))))
    print(b['id'], 'linhas', b['n_old'], '→', n_new, 'd', d, 'corte', y, 'dx', round(dx, 1), 'fim', round(b['x'] + m['lastRight']), info or '')
im.save(saida); print(saida, im.size)
