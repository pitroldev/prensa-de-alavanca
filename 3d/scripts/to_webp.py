# Converte renders/render-*.png e guia/passo-*.png em .webp (qualidade 85).
# Rodar com o Python do sistema: python -I to_webp.py
import os, glob
from PIL import Image
raiz = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
for padrao in (os.path.join('renders', 'render-*.png'), os.path.join('guia', 'passo-*.png')):
    for p in sorted(glob.glob(os.path.join(raiz, padrao))):
        q = p[:-4] + '.webp'
        Image.open(p).convert('RGB').save(q, 'WEBP', quality=85, method=6)
        print(os.path.basename(q), Image.open(q).size, os.path.getsize(q))
