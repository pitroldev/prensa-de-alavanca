# -*- coding: utf-8 -*-
"""Monta o MP4 da animação R3 (quadros de anim.py) com legendas, e a capa em WebP.

  python -I 3d/scripts/video.py

Precisa do ffmpeg no PATH. Usa a fonte Segoe UI do Windows (ou Arial, ou DejaVu Sans).
"""
import os, shutil, subprocess, tempfile
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
VID = os.path.normpath(os.path.join(HERE, '..', 'video'))
FRAMES = os.path.join(VID, 'frames')
OUT = os.path.join(VID, 'prensa-r3-ciclo-de-impressao.mp4')
POSTER = os.path.join(VID, 'prensa-r3-ciclo-de-impressao-capa.webp')
FPS = 24

LEGENDAS = [  # (início, fim, texto) em s; tempos de anim.py
    (0.0, 1.4, '1   Alavanca aberta no encosto; bandeja na mesa de entrada, matriz entintada'),
    (1.4, 3.5, '2   Papel sobre a matriz'),
    (3.5, 5.1, '3   Feltro por cima'),
    (5.1, 7.5, '4   Empurre a bandeja até o batente'),
    (7.5, 11.6, '5   Baixe a alavanca: um aperto'),
    (11.6, 14.0, '6   Volte a alavanca ao encosto'),
    (14.0, 17.4, '7   Puxe a bandeja e tire o feltro'),
    (17.4, 20.0, '8   Levante o papel e vire-o'),
    (20.0, 99.0, 'Prova pronta'),
]
FONTES = [r'C:\Windows\Fonts\seguisb.ttf', r'C:\Windows\Fonts\segoeui.ttf', r'C:\Windows\Fonts\arial.ttf',
          '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf']


def main():
    fonte = next(f for f in FONTES if os.path.exists(f))
    n = len([f for f in os.listdir(FRAMES) if f.startswith('f_') and f.endswith('.png')])
    tmp = tempfile.mkdtemp(prefix='prensa_video_')
    shutil.copy(fonte, os.path.join(tmp, 'fonte.ttf'))
    filtros = []
    for i, (a, b, txt) in enumerate(LEGENDAS):
        with open(os.path.join(tmp, f'l{i}.txt'), 'w', encoding='utf-8') as fh:
            fh.write(txt)
        alpha = f"if(lt(t,{a}+0.3),(t-{a})/0.3,if(gt(t,{b}-0.3),({b}-t)/0.3,1))"
        filtros.append(
            f"drawtext=fontfile=fonte.ttf:textfile=l{i}.txt:fontsize=30:fontcolor=0x2a2622:"
            f"box=1:boxcolor=0xf7f4ef@0.88:boxborderw=14:x=40:y=h-th-46:"
            f"enable='between(t,{a},{b})':alpha='{alpha}'")
    vf = ','.join(filtros) + ',format=yuv420p'
    cmd = ['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(FPS), '-i', os.path.join(FRAMES, 'f_%04d.png'),
           '-vf', vf, '-c:v', 'libx264', '-preset', 'slow', '-crf', '24', '-tune', 'animation',
           '-movflags', '+faststart', '-an', OUT]
    subprocess.run(cmd, check=True, cwd=tmp)
    # capa: quadro do aperto (t = 11,0 s)
    k = min(n, int(round(11.0 * FPS)) + 1)
    Image.open(os.path.join(FRAMES, f'f_{k:04d}.png')).convert('RGB').save(POSTER, 'WEBP', quality=82, method=6)
    shutil.rmtree(tmp, ignore_errors=True)
    print(OUT, os.path.getsize(OUT), 'quadros', n)
    print(POSTER, os.path.getsize(POSTER))


if __name__ == '__main__':
    main()
