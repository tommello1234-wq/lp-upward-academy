"""Cópia do grupo B da ferramenta/compose.py, com estes acréscimos (o resto funciona igual):
- pitch fracionário (iPhone: 47,57 px): o deslocamento d é arredondado no fim;
- ts_old: o print original já tinha a hora numa linha própria (a última linha não cabia ao lado da hora).
  d = (n_new - n_old) * pitch + (bate_novo - ts_old) * ts_extra;
- ts_gap: folga mínima entre o fim da última linha e a hora (padrão 24); ts_x0 pode ser {pt,en,es};
- align: "right" → o texto novo termina onde o texto do PT terminava (para "Editada" → "Edited");
- o trecho inserido ao esticar é copiado da faixa já apagada [erase[1], ins_y), repetida se precisar;
- keep_lang: {en: [[...]], es: [...]} → retângulos a guardar só naquele idioma;
- bolha: [x0, x1] colunas do balão; fora delas o fundo é emendado à parte (melhor trecho), em ins_y_fora se houver.
Uso: python3 compose.py spec.json <idioma> <saida.png>"""
import json, subprocess, sys, os
from PIL import Image
import statistics as st
import numpy as np
spec = json.load(open(sys.argv[1])); lang = sys.argv[2]; saida = sys.argv[3]
base = os.path.dirname(os.path.abspath(sys.argv[1]))
im = Image.open(os.path.join(base, spec['src'])).convert('RGB')
orig = im.copy()
tmp = os.path.join(base, '_tmp', os.path.splitext(os.path.basename(sys.argv[1]))[0] + '-' + lang); os.makedirs(tmp, exist_ok=True)

def html_de(b, lg):
    html = b['text'][lg]
    for k, v in spec.get('estilos', {}).items(): html = html.replace(f'<{k}>', f'<span style="{v}">').replace(f'</{k}>', '</span>')
    return html

jobs = []
for b in spec['blocks']:
    comum = {'font': b['font'], 'size': b['size'], 'ls': b.get('ls', 0), 'color': b['color'], 'width': b['width'], 'lh': b['pitch'],
             'weight': b.get('weight', 400), 'css': b.get('css', '')}
    jobs.append({'id': b['id'], 'out': os.path.join(tmp, f"{b['id']}-{lang}.png"), 'html': html_de(b, lang), **comum})
    if b.get('align') == 'right':
        jobs.append({'id': b['id'] + '__pt', 'out': os.path.join(tmp, f"{b['id']}-pt-ref.png"), 'html': html_de(b, 'pt'), **comum})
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

def por_lang(v):
    return v.get(lang, v.get('pt')) if isinstance(v, dict) else v

for b in sorted(spec['blocks'], key=lambda b: -b['erase'][1]):
    m = med[b['id']]
    keeps = [(k, im.crop(tuple(k[:4]))) for k in b.get('keep', []) + b.get('keep_lang', {}).get(lang, [])]
    emo = orig.crop(tuple(b['emoji'])) if b.get('emoji') else None
    fill = cor_media(im, b['erase'], b['fill'])
    im.paste(fill, tuple(b['erase']))
    x = b['x']
    if b.get('align') == 'right':
        x = round(b['x'] + med[b['id'] + '__pt']['lastRight'] - m['lastRight'])
    n_new = m['lines']
    bate = 0
    ts_x0 = por_lang(b.get('ts_x0'))
    if ts_x0 is not None and x + m['lastRight'] > ts_x0 - b.get('ts_gap', 24): bate = 1
    d = round((n_new - b['n_old']) * b['pitch'] + (bate - (1 if b.get('ts_old') else 0)) * b.get('ts_extra', 28))
    W, H = im.size; y = b['ins_y']
    if d != 0 and b.get('bolha'):
        # dentro do balão: repete uma linha limpa (src_row) ou tira linhas apagadas em ins_y.
        # fora do balão (fundo com desenhos): escolhe, para cada lado, o trecho de fundo que emenda melhor.
        bx0, bx1 = b['bolha']; sr = b.get('src_row', y - 1)
        g = np.asarray(im.convert('L')).astype(np.int32); A = np.asarray(im)
        def fundo_ok(x0, x1, y0, y1):
            if y0 < 0 or y1 > H or y1 <= y0: return False
            r = g[y0:y1, x0:x1]; return r.mean() < 22 and r.max() < 70
        out = np.zeros((H + d, W, 3), dtype=np.uint8)
        # colunas do balão
        if d > 0:
            out[:y, bx0:bx1] = A[:y, bx0:bx1]; out[y:y + d, bx0:bx1] = A[sr, bx0:bx1]; out[y + d:, bx0:bx1] = A[y:, bx0:bx1]
        else:
            out[:y, bx0:bx1] = A[:y, bx0:bx1]; out[y:, bx0:bx1] = A[y - d:, bx0:bx1]
        yb = y
        for (x0, x1) in [(0, bx0), (bx1, W)]:
            if x1 <= x0: continue
            y = b.get('ins_y_fora', yb)  # linha de emenda do fundo (pode ficar acima da do balão, p.ex. por causa do avatar)
            if d > 0:
                melhor = None
                for s0 in range(0, H - d):
                    if not fundo_ok(x0, x1, s0, s0 + d): continue
                    c = np.abs(g[s0, x0:x1] - g[y, x0:x1]).sum() + np.abs(g[s0 + d - 1, x0:x1] - g[y - 1, x0:x1]).sum()
                    if melhor is None or c < melhor[0]: melhor = (c, s0)
                s0 = melhor[1] if melhor else y - d
                out[:y, x0:x1] = A[:y, x0:x1]; out[y:y + d, x0:x1] = A[s0:s0 + d, x0:x1]; out[y + d:, x0:x1] = A[y:, x0:x1]
                print('  fundo', (x0, x1), 'trecho', s0, '→', y)
            else:
                k = -d; melhor = None
                for r in range(max(1, y - 150), min(H - k, y + 150)):
                    if not fundo_ok(x0, x1, min(r, y), max(r, y) + k): continue
                    c = np.abs(g[r - 1, x0:x1] - g[r + k, x0:x1]).sum()
                    if melhor is None or c < melhor[0]: melhor = (c, r)
                r = melhor[1] if melhor else y
                out[:r, x0:x1] = A[:r, x0:x1]; out[r:, x0:x1] = A[r + k:, x0:x1]
                print('  fundo', (x0, x1), 'corte em', r)
        y = yb
        im = Image.fromarray(out)
    elif d > 0:
        y0f = b.get('src_band', [b['erase'][1], y])[0]; y1f = b.get('src_band', [b['erase'][1], y])[1]
        faixa = im.crop((0, y0f, W, y1f)); hf = y1f - y0f
        novo = Image.new('RGB', (W, H + d)); novo.paste(im.crop((0, 0, W, y)), (0, 0))
        # preenche [y, y+d) com a faixa limpa, terminando alinhada ao fim da faixa (continuidade com o que vem acima)
        pos = y + d
        while pos > y:
            h = min(hf, pos - y)
            novo.paste(faixa.crop((0, hf - h, W, hf)), (0, pos - h)); pos -= h
        novo.paste(im.crop((0, y, W, H)), (0, y + d)); im = novo
    elif d < 0:
        novo = Image.new('RGB', (W, H + d)); novo.paste(im.crop((0, 0, W, y)), (0, 0)); novo.paste(im.crop((0, y - d, W, H)), (0, y)); im = novo
    txt = Image.open(os.path.join(tmp, f"{b['id']}-{lang}.png")).convert('RGBA')
    im.paste(txt, (x, round(b['base1'] - m['baseline'])), txt)
    for k, c in keeps:
        mover = k[4] if len(k) > 4 else (1 if k[1] >= y else 0)
        im.paste(c, (k[0], k[1] + (d if mover else 0)))
    if emo:
        last_base = b['base1'] + (n_new - 1) * b['pitch']
        ex = x + round(m['lastRight']) + b.get('emoji_gap', 12)
        im.paste(emo, (ex, round(last_base - (b['emoji_base'] - b['emoji'][1]))))
    print(b['id'], 'linhas', b['n_old'], '→', n_new, 'hora_propria', bool(b.get('ts_old')), '→', bool(bate), 'd', d, 'fim', round(x + m['lastRight']), 'x', x)
im.save(saida); print(saida, im.size)
