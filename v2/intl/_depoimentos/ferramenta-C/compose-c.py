"""Grupo C: troca o texto de prints de conversa mantendo o resto (balão, fundo, hora, reações) e a transparência.
Uso: python3 compose-c.py spec.json pt|en|es saida.png

Diferenças para o compose.py original:
- trabalha em RGBA (os prints do grupo C têm cantos e faixa de baixo transparentes);
- desenha o texto em alta (dpr) e reduz, com posição de subpixel (os prints são capturas reduzidas);
- o balão estica ou encolhe na horizontal conforme o texto novo (WhatsApp do Mac ajusta a largura ao texto);
- a hora fica na última linha se couber; senão desce para uma linha própria (e vice-versa);
- vários blocos por balão (ex.: citação + resposta) e rótulos que acompanham a hora ("Editada").

spec = {src, dpr, estilos, bolhas:[{id, lado: in|out|centro|nenhum, caixa:[x0,y0,x1,y1], costura, fill,
         hora:[x0,y0,x1,y1]|null, hora_inline, gap, tw?, ts_extra, mg?, principal?,
         blocos:[{id, x, base1, pitch, n_old, font, size, ls, color, css, weight, width, erase:[[..]], fill?, ins_y,
                  segue_hora?, text:{pt,en,es}}]}]}
"""
import json, sys, os
import numpy as np
from PIL import Image
import statistics as st
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from txt import render, colar

spec = json.load(open(sys.argv[1])); lang = sys.argv[2]; saida = sys.argv[3]
base = os.path.dirname(os.path.abspath(sys.argv[1]))
AQUI = os.path.dirname(os.path.abspath(__file__))
nome = os.path.splitext(os.path.basename(sys.argv[1]))[0]
tmp = os.path.join(AQUI, '..', 'trabalho-C', '_tmp', nome + '-' + lang)
orig = Image.open(os.path.join(base, spec['src'])).convert('RGBA')
A = np.asarray(orig).copy()          # imagem de trabalho (H, W, 4)
dpr = spec.get('dpr', 4)


def html_de(b, lg):
    h = b['text'][lg]
    for k, v in spec.get('estilos', {}).items():
        if isinstance(v, dict):   # {"abre": html, "fecha": html}
            h = h.replace(f'<{k}>', v['abre']).replace(f'</{k}>', v['fecha'])
        else:
            h = h.replace(f'<{k}>', f'<span style="{v}">').replace(f'</{k}>', '</span>')
    return h


# 1) desenha tudo de uma vez (idioma pedido + pt, para saber a largura antiga)
jobs = []
for bo in spec['bolhas']:
    for b in bo['blocos']:
        for lg in {lang, 'pt'}:
            jobs.append({'id': f"{bo['id']}.{b['id']}.{lg}", 'html': html_de(b, lg), 'font': b['font'], 'size': b['size'],
                         'ls': b.get('ls', 0), 'color': b['color'], 'width': b.get('width', bo.get('wmax', 600)), 'lh': b['pitch'],
                         'weight': b.get('weight', 400), 'css': spec.get('css', '') + ';' + b.get('css', ''), 'dpr': dpr})
med = render(jobs, tmp)


def cor_media(a, rect, aprox):
    x0, y0, x1, y1 = rect; reg = a[y0:y1:2, x0:x1:2, :3].reshape(-1, 3).astype(int)
    ok = reg[np.abs(reg - np.array(aprox)).sum(1) < 24]
    return tuple(int(v) for v in np.median(ok, 0)) if len(ok) else tuple(aprox)


def extensao(bo, lg):
    """(L, R, inline) do conteúdo do balão para o idioma lg, em coordenadas do print original."""
    L, R = 1e9, -1e9
    for b in bo['blocos']:
        if b.get('segue_hora'):
            continue
        m = med[f"{bo['id']}.{b['id']}.{lg}"]
        if not m['linhas']:
            continue
        L = min(L, b['x'] + min(l['l'] for l in m['linhas']))
        # texto que quebra linha ocupa a largura máxima (como no WhatsApp); uma linha só = largura do texto
        larg = b.get('width', bo.get('wmax')) if m['lines'] > 1 and not b.get('encolhe') else m['maxRight']
        R = max(R, b['x'] + larg + b.get('pad_r', 0))
    inline = None
    if bo.get('hora'):
        p = next(b for b in bo['blocos'] if b['id'] == bo.get('principal', [b['id'] for b in bo['blocos'] if not b.get('segue_hora')][-1]))
        mp = med[f"{bo['id']}.{p['id']}.{lg}"]
        tw = bo.get('tw', bo['hora'][2] - bo['hora'][0])
        lim = bo.get('lim_inline', p.get('width', bo.get('wmax')))
        inline = mp['lastRight'] + bo['gap'] + tw <= lim
        if 'forca_inline' in bo and lg == 'pt':
            inline = bo['forca_inline']
        if inline:
            R = max(R, p['x'] + mp['lastRight'] + bo['gap'] + tw)
        else:
            R = max(R, L + tw)
    return L, R, inline


def esticar(A, y0, y1, x0, x1, xs, lado, dx, mg):
    """Muda a largura do balão (linhas y0..y1) em dx px. in: borda direita anda; out: borda esquerda anda."""
    if dx == 0:
        return A
    B = A.copy(); W = A.shape[1]
    if lado == 'in':
        a, b = xs, min(x1 + mg, W)
        if dx > 0:
            B[y0:y1, a + dx:b + dx] = A[y0:y1, a:b]
            B[y0:y1, a:a + dx] = A[y0:y1, a:a + 1]
        else:
            s = -dx
            B[y0:y1, a:b - s] = A[y0:y1, a + s:b]
            B[y0:y1, b - s:b] = A[y0:y1, b:b + s]
    elif lado == 'out':
        a, b = max(x0 - mg, 0), xs
        if dx > 0:
            B[y0:y1, a - dx:b - dx] = A[y0:y1, a:b]
            B[y0:y1, b - dx:b] = A[y0:y1, b - 1:b]
        else:
            s = -dx
            B[y0:y1, a + s:b] = A[y0:y1, a:b - s]
            B[y0:y1, a:a + s] = A[y0:y1, a - s:a]
    return B


def linhas_vert(A, y, d, src_h):
    """Insere (d>0) ou tira (d<0) linhas da imagem inteira na altura y. Inserção copia, em ciclo, as linhas [y, y+src_h)."""
    if d == 0:
        return A
    if d < 0:
        return np.concatenate([A[:y], A[y - d:]], 0)
    src = A[y:y + max(1, min(src_h, d))]
    rep = np.concatenate([src] * (d // len(src) + 1), 0)[:d]
    return np.concatenate([A[:y], rep, A[y:]], 0)


saidas = []
for bo in sorted(spec['bolhas'], key=lambda b: -b['caixa'][1]):
    lado = bo.get('lado', 'nenhum'); x0, y0, x1, y1 = bo['caixa']; mg = bo.get('mg', 2)
    guardados = [(k, A[k[1]:k[3], k[0]:k[2]].copy()) for k in bo.get('keep', [])]   # só para lado "nenhum"
    # apaga o texto antigo
    fills = {}
    for b in bo['blocos']:
        er = b['erase'] if isinstance(b['erase'][0], list) else [b['erase']]
        f = cor_media(A, er[0], b.get('fill', bo.get('fill')))
        fills[b['id']] = f
        for r in er:
            A[r[1]:r[3], r[0]:r[2], :3] = f
    # largura nova
    Lo, Ro, ino = extensao(bo, 'pt'); Ln, Rn, inn = extensao(bo, lang)
    if bo.get('hora') and ino != bo.get('hora_inline'):
        print(f"  AVISO {bo['id']}: regra da hora no pt deu inline={ino}, original={bo.get('hora_inline')}")
    ino = bo.get('hora_inline')
    if lado == 'centro':
        dx = round((Rn - Ln) - (Ro - Lo))
    else:
        dx = round(Rn - Ro)
    if lado in ('in', 'out'):
        dx = bo.get('dx', {}).get(lang, dx) if isinstance(bo.get('dx'), dict) else dx
        A = esticar(A, y0, y1, x0, x1, bo['costura'], lado, dx, mg)
    elif lado == 'centro' and dx:
        dl = dx // 2; dr = dx - dl
        A = esticar(A, y0, y1, x0, x1, bo['costura'], 'out', dl, mg)
        A = esticar(A, y0, y1, x0, x1, bo['costura'], 'in', dr, mg)
    deslx = -dx if lado == 'out' else (-(dx // 2) if lado == 'centro' else 0)   # quanto o texto anda na horizontal
    hx = dx if lado == 'in' else (dx - dx // 2 if lado == 'centro' else 0)       # quanto a hora anda
    d_hora = 0
    if bo.get('hora') and inn != ino:
        d_hora = bo['ts_extra'] if not inn else -bo['ts_extra']
    principal = bo.get('principal', [b['id'] for b in bo['blocos'] if not b.get('segue_hora')][-1])
    hy = 0
    rotulos = []
    for b in sorted(bo['blocos'], key=lambda b: -b.get('ins_y', b['base1'])):
        m = med[f"{bo['id']}.{b['id']}.{lang}"]
        if b.get('segue_hora'):
            rotulos.append((b, m)); continue
        er = b['erase'] if isinstance(b['erase'][0], list) else [b['erase']]
        d = round((m['lines'] - b['n_old']) * b['pitch']) + (d_hora if b['id'] == principal else 0)
        y = b['ins_y']
        if bo.get('hora') and y <= bo['hora'][1]:
            hy += d
        # ins_y2: divide as linhas em dois pontos (ex.: ícone ao lado do balão fica centrado)
        partes = [(y, d, b.get('src_h'))] if not b.get('ins_y2') else [(b['ins_y2'], d - d // 2, b.get('src_h2')), (y, d // 2, b.get('src_h'))]
        for (yy, dd, sh) in partes:
            A = linhas_vert(A, yy, dd, sh or ((min(er[0][3], bo['hora'][1]) if bo.get('hora') and bo['hora'][1] > yy else er[0][3]) - yy))
            if dd > 0:  # repinta o miolo das linhas novas com a cor do balão
                mi = b.get('miolo', [x0 + 4, x1 - 4])   # miolo do balão (ou da citação) nas linhas novas
                ex0 = mi[0] + (deslx if lado in ('out', 'centro') else 0)
                ex1 = mi[1] + (hx if lado in ('in', 'centro') else 0)
                A[yy:yy + dd, ex0:ex1, :3] = fills[b['id']]
        im = Image.fromarray(A)
        colar(im, m['out'], m, b['x'] + deslx, b['base1'], spec.get('resample') and getattr(Image, spec['resample']) or Image.BOX)
        A = np.asarray(im).copy()
        saidas.append(f"{bo['id']}.{b['id']}: linhas {b['n_old']}→{m['lines']} d={d}")
    for k, c in guardados:
        A[k[1]:k[3], k[0]:k[2]] = c
    for b, m in rotulos:
        im = Image.fromarray(A)
        colar(im, m['out'], m, b['x'] + hx, b['base1'] + hy, Image.BOX)
        A = np.asarray(im).copy()
    saidas.append(f"{bo['id']}: dx={dx} hora inline {ino}→{inn} (d_hora={d_hora})")

Image.fromarray(A).save(saida)
print('\n'.join(saidas)); print(saida, A.shape[1], 'x', A.shape[0])
