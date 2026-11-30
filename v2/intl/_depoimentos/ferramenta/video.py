"""Troca o texto de um vídeo de depoimento: a parte de cima (o site rolando) vem de cada quadro e a parte de baixo
(o balão com o texto, que fica parado) vem da imagem já traduzida.
Uso: python3 video.py <entrada.mp4> <quadro0-traduzido.png> <y_corte> <saida.mp4> <saida-m.mp4> <largura-m>"""
import sys, av
from PIL import Image
ent, trad, ycut, out, out_m, wm = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4], sys.argv[5], int(sys.argv[6])
fixo = Image.open(trad).convert('RGB')
W, H = fixo.size
hm = round(H * wm / W / 2) * 2
src = av.open(ent); vs = src.streams.video[0]; rate = vs.average_rate
def abrir(path, w, h, crf):
    c = av.open(path, 'w', options={'movflags': 'faststart'})
    s = c.add_stream('libx264', rate=rate); s.width, s.height, s.pix_fmt = w, h, 'yuv420p'
    s.options = {'crf': str(crf), 'preset': 'slow', 'tune': 'animation'}
    return c, s
cd, sd = abrir(out, W, H, 26); cm, sm = abrir(out_m, wm, hm, 28)
baixo = fixo.crop((0, ycut, W, H)); n = 0
for fr in src.decode(video=0):
    im = fr.to_image().convert('RGB')
    if im.size != (W, H): raise SystemExit(f'tamanho diferente: {im.size} x {(W, H)}')
    im.paste(baixo, (0, ycut))
    for c, s, img in ((cd, sd, im), (cm, sm, im.resize((wm, hm), Image.LANCZOS))):
        for p in s.encode(av.VideoFrame.from_image(img)): c.mux(p)
    n += 1
for c, s in ((cd, sd), (cm, sm)):
    for p in s.encode(): c.mux(p)
    c.close()
print(out, (W, H), out_m, (wm, hm), n, 'quadros')
