"""Calibra fonte/tamanho/espaçamento de UMA linha do print original.
Uso: python3 fit.py img x0 y0 x1 y1 "texto" bg(r,g,b) cor(r,g,b) fontes(sep |) tamanhos(a:b:passo) ls(a:b:passo) [dpr] [css]
Mostra os melhores candidatos com o erro e a posição (x da caixa, linha de base) em coordenadas do print."""
import sys, os, json, itertools
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from txt import render

img, x0, y0, x1, y1, texto, bg, cor, fontes, tams, lss = sys.argv[1], *map(int, sys.argv[2:6]), *sys.argv[6:12]
dpr = int(sys.argv[12]) if len(sys.argv) > 12 else 4
css = sys.argv[13] if len(sys.argv) > 13 else ''
def faixa(s):
    a, b, p = map(float, s.split(':')); n = int(round((b - a) / p)) + 1
    return [round(a + i * p, 3) for i in range(n)]
bg = tuple(map(int, bg.split(','))); cor_css = f"rgb({cor})"
O = np.asarray(Image.open(img).convert('RGB').crop((x0, y0, x1, y1))).astype(float)
tmp = os.environ.get('FIT_TMP', '/tmp/fitc')
jobs = []
for f, s, l in itertools.product(fontes.split('|'), faixa(tams), faixa(lss)):
    jobs.append({'id': f'{f}|{s}|{l}', 'html': texto, 'font': f, 'size': s, 'ls': l, 'color': cor_css, 'width': 1600, 'lh': 30,
                 'css': 'white-space:nowrap;' + css, 'dpr': dpr, 'out': os.path.join(tmp, f'c{len(jobs)}.png')})
med = render(jobs, tmp)
def ink(a):  # mapa de tinta (diferença da cor de fundo)
    return np.abs(a - np.array(bg)).sum(2)
Oi = ink(O)
ys, xs = np.nonzero(Oi > 60)
oL, oR, oB = xs.min(), xs.max(), ys.max()
res = []
for j in jobs:
    m = med[j['id']]
    hi = Image.open(j['out']).convert('RGBA')
    best = None
    for sx in range(dpr):
        for sy in range(dpr):
            can = Image.new('RGBA', (hi.width + dpr, hi.height + dpr), (0, 0, 0, 0)); can.paste(hi, (sx, sy))
            w, h = can.width // dpr, can.height // dpr
            can = can.crop((0, 0, w * dpr, h * dpr)).convert('RGBa').resize((w, h), Image.BOX).convert('RGBA')
            fundo = Image.new('RGBA', can.size, bg + (255,)); fundo.alpha_composite(can)
            C = np.asarray(fundo.convert('RGB')).astype(float); Ci = ink(C)
            cy, cx = np.nonzero(Ci > 60)
            if len(cx) == 0: continue
            # alinhar pela esquerda da tinta e pelo fundo
            for ddx in (-1, 0, 1):
                for ddy in (-1, 0, 1):
                    dx = cx.min() - oL + ddx; dy = cy.max() - oB + ddy   # C[y+dy, x+dx] ~ O[y, x]
                    if dx < 0 or dy < 0 or dx + O.shape[1] > C.shape[1] or dy + O.shape[0] > C.shape[0]:
                        # completa com fundo
                        P = np.ones((O.shape[0] + 40, O.shape[1] + 40, 3)) * np.array(bg)
                        continue
                    D = C[dy:dy + O.shape[0], dx:dx + O.shape[1]]
                    e = ((D - O) ** 2).mean()
                    if best is None or e < best[0]:
                        # origem da caixa (#c) em coords do print: em C, a caixa começa em (M*1 + sx/dpr)
                        bx = x0 - dx + m['margem'] + sx / dpr; by = y0 - dy + m['margem'] + sy / dpr + m['baseline']
                        best = (e, round(bx, 2), round(by, 2), m['linhas'][0]['r'] if m['linhas'] else 0)
    res.append((best[0], j['id'], best[1:]))
res.sort()
for r in res[:12]: print(round(r[0], 1), r[1], 'x=', r[2][0], 'base=', r[2][1], 'larg=', round(r[2][2], 2))
