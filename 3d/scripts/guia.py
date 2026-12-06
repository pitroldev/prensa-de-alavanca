# -*- coding: utf-8 -*-
"""
Imagens do guia de montagem: uma por passo, com as peças novas na cor da madeira, afastadas do
lugar, e o que já está montado em tom claro. Grava também onde cada marca e cada seta caem na imagem.

  blender -b --factory-startup -P guia.py -- [--only quadro,tampo] [--samples 160] [--pct 100] [--so-json]

Saídas: ../guia/passo-<id>.png (converta com to_webp.py --dir guia) e ../guia/passos.json.
O texto de cada passo fica em tools/guia_html.py; aqui só há geometria, câmera, marcas e setas.
"""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, bmesh
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
import prensa_geom as pg
import build_and_render as R

U = R.U
ONLY = R.arg('--only', '')
ONLY = [x for x in ONLY.split(',') if x]
SO_JSON = '--so-json' in R.argv
W, H = 1600, 800
OUT = os.path.join(pg.ROOT3D, 'guia')
os.makedirs(OUT, exist_ok=True)
PIV = pg.pivot_point(R.SPEC)            # (X, Y, Z) do pivô, em mm

# ------------------------------------------------------------------ seletores
QUADRO = ('A', 'B')
BERCO = QUADRO + ('C', 'O')
ESTRUTURA = BERCO + ('D', 'E')


def rot(*labels):
    return lambda n, ob: ob['label'] in labels


def pref(*ps):
    return lambda n, ob: any(n.startswith(p) for p in ps)


def ou(*fs):
    return lambda n, ob: any(f(n, ob) for f in fs)


def lado(v):
    """afasta para fora, no sentido de Y, conforme o lado da peça."""
    return lambda n, ob: (0, -v if ob.matrix_world.translation.y / U < 150 else v, 0)


def fixo(*v):
    return lambda n, ob: v


PARAF_QUADRO = pref('W1_longarina')
PARAF_TAMPO = pref('W1_tampo')
PARAF_TORRE = pref('W2_torre')
PARAF_ENCOSTO = pref('W1_torre_em_encosto')
PARAF_I = pref('W2_braço')
PARAF_J = pref('W2_empunhadura')
EST_FEITA = ou(rot(*ESTRUTURA), PARAF_QUADRO, PARAF_TAMPO, PARAF_TORRE, PARAF_ENCOSTO)
ALAVANCA = ou(rot('H', 'I', 'J'), PARAF_I, PARAF_J)
PRATO = rot('F', 'G')
APOIO = ou(rot('Q'), pref('retalho'))
PILHA = pref('pilha_alav')
EXTRAS = ('retalho', 'pilha_alav')        # só aparecem nos passos que os pedem

CAM_BERCO = dict(c=(420, 150, 70), az=-52, el=30, d=3.1)
CAM_ALAV = dict(c=(520, 150, 70), az=-58, el=28, d=3.0)
CAM_CAB = dict(c=(330, 150, 240), az=-50, el=24, d=3.3)

# cada passo: feito (tom claro), novo [(seletor, afastamento em mm)], grupos (deslocamento dos conjuntos móveis),
# câmera, marcas [(texto, alvo, dx, dy)] e setas [alvo ou (de, para) em mm]. dx, dy em pixels da imagem de 1600 × 800.
PASSOS = [
    dict(id='pecas', explodida=True, cam=dict(c=(520, 150, 400), az=-36, el=22, d=3.55, lens=60),
         marcas=[('H', 'H_braco_esq_ext', 'E'), ('E', 'E_encosto_1', 'E'), ('F', 'F_lamina_01', 'E'), ('G', 'G_face', 'E'),
                 ('D', 'D_torre_esq', 'E'), ('Q', 'Q_calco_1_18mm', 'E'), ('O', 'O_batente', 'E'), ('N', 'N_trava_esq', 'E'),
                 ('A', 'A_longarina_esq', 'E'),
                 ('I', 'I_travessa', 'D'), ('J', 'J_empunhadura_2', 'D'), ('K', 'K_eixo', 'D'), ('L', 'L_pino_dir', 'D'),
                 ('M', 'M_arruela_4', 'D'), ('R', 'R_feltro', 'D'), ('S', 'S_esquadro_2', 'D'), ('P', 'P_bandeja', 'D'),
                 ('C', 'C_tampo', 'D'), ('B', 'B_travessa_11', 'D')]),
    # ---- berço
    dict(id='quadro', novo=[(rot('A'), lado(120)), (rot('B'), fixo(0, 0, 0)), (PARAF_QUADRO, lado(210))], cam=CAM_BERCO,
         marcas=[('A', 'A_longarina_esq', -40, 150), ('A', 'A_longarina_dir', 160, -60), ('B', 'B_travessa_10', 60, -150),
                 ('W1', 'W1_longarina_em_travessa_6', 30, 150)],
         setas=['A_longarina_esq', 'A_longarina_dir']),
    dict(id='tampo', feito=ou(rot(*QUADRO), PARAF_QUADRO),
         novo=[(rot('C'), fixo(0, 0, 130)), (rot('O'), fixo(0, 0, 200)), (PARAF_TAMPO, fixo(0, 0, 250))], cam=dict(c=(420, 150, 130), az=-52, el=30, d=3.1),
         marcas=[('C', 'C_tampo', 190, 60), ('O', 'O_batente', -150, -20), ('W1', 'W1_tampo_em_travessa_27', 120, -90)],
         setas=['C_tampo', 'O_batente']),
    dict(id='torres', feito=ou(rot(*BERCO), PARAF_QUADRO, PARAF_TAMPO),
         novo=[(rot('D'), lado(170)), (PARAF_TORRE, lado(300))], cam=dict(c=(380, 150, 170), az=-52, el=26, d=3.6),
         marcas=[('D', 'D_torre_esq', -150, -120), ('D', 'D_torre_dir', 150, -110), ('W2', 'W2_torre_longarina_travessa_46', 60, 170)],
         setas=['D_torre_esq', 'D_torre_dir']),
    dict(id='encosto', feito=ou(rot(*BERCO), rot('D'), PARAF_QUADRO, PARAF_TAMPO, PARAF_TORRE),
         novo=[(rot('E'), fixo(0, 0, 150)), (PARAF_ENCOSTO, lado(140))], cam=dict(c=(330, 150, 230), az=-52, el=24, d=3.3),
         marcas=[('E', 'E_encosto_2', 150, -60), ('W1', 'W1_torre_em_encosto_30', -130, 90)],
         setas=['E_encosto_2']),
    # ---- prato
    dict(id='laminas', grupos=dict(platen=(0, 0, -172)),
         novo=[(rot('F'), lambda n, ob: (0, (int(n[-2:]) - 5.5) * 8.0, 0)), (rot('K'), fixo(0, 0, 0))],
         cam=dict(c=(180, 150, 50), az=-58, el=30, d=1.45),
         marcas=[('F', 'F_lamina_03', 60, -150), ('K', (180, 14, 70), -230, 40)],
         setas=[((180, -95, 60), (180, -15, 60)), ((180, 395, 60), (180, 315, 60))]),
    dict(id='eixo', grupos=dict(platen=(0, 0, -172)),
         novo=[(rot('F'), fixo(0, 0, 0)), (rot('K'), fixo(0, 250, 0))], cam=dict(c=(180, 230, 50), az=40, el=28, d=1.7),
         marcas=[('K', 'K_eixo', 60, -140), ('F', 'F_lamina_05', -230, -100)],
         setas=[((180, 290, 70), (180, 400, 70))]),
    dict(id='face', grupos=dict(platen=(0, 0, -154)),
         novo=[(rot('F'), fixo(0, 0, 90)), (rot('G'), fixo(0, 0, 0))], cam=dict(c=(180, 150, 90), az=-58, el=26, d=1.6),
         marcas=[('F', 'F_lamina_01', -180, -120), ('G', 'G_face', -160, 110)],
         setas=[((180, 150, 105), (180, 150, 35))]),
    # ---- alavanca
    dict(id='bracos', grupos=dict(lever=(0, 0, -197)),
         novo=[(rot('H'), lambda n, ob: (0, {'esq_ext': -14, 'esq_int': 0, 'dir_int': 0, 'dir_ext': 14}[ob['sub']], 0)),
               (rot('L'), lambda n, ob: (0, -16 if 'esq' in n else -22, -197)), (rot('K'), fixo(0, -20, -197))],
         cam=dict(c=(520, 150, 45), az=-58, el=42, d=3.0),
         marcas=[('H', 'H_braco_esq_ext', 120, 140), ('H', 'H_braco_dir_ext', 190, -70), ('L', 'L_pino_esq', -170, 60),
                 ('L', 'L_pino_dir', 90, -130), ('K', 'K_eixo', -190, -90)],
         setas=['H_braco_esq_ext', 'H_braco_dir_ext']),
    dict(id='travessa', grupos=dict(lever=(0, 0, -197)), feito=rot('H'),
         novo=[(rot('I'), fixo(0, 0, 150)), (PARAF_I, lado(140))], cam=CAM_ALAV,
         marcas=[('I', 'I_travessa', 150, -80), ('W2', 'W2_braço_em_travessa_I_62', -40, 160)],
         setas=['I_travessa']),
    dict(id='empunhadura', grupos=dict(lever=(0, 0, -197)), feito=ou(rot('H', 'I'), PARAF_I),
         novo=[(rot('J'), lambda n, ob: (0, 0, 80 if ob['sub'] == 'baixo' else 150)), (PARAF_J, fixo(0, 0, 250))],
         cam=dict(c=(560, 150, 110), az=-58, el=28, d=3.0),
         marcas=[('J', 'J_empunhadura_2', 190, -30), ('J', 'J_empunhadura_1', 210, 60), ('W2', 'W2_empunhadura_em_braço_65', -150, -70)],
         setas=['J_empunhadura_1']),
    # ---- bandeja
    dict(id='bandeja', grupos=dict(tray=(0, 0, -118)), novo=[(rot('P'), fixo(0, 0, 0)), (rot('S'), fixo(0, 0, 70))],
         cam=dict(c=(170, 150, 30), az=-62, el=42, d=1.5),
         marcas=[('P', 'P_bandeja', 250, 110), ('S', 'S_esquadro_1', -60, -150), ('S', 'S_esquadro_2', 170, -110),
                 ('S', 'S_esquadro_3', -250, -40), ('S', 'S_esquadro_4', -190, 130)],
         setas=['S_esquadro_1', 'S_esquadro_2', 'S_esquadro_3', 'S_esquadro_4']),
    # ---- montagem final
    dict(id='apoio', feito=EST_FEITA, novo=[(APOIO, fixo(0, 0, 0)), (PRATO, fixo(0, 0, 190))], cam=dict(c=(380, 150, 230), az=-24, el=26, d=3.3), retalho=True,
         marcas=[('Q', (300, 120, 145), 250, -50), ('sobra', (325, 190, 127), 230, 70),
                 ('F+G', 'F_lamina_01', -170, -110)],
         setas=[((180, 150, 345), (180, 150, 295))]),
    dict(id='alavanca', feito=ou(EST_FEITA, APOIO, PRATO), novo=[(ALAVANCA, fixo(0, 0, 230)), (PILHA, fixo(0, 0, 0))],
         retalho=True, pilha_alav=True, cam=dict(c=(420, 150, 290), az=-142, el=22, d=2.0, lens=34),
         marcas=[('H', 'H_braco_esq_ext', -40, -130), ('J', 'J_empunhadura_2', 60, -110), ('pilha', (450, 40, 160), 150, 190)],
         setas=[((560, 30, 420), (560, 30, 300)), ((940, 150, 500), (940, 150, 380))]),
    dict(id='pinos', feito=ou(EST_FEITA, APOIO, PRATO, ALAVANCA, PILHA), retalho=True, pilha_alav=True,
         novo=[(rot('L'), lado(190)), (rot('M'), fixo(0, 0, 215))], cam=dict(c=(400, 150, 200), az=-142, el=17, d=1.55, lens=34),
         marcas=[('L', 'L_pino_esq', -150, 90), ('M', 'M_arruela_1', 100, -110), ('M', 'M_arruela_4', -110, -100)],
         setas=['L_pino_esq', ((140, 20.5, 450), (140, 20.5, 390)), ((140, 279.5, 450), (140, 279.5, 390))]),
    dict(id='eixok', feito=ou(EST_FEITA, APOIO, PRATO, ALAVANCA, PILHA, rot('L', 'M')), retalho=True, pilha_alav=True,
         novo=[(rot('K'), fixo(0, 330, 0))], cam=dict(c=(400, 150, 200), az=142, el=17, d=1.55, lens=34),
         marcas=[('K', 'K_eixo', -60, 140), ('D2', (180, 300, 242), -190, -130)],
         setas=['K_eixo']),
    dict(id='travas', feito=ou(EST_FEITA, APOIO, PRATO, ALAVANCA, PILHA, rot('L', 'M', 'K')), retalho=True, pilha_alav=True,
         novo=[(pref('N_trava_dir'), fixo(0, 120, 0)), (pref('W3_trava_dir'), fixo(0, 160, 0))],
         cam=dict(c=(400, 150, 200), az=142, el=17, d=1.55, lens=34),
         marcas=[('N', 'N_trava_dir', 150, -120), ('W3', 'W3_trava_dir', 190, 60)],
         setas=['N_trava_dir']),
    dict(id='teste', tudo=True, theta=R.TH_OPEN, cam=dict(c=(420, 150, 520), az=-48, el=15, d=4.6, lens=55),
         marcas=[('E', 'E_encosto_1', -200, 40)], arco=True),
]


def main():
    S = R.build_scene()
    R.setup_render()
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = W, H
    objs = S['objs']
    # sobra de compensado de 18 mm que, com o calço de 18 mm por cima, apoia o prato na montagem
    bm = bmesh.new()
    pg.box(bm, (85, 325), (75, 225), (118, 136))
    pg.finish_bm(bm)
    ret = pg._bm_to_obj(bm, 'retalho', Vector((205, 150, 127)), S['C']['Quadro'])
    bm.free()
    ret.data.materials.append(objs['G_face'].data.materials[0])
    for k, v in (('label', 'retalho'), ('sub', ''), ('group', 'frame'), ('kind', 'apoio'), ('mat', 'mdf_dark')):
        ret[k] = v
    objs['retalho'] = ret
    # pilha de 79 mm (livros, revistas ou sobras) que deixa a alavanca na horizontal, na altura dos pinos
    bm = bmesh.new()
    pg.box(bm, (335, 622), (28, 272), (118, 146))
    pg.box(bm, (342, 615), (22, 278), (146, 175))
    pg.box(bm, (330, 620), (32, 268), (175, 197))
    pg.finish_bm(bm)
    pil = pg._bm_to_obj(bm, 'pilha_alav', Vector((476, 150, 157)), S['C']['Quadro'])
    bm.free()
    pil.data.materials.append(S['M']['lino'])
    for k, v in (('label', 'pilha_alav'), ('sub', ''), ('group', 'frame'), ('kind', 'apoio'), ('mat', 'lino')):
        pil[k] = v
    objs['pilha_alav'] = pil
    claro = R.mat_plain('Ja_montado', R.srgb('#bdb4a6'), 0.85)
    orig = {n: ob.location.copy() for n, ob in objs.items()}
    mats = {n: ob.data.materials[0] for n, ob in objs.items()}
    cam = R.camera('Cam_guia', S['C']['Estudio'], (3, -3, 2), (0, 0, 0), 70)
    sc.camera = cam
    dados = {}
    if os.path.exists(os.path.join(OUT, 'passos.json')):       # mantém os passos que não foram refeitos
        dados = json.load(open(os.path.join(OUT, 'passos.json'), encoding='utf-8'))

    def centro(ob):
        vs = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
        return sum(vs, Vector()) / 8.0

    def proj(p):
        v = world_to_camera_view(sc, cam, Vector(p))
        return [round(v.x * W, 1), round((1.0 - v.y) * H, 1)]

    for ps in PASSOS:
        pid = ps['id']
        if ONLY and pid not in ONLY:
            continue
        # posição de repouso
        for n, ob in objs.items():
            ob.location = orig[n]
        g = ps.get('grupos', {})
        th = ps.get('theta', 0.0)
        R.set_pose(S, th, 0.0)
        S['gpl'].location += Vector(g.get('platen', (0, 0, 0))) * U
        S['gtr'].location += Vector(g.get('tray', (0, 0, 0))) * U
        S['piv'].location = (Vector(PIV) + Vector(g.get('lever', (0, 0, 0)))) * U
        R.bench_layout(S, False)
        bpy.context.view_layer.update()
        desloc = {}
        for n, ob in objs.items():
            ob.data.materials[0] = mats[n]
            if ps.get('explodida'):
                vis, off = n not in EXTRAS, R.explode_offset(ob)
            elif ps.get('tudo'):
                vis, off = ob['kind'] != 'pilha' and n not in EXTRAS, (0, 0, 0)
            else:
                vis, off = False, (0, 0, 0)
                if ps.get('feito') and ps['feito'](n, ob):
                    vis = True
                    if ob['kind'] in ('peca', 'apoio'):
                        ob.data.materials[0] = claro
                for selec, f in ps.get('novo', []):
                    if selec(n, ob):
                        vis, off = True, f(n, ob)
                        ob.data.materials[0] = mats[n]
                if n in EXTRAS and not ps.get(n):
                    vis = False
            ob.hide_render = not vis
            desloc[n] = Vector(off)
        for n, ob in objs.items():
            ob.location = orig[n] + desloc[n] * U
        # câmera e luz
        c = ps['cam']
        alvo = Vector(R.mmv(*c['c']))
        cam.location = Vector(R.sph(alvo, c['az'], c['el'], c['d']))
        R.look_at(cam, alvo)
        cam.data.lens = c.get('lens', 70)
        R.place_cyc(S['cyc'], cam.location, alvo, 0.0)
        k = max(1.0, c['d'] / 3.0)
        L = S['lights']
        for nm_, e0 in R.LIGHT_E.items():
            L[nm_].data.energy = e0 * k * k
        R.place_light(L['key'], alvo, cam.location, 55, 42, 3.0 * k)
        R.place_light(L['fill'], alvo, cam.location, -75, 18, 3.8 * k)
        R.place_light(L['rim'], alvo, cam.location, 165, 38, 2.7 * k)
        R.place_light(L['top'], alvo, cam.location, 10, 80, 3.2 * k)
        bpy.context.view_layer.update()

        def ponto(a):
            return centro(objs[a]) if isinstance(a, str) else Vector(R.mmv(*a))

        marcas = []
        col = {'E': [], 'D': []}
        for m in ps.get('marcas', []):
            x, y = proj(ponto(m[1]))
            if len(m) == 3:                     # marca em coluna, à esquerda (E) ou à direita (D) da imagem
                col[m[2]].append(dict(t=m[0], x=x, y=y))
            else:
                marcas.append(dict(t=m[0], x=x, y=y, lx=round(x + m[2], 1), ly=round(y + m[3], 1)))
        for ladoc, lst in col.items():
            lst.sort(key=lambda d: d['y'])
            for i, d in enumerate(lst):
                d['lx'] = 150 if ladoc == 'E' else W - 150
                d['ly'] = round(70 + (H - 140) * (i + 0.5) / len(lst), 1)
                marcas.append(d)
        setas = []
        for s in ps.get('setas', []):
            if isinstance(s, str):
                p1 = centro(objs[s])
                p0 = p1 - desloc[s] * U           # lugar final
                a, b = p1 + (p0 - p1) * 0.12, p1 + (p0 - p1) * 0.72
            else:
                a, b = Vector(R.mmv(*s[0])), Vector(R.mmv(*s[1]))
            setas.append(proj(a) + proj(b))
        arco = []
        if ps.get('arco'):
            for i in range(0, 15):
                t = math.radians(R.TH_OPEN * i / 14.0)
                arco.append(proj(R.mmv(PIV[0] + 800 * math.cos(t), 150, PIV[2] + 800 * math.sin(t))))
        dados[pid] = dict(img='passo-%s.webp' % pid, w=W, h=H, marcas=marcas, setas=setas, arco=arco)
        if not SO_JSON:
            sc.render.filepath = os.path.join(OUT, 'passo-%s.png' % pid)
            bpy.ops.render.render(write_still=True)
            R.log('render', pid)
    json.dump(dados, open(os.path.join(OUT, 'passos.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    R.log('passos.json', len(dados))


if __name__ == '__main__':
    main()
