"""Aponta os depoimentos das páginas EN/ES para os prints e vídeos traduzidos e acerta width/height.
Uso: python3 aplicar-html.py   (roda da raiz do repo; só troca o que já existe em v2/img/depoimentos/<idioma>/)"""
import re, os
from PIL import Image
MAPA = {  # caminho original (sem ?v=) -> nome novo
 '/v2/img/depoimentos/grupo-08-guto-capa.webp': '01-guto-capa', '/v2/img/depoimentos/privado-01-3250-destaque.webp': '02-privado-3250',
 '/v2/img/depoimentos/grupo-19-joao.webp': '03-joao', '/v2/img/depoimento-01-anon.webp': '04-digital-evolut',
 '/v2/img/depoimentos/grupo-20-julio-capa.webp': '05-julio-capa', '/ASSETS/Depoimentos/Depoimento%2002.webp': '06-rodrigues',
 '/ASSETS/Depoimentos/depoimento-04-v2.png': '07-marketing-gg', '/ASSETS/Depoimentos/Depoimento%2003.webp': '08-bianca',
 '/ASSETS/Depoimentos/frame_1171275335_1x.webp': '09-alan', '/v2/img/depoimentos/grupo-06-pedro.webp': '10-pedro',
 '/v2/img/depoimentos/grupo-07-aretz.webp': '11-aretz', '/v2/img/depoimentos/grupo-09-emerson.webp': '12-emerson',
 '/v2/img/depoimentos/grupo-10-mariana1.webp': '13-mariana1', '/v2/img/depoimentos/grupo-12-fabiano2.webp': '14-fabiano2',
 '/v2/img/depoimentos/grupo-13-fabiano1.webp': '15-fabiano1', '/v2/img/depoimentos/grupo-14-claudio.webp': '16-claudio',
 '/v2/img/depoimentos/grupo-15-william.webp': '17-william', '/v2/img/depoimentos/grupo-16-mariana2.webp': '18-mariana2',
 '/v2/img/depoimentos/grupo-17-ale.webp': '19-ale', '/v2/img/depoimentos/grupo-18-jankiel.webp': '20-jankiel'}
VIDEOS = ['guto-pinheiro', 'julio-tomaz']
for l in ('en', 'es'):
    p = f'v2/intl/{l}/sections/depoimentos/depoimentos.html'; s = open(p).read(); feitos, faltam = [], []
    def fig(m):
        f = m.group(0)
        for velho, novo in MAPA.items():
            if velho not in f: continue
            arq = f'v2/img/depoimentos/{l}/{novo}.webp'
            if not os.path.exists(arq): faltam.append(novo); return f
            w, h = Image.open(arq).size; url = f'/v2/img/depoimentos/{l}/{novo}.webp?v=1'
            f = re.sub(re.escape(velho) + r'(\?v=\d+)?', url, f)
            f = re.sub(r'width="\d+" height="\d+"', f'width="{w}" height="{h}"', f)
            for v in VIDEOS:
                f = f.replace(f'/ASSETS/videos-depoimentos/{v}.mp4', f'/ASSETS/videos-depoimentos/{v}-{l}.mp4').replace(f'/ASSETS/videos-depoimentos/{v}-m.mp4', f'/ASSETS/videos-depoimentos/{v}-{l}-m.mp4')
            feitos.append(novo); return f
        return f
    s = re.sub(r'<figure class="dp-testimonial.*?</figure>', fig, s, flags=re.S)
    open(p, 'w').write(s); print(l, 'trocados', len(feitos), '| faltam', faltam)
