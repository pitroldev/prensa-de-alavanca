# -*- coding: utf-8 -*-
"""
Geometria da Prensa de alavanca R3, gerada a partir de spec/prensa-r3-geometria.json.

Sistema do conjunto (mm): X para a frente (lado da empunhadura), Y para a direita de quem
opera, Z para cima a partir da bancada. Tudo é construído em mm e convertido para metros
(U = 0,001) ao instanciar no Blender.

Grupos e movimento
  frame   fixo.
  lever   gira em torno do eixo Y por (X 140, Z 242); theta > 0 levanta a empunhadura.
  platen  pendurado no eixo K, só translada: dX = 40 (cos theta - 1), dZ = 40 sen theta.
  tray    desliza em X (curso 0 = encostada no batente O; 252 = toda na mesa de entrada).
  Os calços Q ficam presos sob a face G (grupo platen): pilha = bandeja + matriz + papel + feltro + calços.

Parâmetros de build():
  s       encolhimento de colisão (mm): caixas e cilindros encolhem s por face, furos crescem
          s no raio. 0 para render e massas.
  stack   dict(calcos=[...], matriz, papel, feltro) (mm). Ver STACK_PADRAO.
  detail  True = chanfros nos pinos, fenda Phillips nos parafusos (dentro do envelope).
  bevel   raio do chanfro das arestas do compensado (mm), só render.
"""
import bpy, bmesh, json, math, os, re
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT3D = os.path.normpath(os.path.join(HERE, '..'))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))
SPEC_PATH = os.path.join(ROOT, 'spec', 'prensa-r3-geometria.json')
U = 0.001

# densidades (kg/m³). As três primeiras vêm da tarefa; as outras são premissas.
DENS = {'ply': 600.0, 'mdf': 750.0, 'steel': 7850.0,
        'felt': 300.0,     # feltro de lã (premissa)
        'paper': 900.0}    # papel de gravura 0,3 mm ≈ 270 g/m² (premissa)

# Dimensões NÃO definidas no JSON (premissas, citadas no relatório)
ASSUME = {
    'W1_cabeca_d': 9.0, 'W2_cabeca_d': 10.0, 'W3_cabeca_d': 9.0, 'W3_cabeca_h': 3.2,
    'ponta_conica_mm': 2.5,
    'N_furo_d': 7.0,
    'matriz': 'bloco de linóleo/MDF 9 mm, densidade do MDF',
    'feltro_pos': 'feltro 240 × 180 centrado na matriz (X 60–300, Y 60–240), igual à face G',
    'feltro_densidade_kg_m3': DENS['felt'], 'papel_densidade_kg_m3': DENS['paper'],
}

STACK_PADRAO = dict(calcos=[18.0], matriz=9.0, papel=0.3, feltro=3.0)


def load_spec(path=SPEC_PATH):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


# ----------------------------------------------------------------------------
# cinemática
# ----------------------------------------------------------------------------
def stack_height(st=None):
    st = st or STACK_PADRAO
    return 6.0 + sum(st['calcos']) + st['matriz'] + st['papel'] + st['feltro']


def theta_contact(spec, st=None):
    """theta em que a face G encosta no topo da pilha."""
    gap = spec['stack']['gap_at_theta0']
    R = spec['lever']['rod_radius']
    return math.degrees(math.asin((stack_height(st) - gap) / R))


def platen_offset(spec, theta):
    R = spec['lever']['rod_radius']
    t = math.radians(theta)
    return R * (math.cos(t) - 1.0), R * math.sin(t)


def pivot_point(spec):
    pv = spec['lever']['pivot_axis']
    return Vector((pv['X'], 150.0, pv['Z']))


def lever_matrix(spec, theta):
    """Matriz (mm, mundo) da alavanca: theta > 0 = empunhadura sobe."""
    c = pivot_point(spec)
    return Matrix.Translation(c) @ Matrix.Rotation(math.radians(-theta), 4, 'Y') @ Matrix.Translation(-c)


def platen_matrix(spec, theta):
    dx, dz = platen_offset(spec, theta)
    return Matrix.Translation((dx, 0.0, dz))


def tray_matrix(travel):
    return Matrix.Translation((travel, 0.0, 0.0))


def group_matrix(spec, group, theta=0.0, travel=0.0):
    if group == 'lever':
        return lever_matrix(spec, theta)
    if group == 'platen':
        return platen_matrix(spec, theta)
    if group == 'tray':
        return tray_matrix(travel)
    return Matrix.Identity(4)


# ----------------------------------------------------------------------------
# primitivas bmesh (mm, coordenadas do conjunto)
# ----------------------------------------------------------------------------
FRAME = {'X': (0, 1, 2), 'Y': (1, 0, 2), 'Z': (2, 0, 1)}  # (eixo, e1, e2)


def nseg(r, lo=32, hi=256, step=0.4):
    n = int(2 * math.pi * r / step)
    n = max(lo, min(hi, n))
    return n + (n % 2)


def _pt(axis, a, c, u, v):
    ia, i1, i2 = FRAME[axis]
    p = [0.0, 0.0, 0.0]
    p[ia] = a
    p[i1] = c[0] + u
    p[i2] = c[1] + v
    return p


def lathe(bm, axis, c, prof, n=None, theta0=0.0, closed=False):
    """Sólido de revolução. prof = [(a, r), ...]; pontos com r=0 viram polos."""
    if n is None:
        n = nseg(max(r for a, r in prof))
    rings = []
    for a, r in prof:
        if r <= 1e-9:
            rings.append([bm.verts.new(_pt(axis, a, c, 0, 0))])
        else:
            rings.append([bm.verts.new(_pt(axis, a, c, r * math.cos(theta0 + 2 * math.pi * k / n),
                                           r * math.sin(theta0 + 2 * math.pi * k / n))) for k in range(n)])
    m = len(rings)
    pairs = [(i, i + 1) for i in range(m - 1)]
    if closed:
        pairs.append((m - 1, 0))
    for i, j in pairs:
        A, B = rings[i], rings[j]
        if len(A) == 1 and len(B) == 1:
            continue
        if len(A) == 1:
            for k in range(n):
                bm.faces.new((A[0], B[k], B[(k + 1) % n]))
        elif len(B) == 1:
            for k in range(n):
                bm.faces.new((A[k], A[(k + 1) % n], B[0]))
        else:
            for k in range(n):
                bm.faces.new((A[k], A[(k + 1) % n], B[(k + 1) % n], B[k]))


def lathe_ngon_caps(bm, axis, c, r, a0, a1, n=None):
    """Cilindro com tampas em n-gon (melhor para bevel)."""
    n = n or nseg(r)
    b = [bm.verts.new(_pt(axis, a0, c, r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n))) for k in range(n)]
    t = [bm.verts.new(_pt(axis, a1, c, r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n))) for k in range(n)]
    bm.faces.new(b[::-1])
    bm.faces.new(t)
    for k in range(n):
        bm.faces.new((b[k], b[(k + 1) % n], t[(k + 1) % n], t[k]))


def prism(bm, axis, c, pts, a0, a1):
    bot = [bm.verts.new(_pt(axis, a0, c, u, v)) for u, v in pts]
    top = [bm.verts.new(_pt(axis, a1, c, u, v)) for u, v in pts]
    n = len(pts)
    bm.faces.new(bot[::-1])
    bm.faces.new(top)
    for k in range(n):
        bm.faces.new((bot[k], bot[(k + 1) % n], top[(k + 1) % n], top[k]))


def box(bm, X, Y, Z, s=0.0):
    x0, x1 = X[0] + s, X[1] - s
    y0, y1 = Y[0] + s, Y[1] - s
    z0, z1 = Z[0] + s, Z[1] - s
    prism(bm, 'Z', (0, 0), [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], z0, z1)


def tube(bm, axis, c, ro, ri, a0, a1, s=0.0, n=None):
    lo, hi = min(a0, a1) + s, max(a0, a1) - s
    lathe(bm, axis, c, [(lo, ri + s), (lo, ro - s), (hi, ro - s), (hi, ri + s)], n=n or nseg(ro), closed=True)


def finish_bm(bm):
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def bevel_all(bm, w, segs=3):
    if w <= 0:
        return
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=w, offset_type='OFFSET', segments=segs,
                    profile=0.5, affect='EDGES', clamp_overlap=True)


def hole_cut(cbm, axis, c, d, a_lo, a_hi, s, ext=1.0):
    r = d / 2 + s
    lathe(cbm, axis, c, [(a_lo - ext, 0), (a_lo - ext, r), (a_hi + ext, r), (a_hi + ext, 0)], n=nseg(r))


# ----------------------------------------------------------------------------
# peças
# ----------------------------------------------------------------------------
def part(name, label, mat, dens, group, bm, cut=None, kind='peca', sub='', meta=None):
    return dict(name=name, label=label, mat=mat, dens=dens, group=group, bm=bm, cut=cut, kind=kind,
                sub=sub, meta=meta or {})


def ply_mat(bx):
    """material de compensado: eixo da espessura (menor dimensão) e da fibra (maior)."""
    dims = {'X': bx['X'][1] - bx['X'][0], 'Y': bx['Y'][1] - bx['Y'][0], 'Z': bx['Z'][1] - bx['Z'][0]}
    order = sorted(dims, key=lambda k: dims[k])
    return 'ply_%s_%s' % (order[0], order[2])


def wood_box(name, label, bx, s, bevel, group, holes=(), dens='ply', mat=None, sub='', bevel_scale=1.0):
    bm = bmesh.new()
    box(bm, bx['X'], bx['Y'], bx['Z'], s)
    finish_bm(bm)
    bevel_all(bm, bevel * bevel_scale)
    cut = None
    if holes:
        cut = bmesh.new()
        for h in holes:
            ax = h['axis']
            lo, hi = bx[ax]
            hole_cut(cut, ax, (h['X'], h['Z']), h['d'], lo, hi, s)
    return part(name, label, mat or ply_mat(bx), dens, group, bm, cut=cut, sub=sub,
                meta=dict(box=[list(bx['X']), list(bx['Y']), list(bx['Z'])]))


def rod(name, label, cy, s, detail, mat, dens, group, kind='ferragem', ngon=False, bevel=0.0, sub=''):
    ax = cy['axis']
    c = (cy['X'], cy['Z'])
    r = cy['d'] / 2 - s
    lo, hi = cy['Y'][0] + s, cy['Y'][1] - s
    bm = bmesh.new()
    if ngon:
        lathe_ngon_caps(bm, ax, c, r, lo, hi, n=nseg(r, hi=256))
        finish_bm(bm)
        if bevel > 0:
            es = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(60)]
            bmesh.ops.bevel(bm, geom=es, offset=bevel, segments=3, profile=0.5, affect='EDGES', clamp_overlap=True)
    else:
        ch = 0.8 if detail else 0.0
        lathe(bm, ax, c, [(lo, 0), (lo, r - ch), (lo + ch, r), (hi - ch, r), (hi, r - ch), (hi, 0)], n=nseg(cy['d'] / 2))
        finish_bm(bm)
    return part(name, label, mat, dens, group, bm, kind=kind, sub=sub, meta=dict(axis=ax, c=c, a=(lo, hi), d=cy['d']))


def washer(name, label, axis, c, od, idd, a0, a1, s, group, mat='zinc', hole_off=None):
    bm = bmesh.new()
    if idd:
        tube(bm, axis, c, od / 2, idd / 2, a0, a1, s)
    else:
        lo, hi = min(a0, a1) + s, max(a0, a1) - s
        lathe(bm, axis, c, [(lo, 0), (lo, od / 2 - s), (hi, od / 2 - s), (hi, 0)], n=nseg(od / 2))
    finish_bm(bm)
    return part(name, label, mat, 'steel', group, bm, kind='ferragem', meta=dict(axis=axis, c=c, a=(min(a0, a1), max(a0, a1))))


def screw(name, label, axis, c, a_face, g, L, d, D, s, detail, group, recess=0.0, pan=False, head_h=3.2,
          recess_rot=0.0, sub=''):
    """Parafuso para madeira. a_face = face onde entra; g = +1/-1 = sentido para dentro.
    Cabeça chata 90° (comprimento total L, topo da cabeça em a_face + g*recess) ou
    cabeça panela (pan=True: cabeça para fora da face, haste de comprimento L sob a cabeça)."""
    r = d / 2 - s
    R = D / 2 - s
    tip = ASSUME['ponta_conica_mm']
    if pan:
        a0 = a_face - g * head_h
        prof_t = [(s, 0), (s, R - 0.9), (0.9, R), (head_h - s, R), (head_h - s, r), (head_h + L - tip, r),
                  (head_h + L - s, 0.35), (head_h + L - s, 0)]
    else:
        a0 = a_face + g * recess
        hd = (D - d) / 2
        prof_t = [(s, 0), (s, R), (hd, r), (L - tip, r), (L - s, 0.35), (L - s, 0)]
    prof = [(a0 + g * t, rr) for t, rr in prof_t]
    bm = bmesh.new()
    lathe(bm, axis, c, prof, n=nseg(D / 2, lo=24, hi=64, step=0.8))
    finish_bm(bm)
    cut = None
    if detail:
        cut = bmesh.new()
        A_, B_ = 0.30 * D, 0.06 * D
        pts = [(A_, B_), (B_, B_), (B_, A_), (-B_, A_), (-B_, B_), (-A_, B_), (-A_, -B_), (-B_, -B_), (-B_, -A_),
               (B_, -A_), (B_, -B_), (A_, -B_)]
        a = math.radians(recess_rot)
        pts = [(u * math.cos(a) - v * math.sin(a), u * math.sin(a) + v * math.cos(a)) for u, v in pts]
        lo, hi = sorted([a0 - g * 1.0, a0 + g * 0.22 * D])
        prism(cut, axis, c, pts, lo, hi)
        finish_bm(cut)
    return part(name, label, 'zinc_yellow' if label in ('W1', 'W2') else 'zinc', 'steel', group, bm, cut=cut,
                kind='parafuso', sub=sub, meta=dict(axis=axis, c=c, a=sorted([a0, a0 + g * (L + (head_h if pan else 0))])))


# ----------------------------------------------------------------------------
# montagem
# ----------------------------------------------------------------------------
def build(spec, s=0.0, stack=None, detail=False, bevel=0.0, with_stack=True, screws=True):
    st = stack or STACK_PADRAO
    P = spec['parts']
    H = spec['hardware']
    parts = []
    LR = ('esq', 'dir')

    # ================= frame
    for i, bx in enumerate(P['A']['boxes']):
        parts.append(wood_box('A_longarina_' + LR[i], 'A', bx, s, bevel, 'frame', sub=LR[i]))
    for i, bx in enumerate(P['B']['boxes']):
        parts.append(wood_box('B_travessa_%02d' % (i + 1), 'B', bx, s, bevel, 'frame', sub='X%d' % bx['X'][0]))
    parts.append(wood_box('C_tampo', 'C', P['C']['box'], s, bevel, 'frame'))
    for i, bx in enumerate(P['D']['boxes']):
        holes = [h for h in P['D']['holes'] if h['id'] == 'D1' or (h['id'] == 'D2' and bx['Y'][0] > 150)]
        parts.append(wood_box('D_torre_' + LR[i], 'D', bx, s, bevel, 'frame', holes=holes, sub=LR[i]))
    for i, bx in enumerate(P['E']['boxes']):
        parts.append(wood_box('E_encosto_%d' % (i + 1), 'E', bx, s, bevel, 'frame'))
    parts.append(wood_box('O_batente', 'O', P['O']['box'], s, bevel, 'frame'))
    for i, cy in enumerate(H['L']['cyls']):
        parts.append(rod('L_pino_' + LR[i], 'L', cy, s, detail, 'steel_bright', 'steel', 'frame', sub=LR[i]))
    for i, cy in enumerate(H['M']['cyls']):
        parts.append(washer('M_arruela_%d' % (i + 1), 'M', 'Y', (cy['X'], cy['Z']), cy['d'], cy['bore'], cy['Y'][0], cy['Y'][1], s, 'frame'))
    w3 = H['W3']
    mw = re.search(r'(\d+(?:,\d+)?)\s*[×x]\s*(\d+)', w3['name'])
    W3_L = float(mw.group(2)) if mw else 16.0      # "4,5 × 16" -> 16 mm sob a cabeça
    for i, dsk in enumerate(H['N']['discs']):
        parts.append(washer('N_trava_' + LR[i], 'N', 'Y', (dsk['X'], dsk['Z']), dsk['d'], ASSUME['N_furo_d'],
                            dsk['Y'][0], dsk['Y'][1], s, 'frame'))
        if screws:
            # W3 (4,5 × 25, cabeça panela) pelo centro da trava, entrando na torre
            out_face = dsk['Y'][0] if i == 0 else dsk['Y'][1]
            g = 1 if i == 0 else -1
            parts.append(screw('W3_trava_' + LR[i], 'W3', 'Y', (dsk['X'], dsk['Z']), out_face, g, W3_L, 4.5,
                               ASSUME['W3_cabeca_d'], s, detail, 'frame', pan=True, head_h=ASSUME['W3_cabeca_h'],
                               recess_rot=20 + 30 * i))

    # ================= lever
    for i, bx in enumerate(P['H']['boxes']):
        nm = ['esq_ext', 'esq_int', 'dir_int', 'dir_ext'][i]
        parts.append(wood_box('H_braco_' + nm, 'H', bx, s, bevel, 'lever', holes=P['H']['holes'], sub=nm))
    parts.append(wood_box('I_travessa', 'I', P['I']['box'], s, bevel, 'lever'))
    for i, bx in enumerate(P['J']['boxes']):
        # barra de compensado deitada; arestas quebradas com lixa (chanfro maior no render)
        parts.append(wood_box('J_empunhadura_%d' % (i + 1), 'J', bx, s, bevel, 'lever', bevel_scale=2.5,
                              sub=('baixo', 'cima')[i]))

    # ================= platen
    for i, bx in enumerate(P['F']['boxes']):
        parts.append(wood_box('F_lamina_%02d' % (i + 1), 'F', bx, s, bevel, 'platen', holes=P['F']['holes']))
    parts.append(wood_box('G_face', 'G', P['G']['box'], s, bevel, 'platen'))
    parts.append(rod('K_eixo', 'K', H['K']['cyl'], s, detail, 'steel_bright', 'steel', 'platen'))

    # ================= parafusos W1, W2
    if screws:
        k = 0
        for label, spec_w, D, L, d in (('W1', H['W1'], ASSUME['W1_cabeca_d'], 50.0, 4.5),
                                       ('W2', H['W2'], ASSUME['W2_cabeca_d'], 70.0, 5.0)):
            for uso, pos in spec_w['positions'].items():
                grp = 'lever' if uso in ('empunhadura', 'braço_em_travessa_I', 'empunhadura_em_braço') else 'frame'
                if 'at_XY' in pos:
                    for (x, y) in pos['at_XY']:
                        k += 1
                        parts.append(screw('%s_%s_%d' % (label, uso, k), label, 'Z', (x, y), pos['from_Z'], -1, L, d, D, s,
                                           detail, grp, recess_rot=(37 * k) % 90, sub=uso))
                elif pos['axis'] == 'Y':
                    for yf in pos['from_Y']:
                        g = 1 if yf < 150 else -1
                        for x in pos['at_X']:
                            for z in pos['at_Z']:
                                k += 1
                                parts.append(screw('%s_%s_%d' % (label, uso, k), label, 'Y', (x, z), yf, g, L, d, D, s,
                                                   detail, grp, recess_rot=(37 * k) % 90, sub=uso))
                else:
                    zf = pos['from_Z']
                    rec = 1.0 if 'abaixo' in pos.get('cabeça', '') else 0.0
                    for x in pos['at_X']:
                        for y in pos['at_Y']:
                            k += 1
                            parts.append(screw('%s_%s_%d' % (label, uso, k), label, 'Z', (x, y), zf, -1, L, d, D, s,
                                               detail, grp, recess=rec, recess_rot=(37 * k) % 90, sub=uso))

    # ================= calços Q: chapas de MDF presas sob a face G (grupo platen), empilhadas para baixo
    gz = P['G']['box']['Z'][0]
    qb = P['Q']['box_exemplo']
    z = gz
    for i, hq in enumerate(st['calcos']):
        bx = dict(X=qb['X'], Y=qb['Y'], Z=[z - hq, z])
        parts.append(wood_box('Q_calco_%d_%smm' % (i + 1, ('%g' % hq)), 'Q', bx, s, bevel * (1 if hq >= 18 else 0.4),
                              'platen', dens='mdf', mat='mdf'))
        z -= hq
    # ================= bandeja (sempre sobre o tampo) + pilha
    pb = P['P']['box']
    z = pb['Z'][0]
    bxP = dict(X=pb['X'], Y=pb['Y'], Z=[z, z + 6.0])
    parts.append(wood_box('P_bandeja', 'P', bxP, s, bevel * 0.5, 'tray', dens='mdf', mat='mdf'))
    for i, sp in enumerate(P['S']['strips']):
        b = sp['box']
        parts.append(wood_box('S_esquadro_%d' % (i + 1), 'S', b, s, bevel * 0.3, 'tray', dens='mdf', mat='mdf_dark', sub=sp['fn']))
    if with_stack:
        zt = z + 6.0
        bm_ = dict(X=[75.0, 285.0], Y=[76.0, 224.0], Z=[zt, zt + st['matriz']])
        parts.append(wood_box('X_matriz', 'matriz', bm_, s, bevel * 0.5, 'tray', dens='mdf', mat='lino'))
        zt += st['matriz']
        bpap = dict(X=[31.5, 328.5], Y=[45.0, 255.0], Z=[zt, zt + st['papel']])
        parts.append(wood_box('X_papel', 'papel', bpap, s, 0.0, 'tray', dens='paper', mat='paper'))
        zt += st['papel']
        bR = dict(X=[60.0, 300.0], Y=[60.0, 240.0], Z=[zt, zt + st['feltro']])
        parts.append(wood_box('R_feltro', 'R', bR, s, bevel * 0.6, 'tray', dens='felt', mat='felt'))

    for p in parts:
        if p['cut'] is not None:
            finish_bm(p['cut'])
        p['kind'] = p['kind'] if p['label'] not in ('matriz', 'papel', 'R') else 'pilha'
    return parts


# ----------------------------------------------------------------------------
# instanciação no Blender
# ----------------------------------------------------------------------------
def _bm_to_obj(bm, name, center, coll):
    bm2 = bm.copy()
    bmesh.ops.translate(bm2, verts=bm2.verts, vec=-center)
    bmesh.ops.scale(bm2, verts=bm2.verts, vec=(U, U, U))
    me = bpy.data.meshes.new(name)
    bm2.to_mesh(me)
    bm2.free()
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    ob.location = center * U
    return ob


def instantiate(parts, coll, smooth_angle=35.0, solver='EXACT'):
    objs = {}
    helpers = []
    for p in parts:
        bm = p['bm']
        vs = [v.co for v in bm.verts]
        mn = Vector((min(v.x for v in vs), min(v.y for v in vs), min(v.z for v in vs)))
        mx = Vector((max(v.x for v in vs), max(v.y for v in vs), max(v.z for v in vs)))
        center = (mn + mx) * 0.5
        ob = _bm_to_obj(bm, p['name'], center, coll)
        if p['cut'] is not None and len(p['cut'].verts):
            co = _bm_to_obj(p['cut'], p['name'] + '__cut', center, coll)
            co.display_type = 'WIRE'
            helpers.append(co)
            m = ob.modifiers.new('furos', 'BOOLEAN')
            m.operation = 'DIFFERENCE'
            m.solver = solver
            m.object = co
        for k in ('label', 'group', 'mat', 'dens', 'kind', 'sub'):
            ob[k] = p[k]
        objs[p['name']] = ob
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    for name, ob in objs.items():
        if len(ob.modifiers):
            ev = ob.evaluated_get(dg)
            me2 = bpy.data.meshes.new_from_object(ev)
            old = ob.data
            ob.modifiers.clear()
            ob.data = me2
            me2.name = name
            bpy.data.meshes.remove(old)
    for h in helpers:
        me = h.data
        bpy.data.objects.remove(h)
        bpy.data.meshes.remove(me)
    if smooth_angle:
        for ob in objs.values():
            ob.data.shade_smooth()
            ob.data.set_sharp_from_angle(angle=math.radians(smooth_angle))
    return objs
