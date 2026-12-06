"""Gera a máscara de tinta da matriz A5 (210 x 148 mm, 10 px/mm): branco = tinta.
A imagem é desenhada como a PROVA deve ser lida; a matriz recebe a versão espelhada
(matriz_tinta_espelhada.png) e o papel, virado depois da impressão, mostra a leitura certa.

  python -I 3d/scripts/matriz_gravura.py
"""
import math, random, os
from PIL import Image, ImageDraw, ImageFilter, ImageOps

PXMM = 10
W, H = 210 * PXMM, 148 * PXMM
# o desenho foi composto numa grade de 1000 x 700 (matriz de 100 x 70); escala para A5
SX, SY = W / 1000.0, H / 700.0
S = (SX + SY) / 2


def P(x, y):
    return (x * SX, y * SY)


def lw(w):
    return max(1, int(round(w * S)))


random.seed(7)
im = Image.new("L", (W, H), 0)
d = ImageDraw.Draw(im)
m = 30
d.rectangle([*P(m, m), *P(1000 - m, 700 - m)], fill=255)                 # bloco entintado
# céu: hachuras horizontais entalhadas, mais densas para cima
y = m + 18
while y < 400:
    gap = 15 + (y - m) * 0.07
    x0 = m + 14 + random.randint(0, 20)
    x1 = 1000 - m - 14 - random.randint(0, 20)
    d.line([P(x0, y), P(x1, y)], fill=0, width=lw(4))
    y += gap
# sol: disco cheio + anel entalhado + raios
cx, cy, r = 640, 270, 95
for rr, f in ((r + 34, 255), (r + 16, 0), (r, 255)):
    d.ellipse([*P(cx - rr, cy - rr), *P(cx + rr, cy + rr)], fill=f)
for k in range(18):
    a = math.radians(k * 20 + 5)
    p0 = P(cx + (r + 40) * math.cos(a), cy + (r + 40) * math.sin(a))
    p1 = P(cx + (r + 95) * math.cos(a - 0.05), cy + (r + 95) * math.sin(a - 0.05))
    p2 = P(cx + (r + 95) * math.cos(a + 0.05), cy + (r + 95) * math.sin(a + 0.05))
    d.polygon([p0, p1, p2], fill=255)
# montanha à esquerda, com sulcos de contorno
pts = [(m, 470), (150, 330), (230, 380), (330, 290), (470, 460), (m, 470)]
d.polygon([P(*p) for p in pts], fill=255)
for k in range(1, 6):
    s = k * 14
    d.line([P(150, 330 + s), P(230 - s * 0.2, 380 + s * 0.6), P(330, 290 + s), P(440 - s, 450)], fill=0, width=lw(3))
# mar: ondas entalhadas
for j, y0 in enumerate(range(480, 700 - m - 10, 34)):
    amp = 7 + j * 1.5
    ph = j * 0.9
    pts = [P(x, y0 + amp * math.sin(x / (38 + j * 4) + ph)) for x in range(m + 8, 1000 - m - 8, 4)]
    d.line(pts, fill=0, width=lw(4 + j // 2))
# textura de goiva: pequenas falhas brancas aleatórias
for _ in range(700):
    x, yy = random.randint(m, 1000 - m), random.randint(m, 700 - m)
    d.line([P(x, yy), P(x + random.randint(3, 10), yy + random.randint(-1, 1))], fill=0, width=lw(1))
im = im.filter(ImageFilter.GaussianBlur(0.8 * S))
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "video", "matriz_tinta.png")
im.save(out)
ImageOps.mirror(im).save(out.replace(".png", "_espelhada.png"))
print(os.path.normpath(out), im.size)
