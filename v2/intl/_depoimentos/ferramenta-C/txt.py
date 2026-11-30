"""Funções do grupo C: desenhar texto via render-c.mjs e colar com posição de subpixel."""
import json, os, subprocess, math
from PIL import Image

AQUI = os.path.dirname(os.path.abspath(__file__))


def render(jobs, tmp):
    """jobs: lista de dicts (id, html, font, size, ls, color, width, lh, weight, css, dpr). Grava em tmp e devolve medidas."""
    os.makedirs(tmp, exist_ok=True)
    for j in jobs:
        j.setdefault('out', os.path.join(tmp, f"{j['id']}.png"))
    jf = os.path.join(tmp, 'jobs.json')
    json.dump(jobs, open(jf, 'w'))
    r = subprocess.run(['node', os.path.join(AQUI, 'render-c.mjs'), jf], capture_output=True, text=True, cwd=AQUI)
    if r.returncode:
        raise SystemExit(r.stderr)
    med = {m['id']: m for m in json.loads(r.stdout)}
    for j in jobs:
        med[j['id']]['out'] = j['out']
    return med


def reduzir(png, m, x, base, resample=Image.BOX):
    """Imagem do texto já reduzida para 1x e posição inteira (px, py) onde colar,
    de modo que a origem do bloco fique em x (float) e a 1ª linha de base em base (float)."""
    dpr = m['dpr']; M = m['margem']
    hi = Image.open(png).convert('RGBA')
    ox = x - M; oy = base - m['baseline'] - M          # canto da captura em coordenadas 1x
    ix, iy = math.floor(ox), math.floor(oy)
    fx, fy = round((ox - ix) * dpr), round((oy - iy) * dpr)
    W = math.ceil((hi.width + fx) / dpr) + 1; H = math.ceil((hi.height + fy) / dpr) + 1
    can = Image.new('RGBA', (W * dpr, H * dpr), (0, 0, 0, 0))
    can.paste(hi, (fx, fy))
    if dpr > 1:
        can = can.convert('RGBa').resize((W, H), resample).convert('RGBA')
    return can, ix, iy


def colar(im, png, m, x, base, resample=Image.BOX):
    """im precisa estar em RGBA; cola o texto mantendo a transparência original."""
    t, ix, iy = reduzir(png, m, x, base, resample)
    _ac(im, t, ix, iy)
    return im


def _ac(im, t, ix, iy):
    # alpha_composite que aceita posição negativa
    x0, y0 = max(ix, 0), max(iy, 0)
    c = t.crop((x0 - ix, y0 - iy, t.width, t.height))
    camada = Image.new('RGBA', im.size, (0, 0, 0, 0)); camada.paste(c, (x0, y0))
    a = im.getchannel('A')
    r = Image.alpha_composite(im, camada)
    r.putalpha(a)  # mantém a transparência original da imagem
    im.paste(r)
