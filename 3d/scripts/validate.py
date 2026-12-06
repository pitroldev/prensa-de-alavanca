# -*- coding: utf-8 -*-
"""
Validação geométrica da Prensa de alavanca R3.

  blender -b --factory-startup -P validate.py -- [--step 1.0]

Saídas: ../out/validacao.json e ../out/validacao.txt

Método
  * Geometria de colisão = a mesma do render, sem chanfros, encolhida s mm (caixas e cilindros
    -s por face, furos +s no raio). s = 0,05 detecta; faces que só se encostam (colagens,
    batentes, pinos nos furos) não contam. Cada par detectado é medido de novo com s = 0
    (volume da interseção booleana EXACT) e classificado: contato esperado ou interferência.
  * Teste de par: BVHTree.overlap (triângulo × triângulo) + teste de contenção (paridade de raio).
  * Varredura: theta de theta_min a theta_open (passo --step, padrão 1°), o prato acompanha
    (dX = 40 (cos theta − 1), dZ = 40 sen theta). Batentes refinados por bisseção com s = 0,05
    e 0,025 e extrapolados para folga zero: theta0 = 2·theta(0,025) − theta(0,05).
  * Folgas: distância mínima vértice→superfície (BVHTree.find_nearest) entre malhas nominais,
    conferida com a conta analítica das caixas da spec.
  * Massas: volume e centroide das malhas nominais (com os furos) × densidade.
"""
import sys, os, json, math, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, bmesh
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
import prensa_geom as pg

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
STEP = float(argv[argv.index('--step') + 1]) if '--step' in argv else 1.0
OUT = os.path.join(pg.ROOT3D, 'out')
os.makedirs(OUT, exist_ok=True)
SPEC = pg.load_spec()
LEV = SPEC['lever']
TH_MIN, TH_OPEN = LEV['theta_min_deg'], LEV['theta_open_deg']
TRAVEL = SPEC['parts']['P']['travel_X']
TH_C = pg.theta_contact(SPEC)
STACK_TOP = 118.0 + pg.stack_height() - sum(pg.STACK_PADRAO['calcos'])   # topo do feltro (os calços vão no prato)
S_MAIN, S_HALF = 0.05, 0.025
T0 = time.time()


def log(*a):
    print('[val %6.1fs]' % (time.time() - T0), *a, flush=True)


def r2(x, nd=2):
    return None if x is None else round(float(x), nd)


# ----------------------------------------------------------------------------
class Body:
    def __init__(self, ob):
        self.name = ob.name
        for k in ('label', 'group', 'kind', 'dens', 'mat', 'sub'):
            setattr(self, k, ob[k])
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        bmesh.ops.triangulate(bm, faces=bm.faces)
        mw = ob.matrix_world
        self.V0 = np.array([tuple(mw @ v.co) for v in bm.verts], dtype=np.float64) / pg.U  # mm
        self.T = [tuple(v.index for v in f.verts) for f in bm.faces]
        self.Ta = np.array(self.T, dtype=np.int64)
        bm.free()
        self._cache = {}

    def verts(self, M=None):
        if M is None:
            return self.V0
        R = np.array(M.to_3x3())
        t = np.array(M.translation)
        return self.V0 @ R.T + t

    def bvh(self, M=None):
        key = None if M is None else tuple(round(x, 9) for row in M for x in row)
        if key in self._cache:
            return self._cache[key]
        V = self.verts(M)
        b = BVHTree.FromPolygons(V.tolist(), self.T, all_triangles=True)
        res = (b, (V.min(axis=0), V.max(axis=0), V[0].copy()), V)
        if len(self._cache) > 4:
            self._cache.clear()
        self._cache[key] = res
        return res

    def volume_centroid(self):
        V = self.V0
        a, b, c = V[self.Ta[:, 0]], V[self.Ta[:, 1]], V[self.Ta[:, 2]]
        det = np.einsum('ij,ij->i', a, np.cross(b, c))
        vol = det.sum() / 6.0
        cen = (det[:, None] * (a + b + c)).sum(axis=0) / (24.0 * vol)
        return abs(vol), cen


DIRS = [Vector((0.5773503, 0.5773503, 0.5773503)).normalized(), Vector((-0.31, 0.83, -0.46)).normalized()]


def inside(bvh, p):
    votes = 0
    for d in DIRS:
        o = Vector(p)
        n = 0
        last = None
        for _ in range(200):
            hit, nor, idx, dist = bvh.ray_cast(o, d)
            if hit is None:
                break
            if idx != last:
                n += 1
            last = idx
            o = hit + d * 1e-3
        votes += n % 2
    return votes == len(DIRS)


def aabb_hit(a, b, m=0.0):
    return bool(np.all(a[0] <= b[1] + m) and np.all(b[0] <= a[1] + m))


def collide(A, MA, B, MB):
    ta, aa, _ = A.bvh(MA)
    tb, ab, _ = B.bvh(MB)
    if not aabb_hit(aa, ab):
        return False
    if ta.overlap(tb):
        return True
    return inside(tb, aa[2]) or inside(ta, ab[2])


def intersection_info(A, B, MA=None, MB=None):
    """Volume (mm³) e caixa da interseção booleana EXACT entre dois corpos."""
    def mk(body, M, name):
        me = bpy.data.meshes.new(name)
        me.from_pydata(body.verts(M).tolist(), [], body.T)
        me.update()
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        return ob
    oa = mk(A, MA, '__ia')
    ob_ = mk(B, MB, '__ib')
    mod = oa.modifiers.new('x', 'BOOLEAN')
    mod.operation = 'INTERSECT'
    mod.solver = 'EXACT'
    mod.object = ob_
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(oa.evaluated_get(dg))
    bm = bmesh.new()
    bm.from_mesh(me)
    vol = abs(bm.calc_volume()) if len(bm.faces) else 0.0
    bb = None
    if len(bm.verts):
        co = np.array([tuple(v.co) for v in bm.verts])
        bb = [co.min(axis=0).round(2).tolist(), co.max(axis=0).round(2).tolist()]
    bm.free()
    for o in (oa, ob_):
        m = o.data
        bpy.data.objects.remove(o)
        bpy.data.meshes.remove(m)
    bpy.data.meshes.remove(me)
    return vol, bb


SAMPLE_STEP = 2.0  # mm entre pontos amostrados nas faces


def surface_samples(body):
    """pontos sobre a superfície (vértices + grade baricêntrica em cada triângulo), coordenadas locais."""
    if getattr(body, '_samples', None) is not None:
        return body._samples
    V = body.V0
    pts = [V]
    for (i, j, k) in body.T:
        a, b, c = V[i], V[j], V[k]
        L = max(np.linalg.norm(b - a), np.linalg.norm(c - b), np.linalg.norm(a - c))
        n = int(math.ceil(L / SAMPLE_STEP))
        if n <= 1:
            continue
        u, v = np.meshgrid(np.arange(n + 1), np.arange(n + 1))
        m = (u + v) <= n
        u, v = u[m] / n, v[m] / n
        pts.append(a + np.outer(u, b - a) + np.outer(v, c - a))
    body._samples = np.vstack(pts)
    return body._samples


def min_distance(As, MA, Bs, MB):
    """distância mínima (mm) entre dois conjuntos de corpos: pontos amostrados nas faces (passo 2 mm)
    de um → superfície do outro, nos dois sentidos."""
    best = [1e9, None, None]

    def aabb_dist(a, b):
        d = np.maximum(0, np.maximum(a[0] - b[1], b[0] - a[1]))
        return float(np.linalg.norm(d))

    def xform(P, M):
        if M is None:
            return P
        return P @ np.array(M.to_3x3()).T + np.array(M.translation)
    # 1ª passada: só vértices (limite superior barato)
    for A in As:
        ta, aa, VA = A.bvh(MA)
        for B in Bs:
            tb, ab, VB = B.bvh(MB)
            if aabb_dist(aa, ab) > best[0]:
                continue
            for (t, S) in ((tb, VA), (ta, VB)):
                for p in S:
                    r = t.find_nearest(Vector(p), best[0])
                    if r[0] is not None and r[3] < best[0]:
                        best = [r[3], A.name, B.name]
    # 2ª passada: pontos amostrados nas faces, só os que podem melhorar o mínimo
    for A in As:
        ta, aa, _ = A.bvh(MA)
        SA = xform(surface_samples(A), MA)
        for B in Bs:
            tb, ab, _ = B.bvh(MB)
            if aabb_dist(aa, ab) > best[0]:
                continue
            SB = xform(surface_samples(B), MB)
            for (t, S, box_) in ((tb, SA, ab), (ta, SB, aa)):
                lim = best[0]
                dd = np.linalg.norm(np.maximum(0, np.maximum(box_[0] - S, S - box_[1])), axis=1)
                for p in S[dd < lim]:
                    r = t.find_nearest(Vector(p), best[0])
                    if r[0] is not None and r[3] < best[0]:
                        best = [r[3], A.name, B.name]
    return best


def bisect(pred, a_free, b_hit, it=22):
    for _ in range(it):
        mid = 0.5 * (a_free + b_hit)
        if pred(mid):
            b_hit = mid
        else:
            a_free = mid
    return 0.5 * (a_free + b_hit)


# ----------------------------------------------------------------------------
def build_bodies(s):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    parts = pg.build(SPEC, s=s, detail=False, bevel=0.0)
    objs = pg.instantiate(parts, bpy.context.scene.collection, smooth_angle=None)
    bodies = [Body(o) for o in objs.values()]
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    return bodies


def M_of(b, theta, travel):
    if b.group == 'frame':
        return None
    return pg.group_matrix(SPEC, b.group, theta, travel)


HOLE_PAIRS = [{'L', 'D'}, {'L', 'H'}, {'K', 'H'}, {'K', 'F'}, {'K', 'D'}]
WASHER = {'M', 'N'}
WOOD_DENS = ('ply', 'mdf')


def classify(a, b, theta):
    """(esperado, categoria)"""
    la, lb = a.label, b.label
    s = {la, lb}
    if a.kind == 'parafuso' or b.kind == 'parafuso':
        sc, ot = (a, b) if a.kind == 'parafuso' else (b, a)
        if ot.group == sc.group and ot.dens in WOOD_DENS and ot.kind != 'parafuso':
            return True, 'parafuso na madeira'
        return False, 'parafuso fora da madeira'
    if s in HOLE_PAIRS:
        return True, 'pino/eixo no furo (ajuste)'
    if s & WASHER and (s - WASHER) <= {'D', 'H', 'L'}:
        return True, 'arruela'
    stack_lbl = {'R', 'papel', 'matriz', 'P', 'S'}
    plat_lbl = ('G', 'F', 'Q')      # os calços Q vão presos sob a face G
    if (la in plat_lbl and lb in stack_lbl) or (lb in plat_lbl and la in stack_lbl):
        if theta <= TH_C + 1e-6:
            return True, 'pilha comprimida'
    if s == {'H', 'A'} or s == {'H', 'B'}:
        if theta <= TH_MIN + 0.05:
            return True, 'batente theta_min'
    if s == {'H', 'E'} and theta >= TH_OPEN - 0.05:
        return True, 'batente theta_open'
    return False, 'interferência'


def static_check(bodies, nominal, theta, travel, label):
    by_n = {b.name: b for b in nominal}
    n = 0
    hits = []
    for i in range(len(bodies)):
        A = bodies[i]
        MA = M_of(A, theta, travel)
        for j in range(i + 1, len(bodies)):
            B = bodies[j]
            n += 1
            if collide(A, MA, B, M_of(B, theta, travel)):
                hits.append((A, B))
    out_exp, out_int = {}, []
    for A, B in hits:
        exp, cat = classify(A, B, theta)
        An, Bn = by_n[A.name], by_n[B.name]
        vol, bb = intersection_info(An, Bn, M_of(An, theta, travel), M_of(Bn, theta, travel))
        rec = dict(par=[A.name, B.name], categoria=cat, volume_nominal_mm3=r2(vol, 3), caixa_mm=bb)
        if exp:
            out_exp.setdefault(cat, []).append(rec)
        else:
            rec.update(theta=r2(theta, 3), bandeja=travel, situacao=label)
            out_int.append(rec)
    resumo_exp = {k: dict(n=len(v), volume_total_mm3=r2(sum(x['volume_nominal_mm3'] for x in v), 1),
                          exemplos=[x['par'] for x in v[:4]]) for k, v in out_exp.items()}
    log('  %s: %d pares, %d esperados, %d interferências' % (label, n, sum(len(v) for v in out_exp.values()), len(out_int)))
    return dict(theta=r2(theta, 3), curso_bandeja=travel, pares_testados=n, contatos_esperados=resumo_exp,
                interferencias=out_int), out_exp


# ----------------------------------------------------------------------------
def main():
    log('construindo corpos s=0,05 / 0,025 / 0')
    B5 = build_bodies(S_MAIN)
    B25 = build_bodies(S_HALF)
    B0 = build_bodies(0.0)
    by0 = {b.name: b for b in B0}
    out = dict(meta=dict(
        spec=os.path.relpath(pg.SPEC_PATH, pg.ROOT).replace('\\', '/'), revisao=SPEC['revision'],
        unidades='mm, graus, kg', theta='theta > 0 levanta a empunhadura; prato: dX = 40 (cos theta − 1), dZ = 40 sen theta',
        shrink_deteccao_mm=S_MAIN, shrink_extrapolacao_mm=S_HALF, passo_varredura_graus=STEP,
        metodo='BVHTree.overlap + contenção com s = 0,05; volume nominal por interseção booleana EXACT (s = 0); '
               'batentes por bisseção e extrapolação para folga zero; folgas por distância vértice→superfície',
        pilha_padrao=dict(pg.STACK_PADRAO, altura_mm=r2(pg.stack_height()), topo_Z=r2(STACK_TOP),
                          descricao='calço 18 (compensado) + bandeja 6 + matriz A5 9 (X 75–285, Y 76–224) + papel A4 0,3 + feltro 240×180×3'),
        densidades_kg_m3=pg.DENS, premissas_fora_do_json=pg.ASSUME, n_corpos=len(B0)))

    # ------------------------------------------------------------ estáticos
    interf = []
    contatos = {}
    est = {}
    for key, th, tr, lbl in (('theta0_com_pilha', 0.0, 0.0, 'theta = 0, pilha padrão'),
                             ('theta_contato_com_pilha', TH_C, 0.0, 'theta de contato com a pilha padrão'),
                             ('theta_open_bandeja_dentro', TH_OPEN, 0.0, 'theta_open, bandeja dentro'),
                             ('theta_open_bandeja_fora', TH_OPEN, TRAVEL, 'theta_open, bandeja fora')):
        log('estático', lbl)
        res, exp = static_check(B5, B0, th, tr, lbl)
        est[key] = res
        interf += res['interferencias']
        for k, v in exp.items():
            contatos.setdefault(k, set()).update(tuple(x['par']) for x in v)
    out['estatico'] = est

    # ------------------------------------------------------------ varredura
    thetas = [TH_MIN + k * STEP for k in range(int(math.floor((TH_OPEN - TH_MIN) / STEP)) + 1)]
    thetas = sorted(set([round(t, 4) for t in thetas] + [TH_MIN, TH_OPEN, 0.0, round(TH_C, 4), 90.0]))
    movers = [b for b in B5 if b.group in ('lever', 'platen')]
    fixed = [b for b in B5 if b.group in ('frame', 'tray')]
    log('varredura: %d ângulos, %d móveis × %d fixos/bandeja' % (len(thetas), len(movers), len(fixed)))
    sweep_hits = {}
    for th in thetas:
        for A in movers:
            MA = M_of(A, th, 0.0)
            others = fixed + ([b for b in movers if b.group == 'platen'] if A.group == 'lever' else [])
            for B in others:
                if collide(A, MA, B, M_of(B, th, 0.0)):
                    sweep_hits.setdefault((A.name, B.name), []).append(th)
    sw_rows = []
    for (a, b), ths in sorted(sweep_hits.items()):
        A, B = by0[a], by0[b]
        exp_all = all(classify(A, B, t)[0] for t in ths)
        cat = classify(A, B, ths[0])[1]
        tw = min(ths)  # pior caso para pilha: theta_min
        vol, bb = intersection_info(A, B, M_of(A, tw, 0.0), M_of(B, tw, 0.0))
        row = dict(par=[a, b], categoria=cat, esperado=exp_all, theta_de=r2(min(ths)), theta_ate=r2(max(ths)),
                   n_angulos=len(ths), volume_nominal_em_theta_de_mm3=r2(vol, 1))
        sw_rows.append(row)
        if exp_all:
            contatos.setdefault(cat, set()).add((a, b))
        else:
            bad = [t for t in ths if not classify(A, B, t)[0]]
            for t in (bad[0], bad[len(bad) // 2], bad[-1]):
                v, bbx = intersection_info(A, B, M_of(A, t, 0.0), M_of(B, t, 0.0))
                interf.append(dict(par=[a, b], categoria=classify(A, B, t)[1], theta=r2(t), bandeja=0.0,
                                   situacao='varredura', volume_nominal_mm3=r2(v, 3), caixa_mm=bbx))
    log('  pares com contato na varredura:', len(sw_rows))

    # bandeja fora: até onde a alavanca desce
    trayB = [b for b in B5 if b.group == 'tray']

    def hit_tray_out(th):
        for A in movers:
            MA = M_of(A, th, 0.0)
            for B in trayB:
                if collide(A, MA, B, M_of(B, th, TRAVEL)):
                    return (A.name, B.name)
        return None
    prev = TH_OPEN
    first = None
    for th in reversed(thetas):
        h = hit_tray_out(th)
        if h:
            first = (bisect(lambda t: hit_tray_out(t) is not None, prev, th), h)
            break
        prev = th
    out['varredura'] = dict(thetas=[r2(t) for t in thetas], n_angulos=len(thetas), passo=STEP, bandeja='dentro, pilha padrão',
                            pares_com_contato=sw_rows,
                            bandeja_fora=dict(theta_em_que_a_alavanca_apoia=r2(first[0]) if first else None,
                                              par=list(first[1]) if first else None,
                                              nota='com a bandeja na mesa de entrada a alavanca não chega a theta_min: apoia na bandeja/pilha'))

    # ------------------------------------------------------------ batentes
    def stop(bodies, lblA, lblsB, a_free, b_hit):
        As = [b for b in bodies if b.label == lblA]
        Bs = [b for b in bodies if b.label in lblsB]

        def pred(th):
            return any(collide(A, M_of(A, th, 0.0), B, None) for A in As for B in Bs)
        return bisect(pred, a_free, b_hit)
    st = {}
    for key, lbls, af, bh, js in (('theta_min_longarina_A', ('A',), TH_MIN + 2, TH_MIN - 2, TH_MIN),
                                  ('theta_min_travessa_B', ('B',), TH_MIN + 2, TH_MIN - 2, TH_MIN),
                                  ('theta_open_encosto_E', ('E',), TH_OPEN - 2, TH_OPEN + 2, TH_OPEN)):
        a5 = stop(B5, 'H', lbls, af, bh)
        a25 = stop(B25, 'H', lbls, af, bh)
        st[key] = dict(spec=js, s005=r2(a5, 3), s0025=r2(a25, 3), nominal=r2(2 * a25 - a5, 3))
    # analítico
    pv = LEV['pivot_axis']
    cx, cz = pv['X'], pv['Z']

    def solve(f, a, b):
        fa = f(a)
        for _ in range(80):
            m = 0.5 * (a + b)
            if (f(m) > 0) == (fa > 0):
                a, fa = m, f(m)
            else:
                b = m
        return 0.5 * (a + b)
    zb = SPEC['parts']['H']['boxes'][0]['Z'][0] - cz   # -45
    zt = SPEC['parts']['H']['boxes'][0]['Z'][1] - cz   # +45

    def local_z(x, z, th):
        t = math.radians(th)
        return -(x - cx) * math.sin(t) + (z - cz) * math.cos(t)
    st['theta_min_longarina_A']['analitico'] = r2(solve(lambda t: local_z(840, 100, t) - zb, -20, 0), 3)
    st['theta_min_travessa_B']['analitico'] = st['theta_min_longarina_A']['analitico']
    st['theta_open_encosto_E']['analitico'] = r2(solve(lambda t: local_z(60, 367, t) - zt, 90, 120), 3)
    out['batentes'] = st
    log('batentes', st)

    # ------------------------------------------------------------ folgas
    g = lambda lbls, bodies=B0: [b for b in bodies if b.label in lbls]
    H_ = g(('H',))
    H_int = [b for b in H_ if b.sub in ('esq_int', 'dir_int')]
    H_ext = [b for b in H_ if b.sub in ('esq_ext', 'dir_ext')]
    plat = g(('F', 'G', 'Q'))
    S_ = g(('S',))
    Fs = g(('F',))
    D_ = g(('D',))
    E_ = g(('E',))
    O_ = g(('O',))
    K_ = g(('K',))
    J_ = g(('J',))
    th_d = sorted(set([TH_MIN + k * 2.0 for k in range(int((TH_OPEN - TH_MIN) / 2.0) + 1)] + [TH_MIN, TH_OPEN, 0.0, 90.0]))

    def dist_sweep(As, Bs, ths):
        best = None
        for th in ths:
            d = min_distance(As, M_of(As[0], th, 0.0), Bs, M_of(Bs[0], th, 0.0))
            if best is None or d[0] < best[0]:
                best = (d[0], th, d[1], d[2])
        return best
    log('folgas')
    f = {}
    d = dist_sweep(H_int, plat, th_d)
    f['braco_prato_Y'] = dict(min_mm=r2(d[0]), theta=r2(d[1]), par=[d[2], d[3]], nominal_spec=1.0)
    d = dist_sweep(H_ext, D_, th_d)
    f['braco_torre_Y'] = dict(min_mm=r2(d[0]), theta=r2(d[1]), par=[d[2], d[3]], nominal_spec=5.0,
                              nota='ocupada pelas duas arruelas M de 2,5 mm')
    d = min_distance(Fs, M_of(Fs[0], TH_OPEN, 0), E_, None)
    f['prato_topo_encosto_E_aberta'] = dict(mm=r2(d[0]), theta=TH_OPEN, par=[d[1], d[2]],
                                            analitico=r2(331 - (282 + pg.platen_offset(SPEC, TH_OPEN)[1])))
    ths_e = sorted(set(th_d + [80 + k * 0.5 for k in range(41)]))
    d = dist_sweep(Fs, E_, [t for t in ths_e if t >= 30])
    f['prato_topo_encosto_E_min_varredura'] = dict(min_mm=r2(d[0]), theta=r2(d[1]), par=[d[2], d[3]],
                                                   analitico_theta90=r2(331 - 282 - 40))
    d = dist_sweep(plat, O_, ths_e)
    f['prato_batente_O'] = dict(min_mm=r2(d[0]), theta=r2(d[1]), par=[d[2], d[3]],
                                nota='prato F + G + calço Q de 18 preso sob G; batente O 18 × 18 (Z 118–136); varredura theta_min … theta_open, passo 2° (0,5° entre 80° e 100°)')
    d = dist_sweep(plat, S_, ths_e)
    f['prato_tiras_S'] = dict(min_mm=r2(d[0]), theta=r2(d[1]), par=[d[2], d[3]],
                              nota='prato F + G + calço Q de 18 × esquadros S da bandeja (bandeja dentro); mesma varredura')
    # exemplos da spec (matriz + calços): o calço sempre para no feltro antes das tiras S? (analítico)
    Ob = SPEC['parts']['O']['box']
    Pb = SPEC['parts']['P']['box']
    qb = SPEC['parts']['Q']['box_exemplo']
    gz = SPEC['parts']['G']['box']['Z'][0]
    s_top = max(sp['box']['Z'][1] for sp in SPEC['parts']['S']['strips'])
    q_tests = []
    dz_min = 40 * math.sin(math.radians(TH_MIN))
    dx_min = 40 * (math.cos(math.radians(TH_MIN)) - 1)
    for ex in SPEC['stack']['examples']:
        cq = ex['calcos']
        zq = gz - sum(cq)
        ftop_ex = Pb['Z'][1] + ex['altura'] + 0.3 + 3.0
        thc = math.degrees(math.asin(max(-1.0, min(1.0, (ftop_ex - zq) / 40.0))))
        q_tests.append(dict(matriz=ex['matriz'], matriz_mm=ex['altura'], calcos=cq, fundo_calco_Z_theta0=r2(zq),
                            theta_contato=r2(thc, 2), fundo_calco_no_contato_Z=r2(ftop_ex),
                            folga_calco_tiras_S_no_contato=r2(ftop_ex - s_top),
                            fundo_calco_Z_theta_min_sem_pilha=r2(zq + dz_min)))
    f['calcos_exemplos_da_spec'] = q_tests
    f['calco_batente_O_X'] = dict(mm=r2(qb['X'][0] + dx_min - Ob['X'][1]),
                                  nota='o calço (X a partir de %s) nunca passa sobre O (X até %s); pior caso em theta_min' % (fmt(qb['X'][0], 0), fmt(Ob['X'][1], 0)))
    # a bandeja (sempre no tampo) para em O?
    sobre = min(Pb['Z'][1], Ob['Z'][1]) - max(Pb['Z'][0], Ob['Z'][0])
    Pm = [b for b in B5 if b.name == 'P_bandeja'][0]
    Om = [b for b in B5 if b.name == 'O_batente'][0]
    malha = dict(curso_0_sem_contato=not collide(Pm, M_of(Pm, 0, 0.0), Om, None),
                 curso_menos_0_5_colide=collide(Pm, M_of(Pm, 0, -0.5), Om, None))
    out['bandeja_para_em_O'] = dict(todas=bool(sobre >= 3.0 and Pb['X'][0] == Ob['X'][1] and malha['curso_0_sem_contato']
                                               and malha['curso_menos_0_5_colide']),
                                    bandeja_Z=Pb['Z'], batente_O_Z=Ob['Z'], encosto_em_O_mm=r2(sobre),
                                    malha_pilha_padrao=malha,
                                    nota='a bandeja fica sempre sobre o tampo; os calços vão no prato, então a espessura '
                                         'dos calços não muda o encosto')
    d = dist_sweep(K_, D_, th_d)
    f['eixo_K_ponta_torre'] = dict(min_mm=r2(d[0]), theta=r2(d[1]), par=[d[2], d[3]],
                                   analitico=r2(SPEC['hardware']['K']['cyl']['Y'][0] - 18.0))
    # alturas
    pl_open = [b for b in B0 if b.group == 'platen' and b.kind != 'parafuso']
    gmin = min(float(b.verts(M_of(b, TH_OPEN, 0))[:, 2].min()) for b in pl_open)
    felt = by0['R_feltro']
    ftop = float(felt.V0[:, 2].max())
    f['altura_livre_prato_aberto_sobre_pilha'] = dict(mm=r2(gmin - ftop), fundo_do_prato_com_calco_Z=r2(gmin), topo_pilha_Z=r2(ftop),
                                                      nota='do fundo do calço Q (preso sob G) ao topo do feltro, alavanca em theta_open')
    lev = [b for b in B0 if b.group == 'lever']
    ztop = max(float(b.verts(M_of(b, TH_OPEN, 0))[:, 2].max()) for b in lev)
    zall = max(float(b.V0[:, 2].max()) for b in B0 if b.group == 'frame')
    f['altura_total_alavanca_aberta'] = dict(mm=r2(ztop), quadro_sem_alavanca_mm=r2(zall))
    jmin = min(float(b.verts(M_of(b, TH_MIN, 0))[:, 2].min()) for b in J_)
    jx = float(np.mean(J_[0].verts(M_of(J_[0], TH_MIN, 0))[:, 0]))
    f['empunhadura_bancada_theta_min'] = dict(mm=r2(jmin), X_empunhadura=r2(jx), frente_do_quadro_X=840.0,
                                             mao_bancada_estimada_mm=r2(jmin - 25.0),
                                             nota='premissa: dedos fechados ocupam ~25 mm abaixo da barra J (45 × 36); a empunhadura fica %s mm à frente da longarina' % fmt(jx - 840.0, 0))
    out['folgas'] = f

    # ------------------------------------------------------------ eixo K preso, D2, travas
    Kd = SPEC['hardware']['K']['cyl']['d']
    rK = Kd / 2
    Dbx = SPEC['parts']['D']['boxes'][0]
    D2 = [h for h in SPEC['parts']['D']['holes'] if h['id'] == 'D2'][0]
    margins = []
    align = []
    clr = max(0.0, (D2['d'] - Kd) / 2)
    for th in sorted(set([TH_MIN + k * 0.01 for k in range(int((TH_OPEN - TH_MIN) / 0.01) + 1)] + [0.0])):
        xk = cx + 40 * math.cos(math.radians(th))
        zk = cz + 40 * math.sin(math.radians(th))
        m = min(xk - rK - Dbx['X'][0], Dbx['X'][1] - xk - rK, zk - rK - Dbx['Z'][0], Dbx['Z'][1] - zk - rK)
        margins.append((m, th))
        off = math.hypot(xk - D2['X'], zk - D2['Z'])
        if off <= clr + 1e-6:
            align.append(th)

    def lens_fraction(c1, r1, c2, r2_):
        n = 400
        xs = np.linspace(-r1, r1, n)
        X, Z = np.meshgrid(xs, xs)
        inK = X ** 2 + Z ** 2 <= r1 ** 2
        inD = (X + c1[0] - c2[0]) ** 2 + (Z + c1[1] - c2[1]) ** 2 <= r2_ ** 2
        return float((inK & inD).sum() / inK.sum())
    Nd = SPEC['hardware']['N']['discs']
    rL = SPEC['hardware']['L']['cyls'][0]['d'] / 2
    out['eixo_K'] = dict(
        sempre_dentro_do_contorno_das_torres=min(margins)[0] > 0,
        margem_minima_mm=r2(min(margins)[0]), theta_da_margem_minima=r2(min(margins)[1]),
        trajetoria_centro=dict(X=[r2(cx + 40 * math.cos(math.radians(TH_OPEN))), r2(cx + 40)], Z=[r2(cz + 40 * math.sin(math.radians(TH_MIN))), r2(cz + 40)]),
        D2_folga_diametral_mm=r2(D2['d'] - Kd, 3),
        D2_alinha_com_K_para_theta=[r2(min(align), 2), r2(max(align), 2)] if align else None,
        D2_alinha_so_perto_de_theta0=bool(align) and max(abs(t) for t in align) < 1.0,
        D2_alinhado_no_contato_com_a_pilha_padrao=bool(align) and min(align) <= TH_C <= max(align),
        D2_desalinhamento_no_contato_com_a_pilha_mm=r2(80 * math.sin(math.radians(abs(TH_C) / 2)), 3),
        D2_desalinhamento_em_theta_min_mm=r2(80 * math.sin(math.radians(abs(TH_MIN) / 2)), 2),
        trava_N_dir_cobre_fracao_da_secao_de_K_em_theta0=r2(lens_fraction((180, 242), rK, (Nd[1]['X'], Nd[1]['Z']), Nd[1]['d'] / 2), 3),
        trava_N_dir_cobre_fracao_do_pino_L=r2(lens_fraction((140, 242), rL, (Nd[1]['X'], Nd[1]['Z']), Nd[1]['d'] / 2), 3),
        trava_N_esq_cobre_fracao_do_pino_L=r2(lens_fraction((140, 242), rL, (Nd[0]['X'], Nd[0]['Z']), Nd[0]['d'] / 2), 3),
        nota='D2 tem o mesmo Ø do furo dos outros (19) e K é 19,05: K só passa por D2 com a alavanca exatamente horizontal '
             '(montagem). Em qualquer outro theta a ponta de K (Y 278) encosta na face interna da torre (Y 282) depois de 4 mm; '
             'em theta = 0 quem segura K é a trava N direita, que cobre parte de D2')
    # pinos L retidos pelo prato (a ponta interna do pino fica 1 mm da face do prato)
    pm = []
    for th in [TH_MIN + k * 0.05 for k in range(int((TH_OPEN - TH_MIN) / 0.05) + 1)]:
        dx, dz = pg.platen_offset(SPEC, th)
        pm.append((min(140 - rL - (60 + dx), (300 + dx) - 140 - rL, 242 - rL - (154 + dz), (282 + dz) - 242 - rL), th))
    out['pinos_L_retidos_pelo_prato'] = dict(sempre=min(pm)[0] > 0, margem_minima_mm=r2(min(pm)[0]), theta=r2(min(pm)[1]),
                                             folga_axial_mm=1.0)

    # ------------------------------------------------------------ massas
    log('massas')
    rows = []
    grp = {}
    for b in B0:
        vol, cen = b.volume_centroid()
        m = vol * 1e-9 * pg.DENS[b.dens]
        rows.append(dict(peca=b.name, rotulo=b.label, grupo=b.group, tipo=b.kind, material=b.dens,
                         volume_cm3=r2(vol / 1000, 2), massa_kg=r2(m, 4), centroide_mm=[r2(c, 1) for c in cen]))
        b._m, b._c = m, cen
    def gsum(sel):
        ms = sum(b._m for b in sel)
        return ms
    for gname in ('frame', 'lever', 'platen', 'tray'):
        sel = [b for b in B0 if b.group == gname]
        grp[gname] = r2(gsum(sel), 3)
    pilha = [b for b in B0 if b.kind == 'pilha']
    grp['tray_sem_pilha'] = r2(gsum([b for b in B0 if b.group == 'tray' and b.kind != 'pilha']), 3)
    grp['pilha_matriz_papel_feltro'] = r2(gsum(pilha), 3)
    grp['parafusos'] = r2(gsum([b for b in B0 if b.kind == 'parafuso']), 3)
    grp['aco_total'] = r2(gsum([b for b in B0 if b.dens == 'steel']), 3)
    grp['total'] = r2(gsum(B0), 3)
    grp['total_sem_pilha'] = r2(gsum([b for b in B0 if b.kind != 'pilha']), 3)
    grp['calcos_Q_no_prato'] = r2(gsum([b for b in B0 if b.label == 'Q']), 3)
    grp['prato_madeira_F_G'] = r2(gsum([b for b in B0 if b.label in ('F', 'G')]), 3)
    grp['alavanca_madeira_H_I'] = r2(gsum([b for b in B0 if b.label in ('H', 'I')]), 3)
    grp['spec_design_massas_kg'] = SPEC['design']['massas_kg']

    def com(th, travel=0.0, sel=None):
        sel = sel or B0
        M = 0.0
        acc = np.zeros(3)
        for b in sel:
            Mx = M_of(b, th, travel)
            c = Vector(b._c)
            if Mx is not None:
                c = Mx @ c
            acc += b._m * np.array(c)
            M += b._m
        return acc / M, M
    c0, mt = com(0.0)
    c0s, mts = com(0.0, sel=[b for b in B0 if b.kind != 'pilha'])
    cc, _ = com(TH_C)
    co, _ = com(TH_OPEN)
    cl, ml = com(0.0, sel=[b for b in B0 if b.group == 'lever'])
    cp, mp_ = com(0.0, sel=[b for b in B0 if b.group == 'platen'])
    xh = cx + 800.0
    x_front = 840.0
    out['massas'] = dict(por_grupo_kg=grp, por_peca=rows)
    out['centro_de_massa'] = dict(
        alavanca_horizontal_theta0=dict(X=r2(c0[0], 1), Y=r2(c0[1], 1), Z=r2(c0[2], 1), massa_kg=r2(mt, 3)),
        alavanca_horizontal_sem_pilha=dict(X=r2(c0s[0], 1), Z=r2(c0s[2], 1), massa_kg=r2(mts, 3)),
        alavanca_aberta_theta_open=dict(X=r2(co[0], 1), Z=r2(co[2], 1)),
        alavanca_so=dict(X_theta0=r2(cl[0], 1), Z_theta0=r2(cl[2], 1), massa_kg=r2(ml, 3)),
        prato_so=dict(X_theta0=r2(cp[0], 1), Z_theta0=r2(cp[2], 1), massa_kg=r2(mp_, 3)),
        apoio_na_bancada_X=[0.0, x_front],
        tombamento=dict(
            forca_na_empunhadura_para_tombar_para_a_frente_kgf=r2(mt * (x_front - c0[0]) / (xh - x_front), 1),
            braco_empunhadura_alem_da_frente_mm=r2(xh - x_front),
            nota='momento em torno da aresta da frente (X 840): F·(940 − 840) = P·(840 − X_cg); a força no prato é interna'))

    # ------------------------------------------------------------ uma entrada por par
    cons = {}
    for it in interf:
        e = cons.setdefault(tuple(it['par']), dict(par=it['par'], categoria=it['categoria'], volume_nominal_mm3=0.0,
                                                   caixa_mm=it['caixa_mm'], ocorre_em=[]))
        e['ocorre_em'].append(dict(situacao=it['situacao'], theta=it['theta'], bandeja=it['bandeja'],
                                   volume_nominal_mm3=it['volume_nominal_mm3']))
        if it['volume_nominal_mm3'] >= e['volume_nominal_mm3']:
            e['volume_nominal_mm3'] = it['volume_nominal_mm3']
            e['caixa_mm'] = it['caixa_mm']
    interf = sorted(cons.values(), key=lambda e: -e['volume_nominal_mm3'])

    # ------------------------------------------------------------ observações sobre a spec
    obs = spec_notes(interf, out)
    out['observacoes_especificacao'] = obs

    # ------------------------------------------------------------ contatos e resumo
    out['contatos_esperados'] = {k: dict(n_pares=len(v), pares=sorted([list(p) for p in v])[:40]) for k, v in sorted(contatos.items())}
    out['interferencias'] = interf
    out['resumo'] = dict(
        theta_graus=dict(theta_min_spec=TH_MIN, theta_open_spec=TH_OPEN,
                         theta_min_medido=st['theta_min_longarina_A']['nominal'], theta_open_medido=st['theta_open_encosto_E']['nominal'],
                         theta_contato_pilha_padrao=r2(TH_C, 3), pilha_padrao_mm=r2(pg.stack_height()),
                         theta_alavanca_apoia_na_bandeja_fora=out['varredura']['bandeja_fora']['theta_em_que_a_alavanca_apoia']),
        folgas_mm=dict(
            braco_prato_Y=f['braco_prato_Y']['min_mm'],
            braco_torre_Y=f['braco_torre_Y']['min_mm'],
            prato_topo_encosto_E_aberta=f['prato_topo_encosto_E_aberta']['mm'],
            prato_topo_encosto_E_min_varredura=f['prato_topo_encosto_E_min_varredura']['min_mm'],
            prato_topo_encosto_E_min_varredura_theta=f['prato_topo_encosto_E_min_varredura']['theta'],
            prato_batente_O_min=f['prato_batente_O']['min_mm'],
            prato_batente_O_theta=f['prato_batente_O']['theta'],
            prato_tiras_S_min=f['prato_tiras_S']['min_mm'],
            prato_tiras_S_theta=f['prato_tiras_S']['theta'],
            eixo_K_ponta_torre=f['eixo_K_ponta_torre']['min_mm'],
            altura_livre_prato_aberto_sobre_pilha=f['altura_livre_prato_aberto_sobre_pilha']['mm'],
            altura_total_alavanca_aberta=f['altura_total_alavanca_aberta']['mm'],
            empunhadura_bancada_theta_min=f['empunhadura_bancada_theta_min']['mm'],
            mao_bancada_theta_min_estimada=f['empunhadura_bancada_theta_min']['mao_bancada_estimada_mm']),
        eixo_K=dict(preso_nas_torres=out['eixo_K']['sempre_dentro_do_contorno_das_torres'],
                    margem_min_mm=out['eixo_K']['margem_minima_mm'],
                    D2_alinha_para_theta=out['eixo_K']['D2_alinha_com_K_para_theta'],
                    D2_alinha_so_perto_de_theta0=out['eixo_K']['D2_alinha_so_perto_de_theta0']),
        massas_kg=dict(frame=grp['frame'], lever=grp['lever'], platen=grp['platen'], calcos_no_prato=grp['calcos_Q_no_prato'], tray=grp['tray'],
                       tray_sem_pilha=grp['tray_sem_pilha'], pilha=grp['pilha_matriz_papel_feltro'],
                       total=grp['total'], total_sem_pilha=grp['total_sem_pilha']),
        centro_de_massa_X_mm=dict(alavanca_horizontal=r2(c0[0], 1), alavanca_horizontal_sem_pilha=r2(c0s[0], 1),
                                  alavanca_aberta=r2(co[0], 1)),
        forca_para_tombar_kgf=out['centro_de_massa']['tombamento']['forca_na_empunhadura_para_tombar_para_a_frente_kgf'],
        bandeja_para_em_O=out['bandeja_para_em_O']['todas'],
        n_interferencias=len(interf),
        interferencias_pares=sorted(set(' × '.join(i['par']) for i in interf)),
        contatos_esperados=sorted(contatos.keys()))
    # ordem de chaves: resumo primeiro
    final = dict(meta=out['meta'], resumo=out['resumo'], interferencias=interf)
    for k, v in out.items():
        if k not in final:
            final[k] = v
    with open(os.path.join(OUT, 'validacao.json'), 'w', encoding='utf-8') as fh:
        json.dump(final, fh, ensure_ascii=False, indent=1)
    write_txt(final)
    log('ok', len(interf), 'interferências')


def spec_notes(interf, out):
    notes = []
    for it in interf:
        if any(n.startswith('W3') for n in it['par']):
            w3 = SPEC['hardware']['W3']
            notes.append(dict(tipo='interferência', onde=' × '.join(it['par']),
                              texto='W3 é 4,5 × 25 de cabeça panela: atravessa a trava N (2,5) e a torre (18) e ainda sai 4,5 mm '
                                    'pela face interna da torre, no vão das arruelas M. O eixo de W3 fica a 20 mm do pino e a arruela '
                                    'tem raio 18,5, então a ponta raspa a borda da arruela (sobreposição radial 0,75 mm; %s mm³). '
                                    'Sugestão: W3 com 4,5 × 16 a 20.' % fmt(it['volume_nominal_mm3'])))
            break
    notes.append(dict(tipo='ajuste', onde='L e K em D1, H1, H2, F1, D2 (todos Ø19)',
                      texto='a spec diz que a barra de 3/4" (Ø19,05) "entra justa nas lâminas do prato e gira nos braços e nas torres", '
                            'mas todos os furos têm o mesmo Ø19,0: no papel é interferência de 0,05 mm no diâmetro também onde a barra '
                            'precisa girar (H1, H2, D1). Na prática a broca chata abre 19,1–19,4 em compensado e o eixo gira, mas o '
                            'modelo não tem folga. Sugestão: furar os braços (H1, H2) e as torres (D1) com folga (por exemplo 3/4" '
                            'e passar a broca duas vezes, ou 20 mm), mantendo F1 justo.'))
    ek = out['eixo_K']
    notes.append(dict(tipo='retenção', onde='eixo K × furo D2 × trava N direita',
                      texto='D2 (Ø%s) só fica coaxial com K em theta = 0 (com Ø19 contra 19,05 não há folga para desalinhamento): '
                            'K entra por D2 na montagem com a alavanca exatamente horizontal. No aperto com a pilha padrão '
                            '(theta = %s°) o desalinhamento é %s mm e K fica preso pela torre; em theta = 0 só a trava N direita '
                            'segura K, cobrindo %s%% da seção dele. A trava N cobre %s%% (dir.) e %s%% (esq.) da seção dos pinos L; '
                            'basta para retê-los.'
                            % (fmt(SPEC['parts']['D']['holes'][1]['d'], 0), fmt(TH_C), fmt(ek['D2_desalinhamento_no_contato_com_a_pilha_mm']),
                               round(100 * ek['trava_N_dir_cobre_fracao_da_secao_de_K_em_theta0']),
                               round(100 * ek['trava_N_dir_cobre_fracao_do_pino_L']), round(100 * ek['trava_N_esq_cobre_fracao_do_pino_L']))))
    bo = out['bandeja_para_em_O']
    po, ps = out['folgas']['prato_batente_O'], out['folgas']['prato_tiras_S']
    qa = out['folgas']['calcos_exemplos_da_spec']
    qs = min(qa, key=lambda x: x['folga_calco_tiras_S_no_contato'])
    notes.append(dict(tipo='conferido', onde='calços Q sob G × batente O e tiras S; bandeja × O',
                      texto='com o calço de 18 preso sob G, a menor folga do prato (F, G, Q) até o batente O é %s mm (theta %s°, %s) e '
                            'até as tiras S é %s mm (theta %s°, %s), em theta_min sem pilha. Nos exemplos da spec o calço para no feltro antes: a menor folga '
                            'calço × tiras S no contato é %s mm (matriz %s mm, calços %s); por isso as tiras S de 3 mm nunca são '
                            'prensadas. Só sem matriz e com calços grossos (18+6 ou mais) o calço desceria abaixo do topo das tiras '
                            '(com 18+6 em theta_min o fundo vai a Z %s, tiras até Z 127). Em X o calço fica %s mm além de O. '
                            'A bandeja fica sempre no tampo e encosta %s mm de altura em O, qualquer que seja o calço.'
                            % (fmt(po['min_mm']), fmt(po['theta']), ' × '.join(po['par']), fmt(ps['min_mm']), fmt(ps['theta']),
                               ' × '.join(ps['par']), fmt(qs['folga_calco_tiras_S_no_contato']), fmt(qs['matriz_mm'], 1),
                               '+'.join('%g' % c for c in qs['calcos']),
                               fmt([x for x in qa if sum(x['calcos']) == 24][0]['fundo_calco_Z_theta_min_sem_pilha']),
                               fmt(out['folgas']['calco_batente_O_X']['mm']), fmt(bo['encosto_em_O_mm']))))
    win = SPEC['stack']['window']
    tw = [math.degrees(math.asin((h - SPEC['stack']['gap_at_theta0']) / 40.0)) for h in win]
    notes.append(dict(tipo='janela de pilha', onde='stack.window %s–%s mm' % (fmt(win[0], 0), fmt(win[1], 0)),
                      texto='pela geometria rígida a face G toca pilhas de %s mm em theta = %s° e de %s mm em %s°; theta_min (%s°) '
                            'deixaria descer até %s mm. A margem até theta_min (%s°) é o curso reservado à deformação da prensa '
                            'sob carga, como diz a spec.'
                            % (fmt(win[0], 0), fmt(tw[0]), fmt(win[1], 0), fmt(tw[1]), fmt(TH_MIN),
                               fmt(36.0 + 40 * math.sin(math.radians(TH_MIN))), fmt(tw[0] - TH_MIN))))
    notes.append(dict(tipo='registro', onde='esquadros S do papel',
                      texto='as tiras S do papel têm 3 mm; com matriz de 9 mm a folha fica 6 mm acima delas (o registro só '
                            'funciona encostando a folha na tira com a mão). Para matriz de 3 mm a altura confere.'))
    notes.append(dict(tipo='montagem', onde='W1 tampo_em_travessa em X 9',
                      texto='os dois parafusos em X 9 (travessa B de X 0–18) ficam sob o batente O: precisam entrar antes de colar O.'))
    notes.append(dict(tipo='omissão', onde='W3 e W4',
                      texto='W3 não tem posição na spec (modelado no centro das travas N, comprimento lido do nome); W4 (grampos de colagem) não tem posições '
                            'e não foi modelado.'))
    vb = out['varredura']['bandeja_fora']
    if vb['theta_em_que_a_alavanca_apoia'] is not None:
        notes.append(dict(tipo='uso', onde='alavanca com a bandeja fora',
                          texto='com a bandeja na mesa de entrada a alavanca só desce até theta = %s° (%s): não abaixe a alavanca '
                                'com a bandeja fora.' % (fmt(vb['theta_em_que_a_alavanca_apoia']), ' × '.join(vb['par']))))
    return notes


def fmt(x, nd=2):
    if x is None:
        return '—'
    if isinstance(x, bool):
        return 'sim' if x else 'não'
    if isinstance(x, (int, float)):
        v = round(float(x), nd)
        if v == 0:
            v = 0.0
        return ('%.*f' % (nd, v)).replace('.', ',')
    return str(x)


def write_txt(o):
    L = []
    w = L.append
    r = o['resumo']
    w('VALIDAÇÃO GEOMÉTRICA — PRENSA DE ALAVANCA R3')
    w('Fonte: %s | mm, graus, kg | theta > 0 levanta a empunhadura | pilha padrão %s mm, com o calço de 18 sob G (topo do feltro Z %s)'
      % (o['meta']['spec'], fmt(o['meta']['pilha_padrao']['altura_mm']), fmt(o['meta']['pilha_padrao']['topo_Z'])))
    w('Detecção com a geometria encolhida %s mm por face; volumes medidos na geometria nominal (interseção booleana).' % fmt(S_MAIN))
    w('')
    w('1) ÂNGULOS')
    t = r['theta_graus']
    b = o['batentes']
    w('   theta_min  (braço × longarina A): spec %s | malha nominal %s | analítico %s' % (fmt(t['theta_min_spec']), fmt(b['theta_min_longarina_A']['nominal']), fmt(b['theta_min_longarina_A']['analitico'])))
    w('              (braço × travessa B X 822–840): malha nominal %s' % fmt(b['theta_min_travessa_B']['nominal']))
    w('   theta_open (braço × quina do encosto E): spec %s | malha nominal %s | analítico %s' % (fmt(t['theta_open_spec']), fmt(b['theta_open_encosto_E']['nominal']), fmt(b['theta_open_encosto_E']['analitico'])))
    w('   contato do prato com a pilha padrão (%s mm): theta = %s' % (fmt(t['pilha_padrao_mm']), fmt(t['theta_contato_pilha_padrao'], 3)))
    w('   com a bandeja na mesa de entrada a alavanca apoia em theta = %s' % fmt(t['theta_alavanca_apoia_na_bandeja_fora']))
    w('')
    w('2) INTERFERÊNCIAS (estático em theta 0, theta de contato, theta_open com bandeja dentro e fora; varredura %s … %s, passo %s°)'
      % (fmt(TH_MIN), fmt(TH_OPEN), fmt(STEP, 1)))
    for k, e in o['estatico'].items():
        w('   %-28s %5d pares, %d interferência(s); esperados: %s' % (k, e['pares_testados'], len(e['interferencias']),
                                                                        ', '.join('%s %d' % (c, v['n']) for c, v in e['contatos_esperados'].items()) or '—'))
    w('   varredura: %d ângulos; pares móvel × fixo com contato:' % o['varredura']['n_angulos'])
    for row in o['varredura']['pares_com_contato']:
        w('     %-26s %-22s %-26s theta %s … %s  %s' % (row['par'][0], row['par'][1], row['categoria'], fmt(row['theta_de']), fmt(row['theta_ate']),
                                                       'esperado' if row['esperado'] else 'INTERFERÊNCIA'))
    if not o['interferencias']:
        w('   Nenhuma interferência.')
    for it in o['interferencias']:
        w('   ! %s × %s: %s mm³ (nominal), caixa %s; ocorre em: %s' % (
            it['par'][0], it['par'][1], fmt(it['volume_nominal_mm3'], 3), it['caixa_mm'],
            '; '.join('%s (theta %s, bandeja %s)' % (x['situacao'], fmt(x['theta']), fmt(x['bandeja'], 0)) for x in it['ocorre_em'])))
    w('')
    w('3) FOLGAS (mm)')
    for k, v in r['folgas_mm'].items():
        w('   %-46s %s' % (k, fmt(v)))
    ek = o['eixo_K']
    w('   eixo K sempre dentro do contorno das torres: %s (margem mín. %s mm em theta %s)' % (fmt(ek['sempre_dentro_do_contorno_das_torres']), fmt(ek['margem_minima_mm']), fmt(ek['theta_da_margem_minima'])))
    w('   furo D2 alinha com K para theta %s … %s (só em theta = 0: %s); desalinhamento no aperto com a pilha padrão %s mm' % (fmt(ek['D2_alinha_com_K_para_theta'][0]), fmt(ek['D2_alinha_com_K_para_theta'][1]), fmt(ek['D2_alinha_so_perto_de_theta0']), fmt(ek['D2_desalinhamento_no_contato_com_a_pilha_mm'], 3)))
    pl = o['pinos_L_retidos_pelo_prato']
    w('   pinos L retidos pelo prato em toda a faixa: %s (margem mín. %s mm)' % (fmt(pl['sempre']), fmt(pl['margem_minima_mm'])))
    bo = o['bandeja_para_em_O']
    w('   bandeja (sempre no tampo, Z %s–%s) para em O: %s (encosto de %s mm de altura); malha: curso 0 sem contato %s, curso −0,5 colide %s'
      % (fmt(bo['bandeja_Z'][0], 0), fmt(bo['bandeja_Z'][1], 0), fmt(bo['todas']), fmt(bo['encosto_em_O_mm']),
         fmt(bo['malha_pilha_padrao']['curso_0_sem_contato']), fmt(bo['malha_pilha_padrao']['curso_menos_0_5_colide'])))
    w('   exemplos da spec (calços sob G; analítico): o calço para no feltro; folga até o topo das tiras S (Z 127) no contato')
    for q in o['folgas']['calcos_exemplos_da_spec']:
        w('     matriz %-5s calços %-6s fundo do calço Z %s (theta 0), contato em theta %s, folga às tiras S %s'
          % (fmt(q['matriz_mm'], 1), '+'.join('%g' % c for c in q['calcos']), fmt(q['fundo_calco_Z_theta0']),
             fmt(q['theta_contato']), fmt(q['folga_calco_tiras_S_no_contato'])))
    w('   calço × batente O em X (theta_min): %s mm' % fmt(o['folgas']['calco_batente_O_X']['mm']))
    w('')
    w('4) MASSAS (kg) e CENTRO DE MASSA')
    for k, v in r['massas_kg'].items():
        w('   %-22s %s' % (k, fmt(v, 3)))
    w('   spec (design.massas_kg): %s' % o['massas']['por_grupo_kg']['spec_design_massas_kg'])
    cm = r['centro_de_massa_X_mm']
    w('   X do centro de massa: alavanca horizontal %s mm (sem pilha %s); alavanca aberta %s mm; apoio na bancada X 0 … 840'
      % (fmt(cm['alavanca_horizontal'], 1), fmt(cm['alavanca_horizontal_sem_pilha'], 1), fmt(cm['alavanca_aberta'], 1)))
    w('   força na empunhadura que tombaria a prensa para a frente (sem fixar na bancada): %s kgf' % fmt(r['forca_para_tombar_kgf'], 1))
    w('')
    w('5) OBSERVAÇÕES SOBRE A ESPECIFICAÇÃO (nada foi alterado no JSON)')
    for n in o['observacoes_especificacao']:
        w('   - [%s] %s: %s' % (n['tipo'], n['onde'], n['texto']))
    with open(os.path.join(OUT, 'validacao.txt'), 'w', encoding='utf-8') as fh:
        fh.write('\n'.join(L) + '\n')


if __name__ == '__main__':
    main()
