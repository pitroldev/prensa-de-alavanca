# -*- coding: utf-8 -*-
"""Animação de um ciclo de impressão da Prensa R3, sobre out/prensa-r3.blend (gerado por build_and_render.py).

  blender -b ../out/prensa-r3.blend -P anim.py -- [--frames 1,80,...] [--res 1280x720]
        [--samples 48] [--outdir ../video/frames] [--save-blend] [--cam x,y,z,az,el,dist]

--cam fixa a câmera (alvo em mm, azimute e elevação em graus, distância em mm) em vez do
percurso do vídeo: é o enquadramento dos quadros da edição impressa, com a prensa inteira.

Ciclo: alavanca aberta no encosto E, bandeja na mesa de entrada com a matriz entintada →
papel e feltro sobre a matriz → bandeja empurrada até o batente O → alavanca desce até a pilha
(um aperto) → alavanca volta ao encosto → bandeja sai → feltro sai → papel levantado e virado
mostrando a estampa. Todos os movimentos são assados quadro a quadro a partir de theta(t),
curso(t) etc.; o prato segue exatamente dX = 40 (cos theta − 1), dZ = 40 sen theta.
"""
import sys, os, math
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy
from mathutils import Vector
import prensa_geom as pg

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []


def arg(n, d=None, c=str):
    return c(argv[argv.index(n) + 1]) if n in argv else d


ROOT3D = pg.ROOT3D
RES = arg('--res', '1280x720')
SAMPLES = arg('--samples', 48, int)
OUTDIR = os.path.abspath(arg('--outdir', os.path.join(ROOT3D, 'video', 'frames')))
FRAMES = arg('--frames', None)
U = pg.U
FPS = 24
DUR = 22.0
SPEC = pg.load_spec()
TH_OPEN = SPEC['lever']['theta_open_deg']
TH_C = pg.theta_contact(SPEC)
TRAVEL = SPEC['parts']['P']['travel_X']

sc = bpy.context.scene
sc.render.fps = FPS
sc.frame_start = 1
sc.frame_end = int(round(DUR * FPS))


def fr(t):
    return int(round(t * FPS)) + 1


def tt(f):
    return (f - 1) / FPS


def ease(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * x * (x * (6 * x - 15) + 10)


def seg(t, keys):
    """keys = [(t, valor)], interpolação suave entre chaves, constante fora."""
    if t <= keys[0][0]:
        return keys[0][1]
    for (t0, a), (t1, b) in zip(keys, keys[1:]):
        if t <= t1:
            u = ease((t - t0) / (t1 - t0)) if t1 > t0 else 1.0
            if isinstance(a, Vector):
                return a.lerp(b, u)
            return a + (b - a) * u
    return keys[-1][1]


def bez(p0, c, p1, u):
    return p0 * (1 - u) ** 2 + c * 2 * u * (1 - u) + p1 * u * u


def path(t, t0, t1, p0, c, p1):
    u = ease((t - t0) / (t1 - t0))
    return bez(p0, c, p1, u)


# ---------------------------------------------------------------- objetos
def obj(prefix):
    return next(o for o in bpy.data.objects if o.name.startswith(prefix))


piv = obj('Pivo_alavanca')
gpl = obj('Grupo_prato')
gtr = obj('Grupo_bandeja')
gpap = obj('Grupo_papel')
gfel = obj('Grupo_feltro')
pm = bpy.data.materials['Papel_prova']
tinta = pm.node_tree.nodes['tinta']
for c in ('Corte',):
    if c in bpy.data.collections:
        bpy.data.collections[c].hide_render = True

V = lambda x, y, z: Vector((x, y, z))
REST_P = V(180.0, 150.0, 133.0)          # centro do fundo do papel sobre a matriz (coord. da bandeja)
REST_F = V(180.0, 150.0, 133.3)          # centro do fundo do feltro
TR = V(TRAVEL, 0, 0)
BENCH_P = V(470.0, -250.0, 3.3) - TR     # papel na bancada (coord. da bandeja fora)
BENCH_F = V(170.0, -265.0, 0.0) - TR
FLIP_P = V(470.0, -262.0, 0.4) - TR      # prova virada, estampa para cima

# ---------------------------------------------------------------- linha do tempo (s)
T_PAP = (1.4, 3.4)       # papel bancada -> matriz
T_FEL = (3.6, 5.0)       # feltro bancada -> papel
T_IN = (5.2, 7.4)        # bandeja entra
T_DOWN = (7.6, 10.6)     # alavanca desce
T_HOLD = (10.6, 11.6)    # aperto
T_UP = (11.6, 14.0)      # alavanca volta ao encosto
T_OUT = (14.1, 16.0)     # bandeja sai
T_FOUT = (16.1, 17.3)    # feltro volta à bancada
T_FLIP = (17.5, 19.7)    # papel levantado e virado
T_INK = 10.9             # tinta passa ao papel


def theta(t):
    return seg(t, [(T_DOWN[0], TH_OPEN), (T_DOWN[1], TH_C), (T_UP[0], TH_C), (T_UP[1], TH_OPEN)])


def travel(t):
    return seg(t, [(T_IN[0], TRAVEL), (T_IN[1], 0.0), (T_OUT[0], 0.0), (T_OUT[1], TRAVEL)])


def paper(t):
    """(posição local, rot. X, rot. Z)"""
    if t < T_PAP[0]:
        return BENCH_P, 0.0, math.radians(-7)
    if t < T_PAP[1]:
        u = ease((t - T_PAP[0]) / (T_PAP[1] - T_PAP[0]))
        return path(t, *T_PAP, BENCH_P, V(200, -60, 330), REST_P), 0.0, math.radians(-7) * (1 - u)
    if t < T_FLIP[0]:
        return REST_P, 0.0, 0.0
    if t < T_FLIP[1]:
        # primeiro levanta reto (sem girar), depois vira de lado (eixo X) e pousa na bancada, estampa para cima
        tl = T_FLIP[0] + 0.3 * (T_FLIP[1] - T_FLIP[0])
        up = REST_P + V(0, 0, 160)
        if t < tl:
            return REST_P.lerp(up, ease((t - T_FLIP[0]) / (tl - T_FLIP[0]))), 0.0, 0.0
        u = ease((t - tl) / (T_FLIP[1] - tl))
        return bez(up, V(205, -60, 380), FLIP_P, u), math.pi * u, 0.0
    return FLIP_P, math.pi, 0.0


def felt(t):
    if t < T_FEL[0]:
        return BENCH_F, math.radians(4)
    if t < T_FEL[1]:
        u = ease((t - T_FEL[0]) / (T_FEL[1] - T_FEL[0]))
        return path(t, *T_FEL, BENCH_F, V(40, -80, 330), REST_F), math.radians(4) * (1 - u)
    if t < T_FOUT[0]:
        return REST_F, 0.0
    if t < T_FOUT[1]:
        u = ease((t - T_FOUT[0]) / (T_FOUT[1] - T_FOUT[0]))
        return path(t, *T_FOUT, REST_F, V(40, -80, 330), BENCH_F), math.radians(4) * u
    return BENCH_F, math.radians(4)


def sph(c, az, el, d):
    a, e = math.radians(az), math.radians(el)
    return c + V(math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e)) * d


CAM = [  # (t, alvo mm, az, el, dist mm)
    (0.0, V(400, -40, 270), -33, 27, 2750),
    (1.6, V(430, -60, 130), -34, 32, 2050),
    (4.8, V(420, -20, 130), -37, 31, 2000),
    (7.4, V(390, 110, 300), -42, 22, 3050),
    (10.6, V(310, 120, 230), -50, 20, 2350),
    (11.6, V(310, 120, 230), -51, 20, 2300),
    (14.0, V(390, 110, 300), -42, 23, 3050),
    (16.2, V(420, -60, 120), -35, 32, 2000),
    (17.4, V(440, -120, 140), -31, 36, 1850),
    (19.8, V(445, -150, 120), -29, 38, 1800),
    (21.0, V(470, -258, 0), -20, 55, 1000),
    (DUR, V(470, -258, 0), -17, 58, 930),
]


CAM_FIXA = arg('--cam')
if CAM_FIXA:
    _c = [float(v) for v in CAM_FIXA.split(',')]
    CAM = [(0.0, V(_c[0], _c[1], _c[2]), _c[3], _c[4], _c[5])]


def camera_at(t):
    keys = [(k[0], (k[1], k[2], k[3], k[4])) for k in CAM]
    if t <= keys[0][0]:
        a = keys[0][1]
    else:
        a = keys[-1][1]
        for (t0, A), (t1, B) in zip(keys, keys[1:]):
            if t <= t1:
                u = ease((t - t0) / (t1 - t0))
                a = (A[0].lerp(B[0], u), A[1] + (B[1] - A[1]) * u, A[2] + (B[2] - A[2]) * u, A[3] + (B[3] - A[3]) * u)
                break
    tgt, az, el, d = a
    return sph(tgt, az, el, d), tgt


# ---------------------------------------------------------------- câmera
cd = bpy.data.cameras.new('Cam_video')
cd.lens = 50
cd.sensor_width = 36
cd.clip_start = 0.01
cd.clip_end = 60
cam = bpy.data.objects.new('Cam_video', cd)
sc.collection.objects.link(cam)
alvo = bpy.data.objects.new('Alvo_camera', None)
sc.collection.objects.link(alvo)
tr = cam.constraints.new('TRACK_TO')
tr.target = alvo
tr.track_axis = 'TRACK_NEGATIVE_Z'
tr.up_axis = 'UP_Y'
sc.camera = cam

# ---------------------------------------------------------------- assar quadro a quadro
for f in range(sc.frame_start, sc.frame_end + 1):
    t = tt(f)
    th = theta(t)
    piv.rotation_euler = (0.0, math.radians(-th), 0.0)
    piv.keyframe_insert('rotation_euler', frame=f)
    dx, dz = pg.platen_offset(SPEC, th)
    gpl.location = V(dx, 0, dz) * U
    gpl.keyframe_insert('location', frame=f)
    gtr.location = V(travel(t), 0, 0) * U
    gtr.keyframe_insert('location', frame=f)
    p, rx, rz = paper(t)
    gpap.location = p * U
    gpap.rotation_euler = (rx, 0.0, rz)
    gpap.keyframe_insert('location', frame=f)
    gpap.keyframe_insert('rotation_euler', frame=f)
    q, qz = felt(t)
    gfel.location = q * U
    gfel.rotation_euler = (0.0, 0.0, qz)
    gfel.keyframe_insert('location', frame=f)
    gfel.keyframe_insert('rotation_euler', frame=f)
    cl, ct = camera_at(t)
    cam.location = cl * U
    alvo.location = ct * U
    cam.keyframe_insert('location', frame=f)
    alvo.keyframe_insert('location', frame=f)
tinta.outputs[0].default_value = 0.0
tinta.outputs[0].keyframe_insert('default_value', frame=1)
tinta.outputs[0].keyframe_insert('default_value', frame=fr(T_INK) - 1)
tinta.outputs[0].default_value = 1.0
tinta.outputs[0].keyframe_insert('default_value', frame=fr(T_INK))


def all_fcurves(idb):
    a = idb.animation_data.action if idb.animation_data else None
    if a is None:
        return []
    if hasattr(a, 'fcurves'):
        return list(a.fcurves)
    out = []
    for layer in getattr(a, 'layers', []):
        for strip in layer.strips:
            for cb in strip.channelbags:
                out += list(cb.fcurves)
    return out


for idb in (piv, gpl, gtr, gpap, gfel, cam, alvo):
    for fc in all_fcurves(idb):
        for kp in fc.keyframe_points:
            kp.interpolation = 'LINEAR'
for fc in all_fcurves(pm.node_tree):
    for kp in fc.keyframe_points:
        kp.interpolation = 'CONSTANT'

# ---------------------------------------------------------------- render
cp = bpy.context.preferences.addons['cycles'].preferences
dev = None
for tdev in ('OPTIX', 'CUDA'):
    try:
        cp.compute_device_type = tdev
        cp.refresh_devices()
        if any(d.type == tdev for d in cp.devices):
            for d in cp.devices:
                d.use = (d.type == tdev)
            dev = tdev
            break
    except Exception as e:
        print('device', tdev, 'falhou', e)
sc.cycles.device = 'GPU' if dev else 'CPU'
if dev == 'OPTIX':
    sc.cycles.denoiser = 'OPTIX'
print('dispositivo:', dev or 'CPU', flush=True)
w, h = (int(v) for v in RES.split('x'))
r = sc.render
r.resolution_x, r.resolution_y, r.resolution_percentage = w, h, 100
sc.cycles.samples = SAMPLES
sc.cycles.use_adaptive_sampling = True
sc.cycles.adaptive_threshold = 0.02
sc.cycles.use_denoising = True
sc.cycles.seed = 1
sc.cycles.use_animated_seed = False
r.use_persistent_data = True
r.use_motion_blur = False
r.image_settings.file_format = 'PNG'
r.image_settings.color_mode = 'RGB'
os.makedirs(OUTDIR, exist_ok=True)
r.filepath = os.path.join(OUTDIR, 'f_')
if '--save-blend' in argv:
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT3D, 'out', 'prensa-r3-animacao.blend'), copy=True)
if FRAMES:
    for f in [int(x) for x in FRAMES.split(',')]:
        sc.frame_set(f)
        r.filepath = os.path.join(OUTDIR, 'f_%04d' % f)
        bpy.ops.render.render(write_still=True)
        print('frame', f, flush=True)
else:
    bpy.ops.render.render(animation=True)
