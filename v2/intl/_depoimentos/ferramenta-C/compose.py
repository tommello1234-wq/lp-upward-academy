"""Troca o texto de um print de conversa mantendo o resto (balão, fundo, hora, reações).
Uso: python3 compose.py spec.json <idioma> <saida.png>
spec: {"src":..., "blocks":[{id,x,base1,pitch,n_old,width,font,size,ls,color,erase:[x0,y0,x1,y1],fill:[r,g,b],
       keep:[[x0,y0,x1,y1]], ins_y, ts_x0?, ts_extra?, emoji?:[x0,y0,x1,y1], emoji_gap?, text:{pt:..,en:..,es:..}}]}
Blocos são processados de baixo para cima, para as coordenadas de cima continuarem valendo."""
import json, subprocess, sys, os
from PIL import Image, ImageFilter
import statistics as st
spec = json.load(open(sys.argv[1])); lang = sys.argv[2]; saida = sys.argv[3]
base = os.path.dirname(os.path.abspath(sys.argv[1]))
im = Image.open(os.path.join(base, spec['src'])).convert('RGB')
orig = im.copy()
tmp = os.path.join(base, '_tmp', os.path.splitext(os.path.basename(sys.argv[1]))[0] + '-' + lang); os.makedirs(tmp, exist_ok=True)
jobs = []
for b in spec['blocks']:
    html = b['text'][lang]
    for k, v in spec.get('estilos', {}).items(): html = html.replace(f'<{k}>', f'<span style="{v}">').replace(f'</{k}>', '</span>')
    jobs.append({'id': b['id'], 'out': os.path.join(tmp, f"{b['id']}-{lang}.png"), 'html': html, 'font': b['font'], 'size': b['size'],
                 'ls': b.get('ls', 0), 'color': b['color'], 'width': b['width'], 'lh': b['pitch'], 'weight': b.get('weight', 400), 'css': b.get('css', '')})
json.dump(jobs, open(os.path.join(tmp, 'jobs.json'), 'w'))
r = subprocess.run(['node', os.path.join(os.path.dirname(__file__), 'render.mjs'), os.path.join(tmp, 'jobs.json')], capture_output=True, text=True, cwd=os.path.dirname(os.path.abspath(__file__)))
if r.returncode: print(r.stderr); sys.exit(1)
med = {m['id']: m for m in json.loads(r.stdout)}

def cor_media(img, rect, aprox):
    px = img.load(); x0, y0, x1, y1 = rect; cs = []
    for y in range(y0, y1, 2):
        for x in range(x0, x1, 2):
            c = px[x, y]
            if sum(abs(c[i] - aprox[i]) for i in range(3)) < 24: cs.append(c)
    return tuple(int(st.median([c[i] for c in cs])) for i in range(3)) if cs else tuple(aprox)

for b in sorted(spec['blocks'], key=lambda b: -b['erase'][1]):
    m = med[b['id']]
    keeps = [(k, im.crop(tuple(k))) for k in b.get('keep', [])]
    emo = orig.crop(tuple(b['emoji'])) if b.get('emoji') else None
    fill = cor_media(im, b['erase'], b['fill'])
    im.paste(fill, tuple(b['erase']))
    n_new = m['lines']; extra = 0
    if b.get('ts_x0') is not None and b['x'] + m['lastRight'] > b['ts_x0'] - 10: extra = b.get('ts_extra', b['pitch'])
    d = (n_new - b['n_old']) * b['pitch'] + extra
    W, H = im.size; y = b['ins_y']
    if d > 0:
        novo = Image.new('RGB', (W, H + d)); novo.paste(im.crop((0, 0, W, y)), (0, 0))
        novo.paste(im.crop((0, y - d, W, y)), (0, y)); novo.paste(im.crop((0, y, W, H)), (0, y + d)); im = novo
    elif d < 0:
        novo = Image.new('RGB', (W, H + d)); novo.paste(im.crop((0, 0, W, y)), (0, 0)); novo.paste(im.crop((0, y - d, W, H)), (0, y)); im = novo
    txt = Image.open(os.path.join(tmp, f"{b['id']}-{lang}.png")).convert('RGBA')
    if b.get('blur'): txt = txt.filter(ImageFilter.GaussianBlur(b['blur']))  # texto de vídeo é um pouco borrado
    im.paste(txt, (b['x'], round(b['base1'] - m['baseline'])), txt)
    for k, c in keeps: im.paste(c, (k[0], k[1] + (d if k[1] >= y else 0)))
    if emo:
        last_base = b['base1'] + (n_new - 1) * b['pitch']
        ex = b['x'] + round(m['lastRight']) + b.get('emoji_gap', 12)
        im.paste(emo, (ex, last_base - (b['emoji_base'] - b['emoji'][1])))
    print(b['id'], 'linhas', b['n_old'], '→', n_new, 'd', d, 'fim', round(b['x'] + m['lastRight']))
im.save(saida); print(saida, im.size)
