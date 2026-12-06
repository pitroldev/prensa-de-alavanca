# -*- coding: utf-8 -*-
"""
Monta a Prensa de alavanca R3 (spec JSON), materiais procedurais, estúdio e renderiza.

  blender -b --factory-startup -P build_and_render.py -- [--only conjunto,aberta,explodida,mecanismo]
        [--samples 384] [--pct 100] [--no-blend] [--tag sufixo]

Saídas: ../renders/render-*.png  e  ../out/prensa-r3.blend (cena para anim.py)
"""
import sys, os, math, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, bmesh
from mathutils import Vector, Matrix, Euler
import prensa_geom as pg

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []


def arg(name, default=None, conv=str):
    if name in argv:
        return conv(argv[argv.index(name) + 1])
    return default


ONLY = arg('--only', 'conjunto,aberta,explodida,mecanismo').split(',')
SAMPLES = arg('--samples', 384, int)
PCT = arg('--pct', 100, int)
TAG = arg('--tag', '')
SAVE_BLEND = '--no-blend' not in argv
RENDERS = os.path.join(pg.ROOT3D, 'renders')
OUT = os.path.join(pg.ROOT3D, 'out')
VIDEO = os.path.join(pg.ROOT3D, 'video')
os.makedirs(RENDERS, exist_ok=True)
os.makedirs(OUT, exist_ok=True)
SPEC = pg.load_spec()
U = pg.U
T0 = time.time()
TH_OPEN = SPEC['lever']['theta_open_deg']
TH_C = pg.theta_contact(SPEC)
TRAVEL = SPEC['parts']['P']['travel_X']


def log(*a):
    print('[ren %6.1fs]' % (time.time() - T0), *a, flush=True)


def srgb(h):
    h = h.lstrip('#')
    c = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c) + (1.0,)


# ============================================================================ nós
def nn(nt, typ, loc=(0, 0), **kw):
    n = nt.nodes.new(typ)
    n.location = loc
    for k, v in kw.items():
        setattr(n, k, v)
    return n


def ln(nt, a, b):
    nt.links.new(a, b)


def vmath(nt, op, a=None, b=None, loc=(0, 0), scale=None):
    n = nn(nt, 'ShaderNodeVectorMath', loc, operation=op)
    for i, v in enumerate((a, b)):
        if v is None:
            continue
        if isinstance(v, bpy.types.NodeSocket):
            ln(nt, v, n.inputs[i])
        else:
            n.inputs[i].default_value = v
    if scale is not None:
        n.inputs['Scale'].default_value = scale
    return n


def math_(nt, op, a=None, b=None, loc=(0, 0), clamp=False):
    n = nn(nt, 'ShaderNodeMath', loc, operation=op)
    n.use_clamp = clamp
    for i, v in enumerate((a, b)):
        if v is None:
            continue
        if isinstance(v, bpy.types.NodeSocket):
            ln(nt, v, n.inputs[i])
        else:
            n.inputs[i].default_value = v
    return n


def ramp(nt, src, stops, loc=(0, 0), interp='LINEAR'):
    r = nn(nt, 'ShaderNodeValToRGB', loc)
    cr = r.color_ramp
    cr.interpolation = interp
    while len(cr.elements) < len(stops):
        cr.elements.new(0.5)
    for el, (pos, col) in zip(cr.elements, stops):
        el.position = pos
        el.color = col
    ln(nt, src, r.inputs['Fac'])
    return r


def mix_rgb(nt, blend, fac, a, b, loc=(0, 0)):
    n = nn(nt, 'ShaderNodeMix', loc, data_type='RGBA', blend_type=blend)
    if isinstance(fac, bpy.types.NodeSocket):
        ln(nt, fac, n.inputs['Factor'])
    else:
        n.inputs['Factor'].default_value = fac
    for sock, v in ((n.inputs[6], a), (n.inputs[7], b)):
        if isinstance(v, bpy.types.NodeSocket):
            ln(nt, v, sock)
        else:
            sock.default_value = v
    return n


def new_mat(name):
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    nt = m.node_tree
    nt.nodes.clear()
    out = nn(nt, 'ShaderNodeOutputMaterial', (900, 0))
    b = nn(nt, 'ShaderNodeBsdfPrincipled', (600, 0))
    ln(nt, b.outputs[0], out.inputs['Surface'])
    return m, nt, b


def mm_coords(nt, loc=(-1400, 0)):
    tc = nn(nt, 'ShaderNodeTexCoord', loc)
    p = vmath(nt, 'SCALE', tc.outputs['Object'], loc=(loc[0] + 200, loc[1]), scale=1000.0)
    return tc, p


AXV = {'X': (1, 0, 0), 'Y': (0, 1, 0), 'Z': (0, 0, 1)}


def aniso(axis, along, across=1.0):
    return tuple(along if a else across for a in AXV[axis])


WOOD = [(0.00, srgb('#7a4a2d')), (0.55, srgb('#74452a')), (0.86, srgb('#663c23')), (0.95, srgb('#58331d')), (1.00, srgb('#70432a'))]
WOOD_ALT = [(0.00, srgb('#8d5e3a')), (0.55, srgb('#875936')), (0.86, srgb('#774c2d')), (0.95, srgb('#664024')), (1.00, srgb('#835635'))]


def mat_wood(name, axis):
    """Madeira dura fosca. Anéis calculados como distância ao eixo da medula (paralelo à fibra),
    perturbada por ruído alongado na fibra -> veio reto e irregular, sem ondulação artificial."""
    m, nt, b = new_mat(name)
    tc, p = mm_coords(nt)
    oi = nn(nt, 'ShaderNodeObjectInfo', (-1400, -400))
    wn = nn(nt, 'ShaderNodeTexWhiteNoise', (-1200, -400), noise_dimensions='1D')
    ln(nt, oi.outputs['Random'], wn.inputs['W'])
    off = vmath(nt, 'SUBTRACT', wn.outputs['Color'], (0.5, 0.5, 0.5), loc=(-1000, -400))
    off = vmath(nt, 'SCALE', off.outputs[0], loc=(-850, -400), scale=360.0)
    off = vmath(nt, 'ADD', off.outputs[0], (300.0, 300.0, 300.0), loc=(-700, -400))
    p1 = vmath(nt, 'ADD', p.outputs[0], off.outputs[0], loc=(-1000, 0))
    mask = tuple(0.0 if a else 1.0 for a in AXV[axis])
    pm = vmath(nt, 'MULTIPLY', p1.outputs[0], mask, loc=(-850, 0))
    r = vmath(nt, 'LENGTH', pm.outputs[0], loc=(-700, 0))
    # ruído alongado ao longo da fibra (1:25) perturba o raio -> anéis irregulares e retos
    pa = vmath(nt, 'MULTIPLY', p1.outputs[0], aniso(axis, 0.04), loc=(-850, 200))
    nz = nn(nt, 'ShaderNodeTexNoise', (-700, 200))
    nz.inputs['Scale'].default_value = 0.11
    nz.inputs['Detail'].default_value = 4.0
    nz.inputs['Roughness'].default_value = 0.55
    ln(nt, pa.outputs[0], nz.inputs['Vector'])
    nz2 = nn(nt, 'ShaderNodeTexNoise', (-700, 650))
    nz2.inputs['Scale'].default_value = 0.025
    nz2.inputs['Detail'].default_value = 1.0
    ln(nt, vmath(nt, 'MULTIPLY', p1.outputs[0], aniso(axis, 0.15), loc=(-850, 650)).outputs[0], nz2.inputs['Vector'])
    rwarp = math_(nt, 'MULTIPLY_ADD', nz2.outputs['Fac'], 30.0, loc=(-550, 650))
    ln(nt, r.outputs['Value'], rwarp.inputs[2])
    rr = math_(nt, 'MULTIPLY_ADD', nz.outputs['Fac'], 7.0, loc=(-500, 100))
    ln(nt, rwarp.outputs[0], rr.inputs[2])
    rings = math_(nt, 'FRACT', math_(nt, 'DIVIDE', rr.outputs[0], 3.1, loc=(-350, 100)).outputs[0], loc=(-200, 100))
    rc0 = ramp(nt, rings.outputs[0], WOOD, loc=(0, 300))
    rc1 = ramp(nt, rings.outputs[0], WOOD_ALT, loc=(0, 500))
    # faixas largas de cor ao longo da fibra (figura de madeira tropical)
    pf = vmath(nt, 'MULTIPLY', p1.outputs[0], aniso(axis, 0.05), loc=(-850, 450))
    fg = nn(nt, 'ShaderNodeTexNoise', (-700, 450))
    fg.inputs['Scale'].default_value = 0.07
    fg.inputs['Detail'].default_value = 2.0
    ln(nt, pf.outputs[0], fg.inputs['Vector'])
    fgr = nn(nt, 'ShaderNodeMapRange', (-500, 450))
    fgr.inputs['From Min'].default_value = 0.32
    fgr.inputs['From Max'].default_value = 0.70
    ln(nt, fg.outputs['Fac'], fgr.inputs['Value'])
    rc = mix_rgb(nt, 'MIX', fgr.outputs[0], rc0.outputs['Color'], rc1.outputs['Color'], loc=(250, 400))
    # poros / estrias finas
    ps = vmath(nt, 'MULTIPLY', p1.outputs[0], aniso(axis, 0.025), loc=(-850, -150))
    st = nn(nt, 'ShaderNodeTexNoise', (-700, -150))
    st.inputs['Scale'].default_value = 1.4
    st.inputs['Detail'].default_value = 8.0
    st.inputs['Roughness'].default_value = 0.62
    ln(nt, ps.outputs[0], st.inputs['Vector'])
    st2 = nn(nt, 'ShaderNodeMapRange', (-500, -150))
    st2.inputs['From Min'].default_value = 0.40
    st2.inputs['From Max'].default_value = 0.74
    ln(nt, st.outputs['Fac'], st2.inputs['Value'])
    pk = vmath(nt, 'MULTIPLY', p1.outputs[0], aniso(axis, 0.012), loc=(-850, 850))
    mk = nn(nt, 'ShaderNodeTexNoise', (-700, 850))
    mk.inputs['Scale'].default_value = 0.35
    mk.inputs['Detail'].default_value = 3.0
    ln(nt, pk.outputs[0], mk.inputs['Vector'])
    mkr = nn(nt, 'ShaderNodeMapRange', (-500, 850))
    mkr.inputs['From Min'].default_value = 0.62
    mkr.inputs['From Max'].default_value = 0.80
    mkr.inputs['To Max'].default_value = 0.45
    ln(nt, mk.outputs['Fac'], mkr.inputs['Value'])
    rcm = mix_rgb(nt, 'MULTIPLY', mkr.outputs[0], rc.outputs[2], (0.55, 0.48, 0.44, 1), loc=(380, 300))
    dark = mix_rgb(nt, 'MULTIPLY', 1.0, rcm.outputs[2], (0.72, 0.66, 0.62, 1), loc=(400, 100))
    col = mix_rgb(nt, 'MIX', math_(nt, 'MULTIPLY', st2.outputs[0], 0.45, loc=(250, -150)).outputs[0],
                  rcm.outputs[2], dark.outputs[2], loc=(550, 150))
    hs = nn(nt, 'ShaderNodeHueSaturation', (700, 350))
    hue = math_(nt, 'MULTIPLY_ADD', oi.outputs['Random'], 0.03, loc=(500, 450))
    hue.inputs[2].default_value = 0.485
    hs.inputs['Saturation'].default_value = 0.86
    ln(nt, hue.outputs[0], hs.inputs['Hue'])
    val = math_(nt, 'MULTIPLY_ADD', wn.outputs['Value'], 0.2, loc=(500, 550))
    val.inputs[2].default_value = 0.9
    ln(nt, val.outputs[0], hs.inputs['Value'])
    ln(nt, col.outputs[2], hs.inputs['Color'])
    ln(nt, hs.outputs['Color'], b.inputs['Base Color'])
    # acabamento fosco (óleo/verniz fosco): sem brilho espelhado
    rough = nn(nt, 'ShaderNodeMapRange', (500, -300))
    rough.inputs['To Min'].default_value = 0.58
    rough.inputs['To Max'].default_value = 0.74
    ln(nt, st2.outputs[0], rough.inputs['Value'])
    ln(nt, rough.outputs[0], b.inputs['Roughness'])
    b.inputs['Coat Weight'].default_value = 0.08
    b.inputs['Coat Roughness'].default_value = 0.6
    b.inputs['Specular IOR Level'].default_value = 0.32
    b.location = (900, 0)
    h = math_(nt, 'MULTIPLY_ADD', st2.outputs[0], 0.7, loc=(300, -450))
    ln(nt, math_(nt, 'MULTIPLY', rings.outputs[0], 0.25, loc=(150, -500)).outputs[0], h.inputs[2])
    bump = nn(nt, 'ShaderNodeBump', (650, -400))
    bump.inputs['Strength'].default_value = 0.09
    bump.inputs['Distance'].default_value = 0.0003
    ln(nt, h.outputs[0], bump.inputs['Height'])
    ln(nt, bump.outputs['Normal'], b.inputs['Normal'])
    return m



def mat_metal(name, col, rough=(0.22, 0.42), aniso_axis=None, thread_axis=None, pitch=1.35, thin_film=0.0, streak_scale=2.0):
    m, nt, b = new_mat(name)
    tc, p = mm_coords(nt)
    b.inputs['Metallic'].default_value = 1.0
    b.inputs['Base Color'].default_value = col
    oi = nn(nt, 'ShaderNodeObjectInfo', (-1200, -400))
    pp = vmath(nt, 'MULTIPLY', p.outputs[0], aniso(aniso_axis, 0.04) if aniso_axis else (1, 1, 1), loc=(-1000, 0))
    pp = vmath(nt, 'ADD', pp.outputs[0], vmath(nt, 'SCALE', nn(nt, 'ShaderNodeCombineXYZ', (-1200, -250)).outputs[0], loc=(-1050, -250), scale=0).outputs[0], loc=(-850, 0))
    nz = nn(nt, 'ShaderNodeTexNoise', (-650, 0))
    nz.inputs['Scale'].default_value = streak_scale
    nz.inputs['Detail'].default_value = 8.0
    nz.inputs['Roughness'].default_value = 0.6
    ln(nt, pp.outputs[0], nz.inputs['Vector'])
    nz2 = nn(nt, 'ShaderNodeTexNoise', (-650, -250))
    nz2.inputs['Scale'].default_value = 0.08
    nz2.inputs['Detail'].default_value = 3.0
    ln(nt, p.outputs[0], nz2.inputs['Vector'])
    r = nn(nt, 'ShaderNodeMapRange', (-300, 0))
    r.inputs['To Min'].default_value = rough[0]
    r.inputs['To Max'].default_value = rough[1]
    mixv = math_(nt, 'MULTIPLY_ADD', nz.outputs['Fac'], 0.5, loc=(-450, -100))
    ln(nt, math_(nt, 'MULTIPLY', nz2.outputs['Fac'], 0.5, loc=(-500, -250)).outputs[0], mixv.inputs[2])
    rr = math_(nt, 'MULTIPLY_ADD', oi.outputs['Random'], 0.25, loc=(-450, -350))
    ln(nt, mixv.outputs[0], rr.inputs[2])
    ln(nt, rr.outputs[0], r.inputs['Value'])
    ln(nt, r.outputs[0], b.inputs['Roughness'])
    h = nz.outputs['Fac']
    if thread_axis:
        sep = nn(nt, 'ShaderNodeSeparateXYZ', (-650, -500))
        ln(nt, p.outputs[0], sep.inputs[0])
        comp = sep.outputs[thread_axis]
        tw = math_(nt, 'FRACT', math_(nt, 'DIVIDE', comp, pitch, loc=(-500, -500)).outputs[0], loc=(-350, -500))
        tri = math_(nt, 'PINGPONG', tw.outputs[0], 0.5, loc=(-200, -500))
        h2 = math_(nt, 'MULTIPLY_ADD', tri.outputs[0], 2.0, loc=(-50, -450))
        ln(nt, math_(nt, 'MULTIPLY', nz.outputs['Fac'], 0.15, loc=(-200, -650)).outputs[0], h2.inputs[2])
        h = h2.outputs[0]
        bump = nn(nt, 'ShaderNodeBump', (300, -400))
        bump.inputs['Strength'].default_value = 0.55
        bump.inputs['Distance'].default_value = 0.00035
    else:
        bump = nn(nt, 'ShaderNodeBump', (300, -400))
        bump.inputs['Strength'].default_value = 0.04
        bump.inputs['Distance'].default_value = 0.0001
    ln(nt, h, bump.inputs['Height'])
    ln(nt, bump.outputs['Normal'], b.inputs['Normal'])
    if aniso_axis:
        b.inputs['Anisotropic'].default_value = 0.5
    if thin_film:
        b.inputs['Thin Film Thickness'].default_value = thin_film
        b.inputs['Thin Film IOR'].default_value = 1.45
    return m


def mat_plain(name, col, rough, coat=0.0, sss=0.0, sheen=0.0, noise_bump=0.0, metal=0.0):
    m, nt, b = new_mat(name)
    b.inputs['Base Color'].default_value = col
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    b.inputs['Coat Weight'].default_value = coat
    b.inputs['Coat Roughness'].default_value = 0.2
    if sss:
        b.inputs['Subsurface Weight'].default_value = sss
        b.inputs['Subsurface Radius'].default_value = (1.0, 0.6, 0.4)
        b.inputs['Subsurface Scale'].default_value = 0.002
    if sheen:
        b.inputs['Sheen Weight'].default_value = sheen
        b.inputs['Sheen Roughness'].default_value = 0.6
    if noise_bump:
        tc, p = mm_coords(nt)
        nz = nn(nt, 'ShaderNodeTexNoise', (-500, -300))
        nz.inputs['Scale'].default_value = 3.0
        nz.inputs['Detail'].default_value = 10.0
        nz.inputs['Roughness'].default_value = 0.65
        ln(nt, p.outputs[0], nz.inputs['Vector'])
        bump = nn(nt, 'ShaderNodeBump', (300, -400))
        bump.inputs['Strength'].default_value = noise_bump
        bump.inputs['Distance'].default_value = 0.0001
        ln(nt, nz.outputs['Fac'], bump.inputs['Height'])
        ln(nt, bump.outputs['Normal'], b.inputs['Normal'])
    return m


def mat_paint(name, col, axis='Y'):
    """Tinta fosca sobre madeira: leve variação de tom de pincel e o veio aparecendo só no relevo."""
    m, nt, b = new_mat(name)
    tc, p = mm_coords(nt)
    pa = vmath(nt, 'MULTIPLY', p.outputs[0], aniso(axis, 0.03), loc=(-850, 0))
    nz = nn(nt, 'ShaderNodeTexNoise', (-700, 0))
    nz.inputs['Scale'].default_value = 1.1
    nz.inputs['Detail'].default_value = 7.0
    nz.inputs['Roughness'].default_value = 0.6
    ln(nt, pa.outputs[0], nz.inputs['Vector'])
    pb = vmath(nt, 'MULTIPLY', p.outputs[0], aniso(axis, 0.25), loc=(-850, 300))
    nb = nn(nt, 'ShaderNodeTexNoise', (-700, 300))
    nb.inputs['Scale'].default_value = 0.12
    nb.inputs['Detail'].default_value = 2.0
    ln(nt, pb.outputs[0], nb.inputs['Vector'])
    dark = tuple(c * 0.82 for c in col[:3]) + (1.0,)
    r = ramp(nt, nb.outputs['Fac'], [(0.30, dark), (0.70, col)], loc=(-400, 300))
    ln(nt, r.outputs['Color'], b.inputs['Base Color'])
    rg = nn(nt, 'ShaderNodeMapRange', (-400, -150))
    rg.inputs['To Min'].default_value = 0.50
    rg.inputs['To Max'].default_value = 0.66
    ln(nt, nz.outputs['Fac'], rg.inputs['Value'])
    ln(nt, rg.outputs[0], b.inputs['Roughness'])
    b.inputs['Specular IOR Level'].default_value = 0.42
    b.inputs['Coat Weight'].default_value = 0.0
    bump = nn(nt, 'ShaderNodeBump', (300, -400))
    bump.inputs['Strength'].default_value = 0.06
    bump.inputs['Distance'].default_value = 0.0002
    ln(nt, nz.outputs['Fac'], bump.inputs['Height'])
    ln(nt, bump.outputs['Normal'], b.inputs['Normal'])
    return m


# ============================================================================ cena
def setup_render():
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    cp = bpy.context.preferences.addons['cycles'].preferences
    dev = None
    for t in ('OPTIX', 'CUDA'):
        try:
            cp.compute_device_type = t
            cp.refresh_devices()
            ds = [d for d in cp.devices if d.type == t]
            if ds:
                for d in cp.devices:
                    d.use = (d.type == t)
                dev = t
                break
        except Exception as e:
            log('device', t, 'falhou', e)
    sc.cycles.device = 'GPU' if dev else 'CPU'
    log('dispositivo:', dev or 'CPU')
    sc.cycles.samples = SAMPLES
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.008
    sc.cycles.use_denoising = True
    try:
        sc.cycles.denoiser = 'OPTIX' if dev == 'OPTIX' else 'OPENIMAGEDENOISE'
    except Exception:
        pass
    try:
        sc.cycles.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
    except Exception:
        pass
    sc.cycles.max_bounces = 12
    sc.cycles.glossy_bounces = 6
    sc.cycles.transmission_bounces = 6
    sc.cycles.caustics_reflective = False
    sc.cycles.caustics_refractive = False
    sc.cycles.blur_glossy = 0.5
    sc.render.resolution_x = 1800
    sc.render.resolution_y = 1100
    sc.render.resolution_percentage = PCT
    sc.render.film_transparent = False
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGB'
    sc.render.image_settings.color_depth = '8'
    vs = sc.view_settings
    vs.view_transform = 'AgX'
    for lk in ('AgX - Medium High Contrast', 'Medium High Contrast', 'AgX - Base Contrast', 'None'):
        try:
            vs.look = lk
            break
        except Exception:
            continue
    log('color:', vs.view_transform, '|', vs.look)
    vs.exposure = 0.0
    sc.unit_settings.system = 'METRIC'
    sc.unit_settings.length_unit = 'MILLIMETERS'


def look_at(ob, target, roll=0.0):
    d = Vector(target) - ob.location
    ob.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()


def make_cyc(mat, coll):
    """fundo infinito: piso + curva + parede (perfil em d,z; extrudado em largura)."""
    bm = bmesh.new()
    prof = []
    for k in range(0, 12):
        prof.append((-2.6 + k * 0.25, 0.0))
    Rc = 0.7
    for k in range(0, 25):
        a = math.radians(-90 + 90 * k / 24)
        prof.append((0.35 + Rc * math.cos(a), Rc + Rc * math.sin(a)))
    for k in range(1, 9):
        prof.append((0.35 + Rc, Rc + 0.35 * k))
    W = 6.0
    nw = 24
    rows = []
    for (d, z) in prof:
        row = [bm.verts.new((-W / 2 + W * i / nw, d, z)) for i in range(nw + 1)]
        rows.append(row)
    for j in range(len(rows) - 1):
        for i in range(nw):
            bm.faces.new((rows[j][i], rows[j][i + 1], rows[j + 1][i + 1], rows[j + 1][i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new('Fundo_infinito')
    bm.to_mesh(me)
    bm.free()
    for f in me.polygons:
        f.use_smooth = True
    ob = bpy.data.objects.new('Fundo_infinito', me)
    coll.objects.link(ob)
    ob.data.materials.append(mat)
    # normais para cima/para dentro
    me.update()
    up = sum((p.normal.z for p in me.polygons[:10]), 0.0)
    if up < 0:
        me.flip_normals()
    return ob


def place_cyc(cyc, cam_loc, center, floor_z):
    """parede atrás do objeto, oposta à câmera."""
    d = Vector((center[0] - cam_loc[0], center[1] - cam_loc[1], 0.0)).normalized()
    ang = math.atan2(d.y, d.x) - math.pi / 2
    cyc.location = (center[0] + d.x * 0.25, center[1] + d.y * 0.25, floor_z)
    cyc.rotation_euler = (0, 0, ang)


def area(name, coll, size, energy, color, shape='RECTANGLE', size_y=None, spread=None):
    ld = bpy.data.lights.new(name, 'AREA')
    ld.shape = shape
    ld.size = size
    if size_y:
        ld.size_y = size_y
    ld.energy = energy
    ld.color = color
    if spread:
        ld.spread = math.radians(spread)
    ob = bpy.data.objects.new(name, ld)
    coll.objects.link(ob)
    return ob


def place_light(ob, center, cam_loc, az_off, el, dist):
    d = Vector((cam_loc[0] - center[0], cam_loc[1] - center[1], 0.0)).normalized()
    a = math.atan2(d.y, d.x) + math.radians(az_off)
    e = math.radians(el)
    ob.location = Vector(center) + Vector((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e))) * dist
    look_at(ob, center)


def setup_world():
    w = bpy.data.worlds.new('Estudio')
    bpy.context.scene.world = w
    try:
        w.use_nodes = True
    except Exception:
        pass
    nt = w.node_tree
    nt.nodes.clear()
    out = nn(nt, 'ShaderNodeOutputWorld', (400, 0))
    bg = nn(nt, 'ShaderNodeBackground', (200, 0))
    tc = nn(nt, 'ShaderNodeTexCoord', (-600, 0))
    sep = nn(nt, 'ShaderNodeSeparateXYZ', (-400, 0))
    ln(nt, tc.outputs['Generated'], sep.inputs[0])
    r = ramp(nt, sep.outputs['Z'], [(0.0, srgb('#8a8680')), (0.5, srgb('#b9b2a8')), (1.0, srgb('#e8e4de'))], loc=(-200, 0))
    ln(nt, r.outputs['Color'], bg.inputs['Color'])
    bg.inputs['Strength'].default_value = 0.06
    ln(nt, bg.outputs[0], out.inputs['Surface'])




# ============================================================================ materiais R3
AXI = {'X': 0, 'Y': 1, 'Z': 2}


def mat_ply(name, thick='Z', grain='X'):
    """Compensado de bétula 18 mm (13 lâminas). thick = eixo da espessura; grain = fibra da capa."""
    m, nt, b = new_mat(name)
    tc, p = mm_coords(nt)
    across = [a for a in 'XYZ' if a not in (thick, grain)][0]
    sep_n = nn(nt, 'ShaderNodeSeparateXYZ', (-1100, 400))
    ln(nt, tc.outputs['Normal'], sep_n.inputs[0])
    face = math_(nt, 'GREATER_THAN', math_(nt, 'ABSOLUTE', sep_n.outputs[thick], loc=(-950, 400)).outputs[0], 0.5, loc=(-800, 400))
    fw = nn(nt, 'ShaderNodeTexWave', (-800, 150), wave_type='BANDS', bands_direction=across, wave_profile='SIN')
    fw.inputs['Scale'].default_value = 0.018
    fw.inputs['Distortion'].default_value = 5.0
    fw.inputs['Detail'].default_value = 4.0
    fw.inputs['Detail Scale'].default_value = 0.6
    ln(nt, vmath(nt, 'MULTIPLY', p.outputs[0], aniso(grain, 0.35), loc=(-950, 150)).outputs[0], fw.inputs['Vector'])
    fn = nn(nt, 'ShaderNodeTexNoise', (-800, -50))
    fn.inputs['Scale'].default_value = 0.45
    fn.inputs['Detail'].default_value = 6
    fn.inputs['Roughness'].default_value = 0.6
    ln(nt, vmath(nt, 'MULTIPLY', p.outputs[0], aniso(grain, 0.04), loc=(-950, -50)).outputs[0], fn.inputs['Vector'])
    fmix = math_(nt, 'MULTIPLY_ADD', fw.outputs['Fac'], 0.25, loc=(-600, 100))
    ln(nt, math_(nt, 'MULTIPLY', fn.outputs['Fac'], 0.75, loc=(-650, -50)).outputs[0], fmix.inputs[2])
    fcol = ramp(nt, fmix.outputs[0], [(0.25, srgb('#d3bb93')), (0.55, srgb('#dbc59f')), (0.8, srgb('#e0cba7'))], loc=(-400, 150))
    # bordas: 13 lâminas em 18 mm ao longo da espessura
    sep = nn(nt, 'ShaderNodeSeparateXYZ', (-1100, -300))
    ln(nt, p.outputs[0], sep.inputs[0])
    t = math_(nt, 'DIVIDE', math_(nt, 'ADD', sep.outputs[thick], 9.0, loc=(-950, -300)).outputs[0], 18.0 / 13.0, loc=(-800, -300))
    idx = math_(nt, 'FLOOR', t.outputs[0], loc=(-650, -300))
    par = math_(nt, 'FLOORED_MODULO', idx.outputs[0], 2.0, loc=(-500, -300))
    fr = math_(nt, 'FRACT', t.outputs[0], loc=(-650, -450))
    glue = math_(nt, 'MAXIMUM', math_(nt, 'LESS_THAN', fr.outputs[0], 0.035, loc=(-500, -450)).outputs[0],
                 math_(nt, 'GREATER_THAN', fr.outputs[0], 0.975, loc=(-500, -560)).outputs[0], loc=(-350, -500))
    en = nn(nt, 'ShaderNodeTexNoise', (-650, -650))
    en.inputs['Scale'].default_value = 0.6
    en.inputs['Detail'].default_value = 5
    ln(nt, vmath(nt, 'MULTIPLY', p.outputs[0], aniso(thick, 6.0), loc=(-800, -650)).outputs[0], en.inputs['Vector'])
    ecol = mix_rgb(nt, 'MIX', par.outputs[0], srgb('#dfcba5'), srgb('#cdb187'), loc=(-300, -300))
    ecol2 = mix_rgb(nt, 'MULTIPLY', math_(nt, 'MULTIPLY', en.outputs['Fac'], 0.35, loc=(-450, -700)).outputs[0], ecol.outputs[2], (0.75, 0.7, 0.65, 1), loc=(-150, -400))
    ecol3 = mix_rgb(nt, 'MIX', math_(nt, 'MULTIPLY', glue.outputs[0], 0.7, loc=(-250, -600)).outputs[0], ecol2.outputs[2], srgb('#6f5539'), loc=(0, -400))
    col = mix_rgb(nt, 'MIX', face.outputs[0], ecol3.outputs[2], fcol.outputs['Color'], loc=(250, 0))
    # leve variação de tom entre peças
    oi = nn(nt, 'ShaderNodeObjectInfo', (250, 250))
    hs = nn(nt, 'ShaderNodeHueSaturation', (450, 100))
    v = math_(nt, 'MULTIPLY_ADD', oi.outputs['Random'], 0.12, loc=(300, 300))
    v.inputs[2].default_value = 0.94
    ln(nt, v.outputs[0], hs.inputs['Value'])
    ln(nt, col.outputs[2], hs.inputs['Color'])
    ln(nt, hs.outputs['Color'], b.inputs['Base Color'])
    rgh = mix_rgb(nt, 'MIX', face.outputs[0], (0.74, 0.74, 0.74, 1), (0.6, 0.6, 0.6, 1), loc=(250, -200))
    ln(nt, rgh.outputs[2], b.inputs['Roughness'])
    cw = math_(nt, 'MULTIPLY', face.outputs[0], 0.05, loc=(250, -350))
    ln(nt, cw.outputs[0], b.inputs['Coat Weight'])
    b.inputs['Coat Roughness'].default_value = 0.35
    bh = math_(nt, 'MULTIPLY_ADD', glue.outputs[0], -0.5, loc=(250, -500))
    ln(nt, en.outputs['Fac'], bh.inputs[2])
    bump = nn(nt, 'ShaderNodeBump', (420, -450))
    bump.inputs['Strength'].default_value = 0.06
    bump.inputs['Distance'].default_value = 0.0002
    ln(nt, bh.outputs[0], bump.inputs['Height'])
    ln(nt, bump.outputs['Normal'], b.inputs['Normal'])
    b.inputs['Specular IOR Level'].default_value = 0.32
    b.location = (800, 0)
    return m


def mat_ghost(name):
    m, nt, b = new_mat(name)
    b.inputs['Base Color'].default_value = srgb('#e2cfab')
    b.inputs['Roughness'].default_value = 0.45
    b.inputs['Alpha'].default_value = 0.05
    b.inputs['Specular IOR Level'].default_value = 0.6
    try:
        m.surface_render_method = 'BLENDED'
    except Exception:
        pass
    return m


def make_materials():
    M = {}
    for th, gr in (('Y', 'X'), ('X', 'Y'), ('Z', 'X'), ('Y', 'Z'), ('Z', 'Y')):
        M['ply_%s_%s' % (th, gr)] = mat_ply('Compensado_%s_%s' % (th, gr), th, gr)
    M['mdf'] = mat_plain('MDF', srgb('#a4805b'), 0.78, noise_bump=0.05)
    M['mdf_dark'] = mat_plain('MDF_esquadro', srgb('#8e6c4b'), 0.8, noise_bump=0.05)
    M['steel_bright'] = mat_metal('Aco_trefilado', srgb('#bfc3c8'), rough=(0.16, 0.34), aniso_axis='Y', streak_scale=1.6)
    M['zinc'] = mat_metal('Aco_zincado', srgb('#c9ced6'), rough=(0.20, 0.42))
    M['zinc_yellow'] = mat_metal('Aco_zincado_amarelo', srgb('#cfae6a'), rough=(0.22, 0.38), thin_film=260.0)
    M['lino'] = mat_plain('Linoleo', srgb('#7b6c5c'), 0.72, noise_bump=0.08)
    M['paper'] = mat_plain('Papel_algodao', srgb('#efebe2'), 0.88, sheen=0.25, sss=0.05, noise_bump=0.03)
    M['felt'] = mat_plain('Feltro_la', srgb('#8f8b84'), 0.95, sheen=0.6, noise_bump=0.25)
    M['cyc'] = mat_plain('Fundo_infinito', srgb('#c3b6a3'), 0.9)
    M['ghost'] = mat_ghost('Torre_translucida')
    M['section'] = mat_plain('Face_de_corte', srgb('#c65f3a'), 0.7)
    M['outline'] = mat_plain('Contorno_torre', srgb('#5a4630'), 0.8)
    return M


# ---------------------------------------------------------------- tinta (matriz e papel)
def ink_setup(mat, face, img, ink_rgb, ink_rough, anim_value=False):
    """Mapeia a máscara de tinta (A5) pelas coordenadas do objeto: u ao longo de +Y (148 mm),
    v ao longo de −X (210 mm; o alto da imagem fica para trás, longe de quem opera)."""
    nt = mat.node_tree
    N = nt.nodes
    bsdf = next(n for n in N if n.type == 'BSDF_PRINCIPLED')
    tc = N.new('ShaderNodeTexCoord')
    sp = N.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Object'], sp.inputs[0])
    u = N.new('ShaderNodeMath'); u.operation = 'MULTIPLY_ADD'
    nt.links.new(sp.outputs['Y'], u.inputs[0]); u.inputs[1].default_value = 1 / 0.148; u.inputs[2].default_value = 0.5
    v = N.new('ShaderNodeMath'); v.operation = 'MULTIPLY_ADD'
    nt.links.new(sp.outputs['X'], v.inputs[0]); v.inputs[1].default_value = -1 / 0.210; v.inputs[2].default_value = 0.5
    cb = N.new('ShaderNodeCombineXYZ')
    nt.links.new(u.outputs[0], cb.inputs[0])
    nt.links.new(v.outputs[0], cb.inputs[1])
    it = N.new('ShaderNodeTexImage')
    it.image = img
    it.extension = 'CLIP'
    it.interpolation = 'Cubic'
    nt.links.new(cb.outputs[0], it.inputs['Vector'])
    sx = N.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Normal'], sx.inputs['Vector'])
    cmp_ = N.new('ShaderNodeMath')
    cmp_.operation = 'GREATER_THAN' if face == 'top' else 'LESS_THAN'
    cmp_.inputs[1].default_value = 0.5 if face == 'top' else -0.5
    nt.links.new(sx.outputs['Z'], cmp_.inputs[0])
    mul = N.new('ShaderNodeMath')
    mul.operation = 'MULTIPLY'
    nt.links.new(it.outputs['Color'], mul.inputs[0])
    nt.links.new(cmp_.outputs[0], mul.inputs[1])
    fac = mul.outputs[0]
    val = None
    if anim_value:
        val = N.new('ShaderNodeValue')
        val.name = 'tinta'
        val.outputs[0].default_value = 0.0
        mul2 = N.new('ShaderNodeMath')
        mul2.operation = 'MULTIPLY'
        nt.links.new(fac, mul2.inputs[0])
        nt.links.new(val.outputs[0], mul2.inputs[1])
        fac = mul2.outputs[0]
    bc = bsdf.inputs['Base Color']
    mix = N.new('ShaderNodeMix')
    mix.data_type = 'RGBA'
    if bc.is_linked:
        nt.links.new(bc.links[0].from_socket, mix.inputs[6])
    else:
        mix.inputs[6].default_value = bc.default_value
    mix.inputs[7].default_value = ink_rgb + (1.0,)
    nt.links.new(fac, mix.inputs[0])
    nt.links.new(mix.outputs[2], bc)
    rg = bsdf.inputs['Roughness']
    mr = N.new('ShaderNodeMix')
    mr.data_type = 'FLOAT'
    if rg.is_linked:
        nt.links.new(rg.links[0].from_socket, mr.inputs[2])
    else:
        mr.inputs[2].default_value = rg.default_value
    mr.inputs[3].default_value = ink_rough
    nt.links.new(fac, mr.inputs[0])
    nt.links.new(mr.outputs[0], rg)
    for name, vv in (('Sheen Weight', 0.0), ('Subsurface Weight', 0.0), ('Specular IOR Level', 0.18), ('Coat Weight', 0.0)):
        sk = bsdf.inputs[name]
        mf = N.new('ShaderNodeMix')
        mf.data_type = 'FLOAT'
        if sk.is_linked:
            nt.links.new(sk.links[0].from_socket, mf.inputs[2])
        else:
            mf.inputs[2].default_value = sk.default_value
        mf.inputs[3].default_value = vv
        nt.links.new(fac, mf.inputs[0])
        nt.links.new(mf.outputs[0], sk)
    if face == 'top':
        bp = N.new('ShaderNodeBump')
        bp.inputs['Strength'].default_value = 0.8
        bp.inputs['Distance'].default_value = 0.0006
        nt.links.new(mul.outputs[0], bp.inputs['Height'])
        nrm = bsdf.inputs['Normal']
        if nrm.is_linked:
            nt.links.new(nrm.links[0].from_socket, bp.inputs['Normal'])
        nt.links.new(bp.outputs['Normal'], nrm)
    return val


# ============================================================================ estúdio (escala da R3: ~1 m)
def make_cyc(mat, coll):
    bm = bmesh.new()
    k_ = 1.8
    prof = [((-2.6 + k * 0.25) * k_, 0.0) for k in range(12)]
    Rc = 0.7 * k_
    for k in range(25):
        a = math.radians(-90 + 90 * k / 24)
        prof.append((0.35 * k_ + Rc * math.cos(a), Rc + Rc * math.sin(a)))
    for k in range(1, 9):
        prof.append((0.35 * k_ + Rc, Rc + 0.5 * k))
    W, nw = 10.0, 30
    rows = [[bm.verts.new((-W / 2 + W * i / nw, d, z)) for i in range(nw + 1)] for (d, z) in prof]
    for j in range(len(rows) - 1):
        for i in range(nw):
            bm.faces.new((rows[j][i], rows[j][i + 1], rows[j + 1][i + 1], rows[j + 1][i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new('Fundo_infinito')
    bm.to_mesh(me)
    bm.free()
    for f in me.polygons:
        f.use_smooth = True
    ob = bpy.data.objects.new('Fundo_infinito', me)
    coll.objects.link(ob)
    ob.data.materials.append(mat)
    if sum((p.normal.z for p in me.polygons[:10]), 0.0) < 0:
        me.flip_normals()
    return ob


def place_cyc(cyc, cam_loc, center, floor_z=0.0):
    d = Vector((center[0] - cam_loc[0], center[1] - cam_loc[1], 0.0)).normalized()
    ang = math.atan2(d.y, d.x) - math.pi / 2
    cyc.location = (center[0] + d.x * 0.6, center[1] + d.y * 0.6, floor_z)
    cyc.rotation_euler = (0, 0, ang)


# ============================================================================ papel drapeado
def paper_mesh(name, coll, z_top_matriz, droop=3.0):
    """Folha A4 apoiada na matriz; fora da matriz cai devagar (até `droop` mm na borda)."""
    X0, X1, Y0, Y1 = 31.5, 328.5, 45.0, 255.0
    mx0, mx1, my0, my1 = 75.0, 285.0, 76.0, 224.0
    nx, ny = 120, 84
    bm = bmesh.new()
    rows = []
    for j in range(ny + 1):
        row = []
        for i in range(nx + 1):
            x = X0 + (X1 - X0) * i / nx
            y = Y0 + (Y1 - Y0) * j / ny
            dx = max(mx0 - x, 0.0, x - mx1)
            dy = max(my0 - y, 0.0, y - my1)
            dd = math.hypot(dx, dy)
            t = min(dd / 45.0, 1.0)
            row.append(bm.verts.new((x, y, z_top_matriz - droop * t * t)))
        rows.append(row)
    for j in range(ny):
        for i in range(nx):
            bm.faces.new((rows[j][i], rows[j][i + 1], rows[j + 1][i + 1], rows[j + 1][i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = pg._bm_to_obj(bm, name, Vector((180.0, 150.0, z_top_matriz)), coll)
    bm.free()
    if ob.data.polygons[0].normal.z < 0:
        ob.data.flip_normals()
    sm = ob.modifiers.new('espessura', 'SOLIDIFY')
    sm.thickness = 0.3 * U
    sm.offset = 1.0
    ob.data.shade_smooth()
    return ob


# ============================================================================ montagem da cena
def empty(name, coll, loc_mm):
    e = bpy.data.objects.new(name, None)
    e.empty_display_type = 'ARROWS'
    e.empty_display_size = 0.05
    e.location = Vector(loc_mm) * U
    coll.objects.link(e)
    return e


def parent_to(ob, par):
    ob.parent = par
    ob.matrix_parent_inverse = par.matrix_world.inverted()


def build_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    root = sc.collection
    C = {}
    for nm in ('Quadro', 'Alavanca', 'Prato', 'Bandeja_e_pilha', 'Estudio', 'Corte'):
        c = bpy.data.collections.new(nm)
        root.children.link(c)
        C[nm] = c
    M = make_materials()
    parts = pg.build(SPEC, s=0.0, detail=True, bevel=0.8)
    objs = pg.instantiate(parts, C['Quadro'], smooth_angle=35.0)
    piv = empty('Pivo_alavanca (gira em Y; theta = -rot.Y)', C['Alavanca'], pg.pivot_point(SPEC))
    gpl = empty('Grupo_prato (translada)', C['Prato'], (0, 0, 0))
    gtr = empty('Grupo_bandeja (desliza em X)', C['Bandeja_e_pilha'], (0, 0, 0))
    bpy.context.view_layer.update()
    tgt = {'lever': ('Alavanca', piv), 'platen': ('Prato', gpl), 'tray': ('Bandeja_e_pilha', gtr)}
    # papel drapeado no lugar da caixa da validação
    old = objs.pop('X_papel')
    ztm = old.matrix_world.translation.z / U - 0.15
    bpy.data.objects.remove(old, do_unlink=True)
    pap = paper_mesh('X_papel', C['Quadro'], ztm)
    for k, v in (('label', 'papel'), ('group', 'tray'), ('mat', 'paper'), ('dens', 'paper'), ('kind', 'pilha'), ('sub', '')):
        pap[k] = v
    objs['X_papel'] = pap
    img = bpy.data.images.load(os.path.join(VIDEO, 'matriz_tinta_espelhada.png'))
    img.colorspace_settings.name = 'Non-Color'
    m_lino = M['lino'].copy(); m_lino.name = 'Linoleo_entintado'
    ink_setup(m_lino, 'top', img, (0.006, 0.006, 0.008), 0.58)
    m_pap = M['paper'].copy(); m_pap.name = 'Papel_prova'
    ink_setup(m_pap, 'bottom', img, (0.008, 0.008, 0.010), 0.7, anim_value=True)
    M['lino_ink'], M['paper_ink'] = m_lino, m_pap
    for name, ob in objs.items():
        mk = ob['mat']
        mat = {'lino': m_lino, 'paper': m_pap}.get(mk, M.get(mk))
        ob.data.materials.clear()
        ob.data.materials.append(mat)
        for poly in ob.data.polygons:
            poly.material_index = 0
        g = ob['group']
        if g in tgt:
            cn, par = tgt[g]
            C['Quadro'].objects.unlink(ob)
            C[cn].objects.link(ob)
            parent_to(ob, par)
    # papel e feltro com empties próprios (filhos da bandeja) para a animação
    gpap = empty('Grupo_papel', C['Bandeja_e_pilha'], (180, 150, ztm))
    gfel = empty('Grupo_feltro', C['Bandeja_e_pilha'], (180, 150, ztm + 0.3))
    bpy.context.view_layer.update()
    for e in (gpap, gfel):
        parent_to(e, gtr)
    bpy.context.view_layer.update()
    for nm, e in (('X_papel', gpap), ('R_feltro', gfel)):
        mw = objs[nm].matrix_world.copy()
        objs[nm].parent = e
        objs[nm].matrix_parent_inverse = e.matrix_world.inverted()
        objs[nm].matrix_world = mw
    cyc = make_cyc(M['cyc'], C['Estudio'])
    setup_world()
    lights = dict(
        key=area('Luz_principal', C['Estudio'], 2.4, 420.0, (1.0, 0.87, 0.73), size_y=1.6),
        fill=area('Luz_preenchimento', C['Estudio'], 3.6, 55.0, (0.78, 0.86, 1.0), size_y=2.5),
        rim=area('Luz_recorte', C['Estudio'], 2.5, 260.0, (1.0, 0.95, 0.9), size_y=0.6),
        top=area('Luz_topo', C['Estudio'], 2.9, 70.0, (1.0, 0.96, 0.92), size_y=2.9),
    )
    # cortador do close do mecanismo (plano Y = 50: tira a camada externa e metade da interna do braço esquerdo)
    bm = bmesh.new()
    pg.box(bm, (-600, 1600), (-800, 50.0), (-200, 1600))
    pg.finish_bm(bm)
    cut = pg._bm_to_obj(bm, 'Cortador_Y50', Vector((500, -375, 700)), C['Corte'])
    bm.free()
    cut.hide_render = True
    cut.display_type = 'WIRE'
    cut.data.materials.append(M['section'])
    return dict(rest=dict(pap=Vector((180, 150, ztm)), fel=Vector((180, 150, ztm + 0.3))), objs=objs, piv=piv, gpl=gpl, gtr=gtr, gpap=gpap, gfel=gfel, C=C, M=M, cyc=cyc, lights=lights,
                cutter=cut, img=img)


def set_pose(S, theta, travel=0.0):
    S['piv'].rotation_euler = (0.0, math.radians(-theta), 0.0)
    dx, dz = pg.platen_offset(SPEC, theta)
    S['gpl'].location = Vector((dx, 0.0, dz)) * U
    S['gtr'].location = Vector((travel, 0.0, 0.0)) * U


# ---------------------------------------------------------------- vista explodida
def explode_offset(ob):
    n, lbl, sub = ob.name, ob['label'], ob['sub']
    side = -1 if ('esq' in n or (ob.location.y / U) < 150) else 1
    y = ob.location.y / U
    if lbl in ('A', 'B', 'C'):
        return (0, 0, 0)
    if lbl == 'O':
        return (0, 0, 45)
    if n.startswith('W1_tampo'):
        return (0, 0, 45)
    if n.startswith('W1_longarina'):
        return (0, -55 if y < 150 else 55, 0)
    if lbl == 'D':
        return (0, 150 * side, 0)
    if n.startswith('W2_torre') or n.startswith('W1_torre'):
        return (0, 210 * (-1 if y < 150 else 1), 0)
    if lbl == 'E':
        return (0, 0, 95 + (0 if n.endswith('1') else 0))
    if lbl == 'L':
        return (0, 300 * side, 0)
    if lbl == 'M':
        k = int(n[-1])
        return (0, {1: -95, 2: -70, 3: 70, 4: 95}[k], 0)
    if lbl == 'N' or lbl == 'W3':
        return (0, (240 if lbl == 'N' else 270) * side, 0)
    LEV = 420.0
    if lbl == 'H':
        return (0, {'esq_ext': -70, 'esq_int': -35, 'dir_int': 35, 'dir_ext': 70}[sub], LEV)
    if lbl == 'I':
        return (0, 0, LEV)
    if lbl == 'J':
        return (0, 0, LEV + (70 if sub == 'baixo' else 110))
    if n.startswith('W2_empunhadura'):
        return (0, 0, LEV + 190)
    if n.startswith('W2_braço'):
        return (0, -120 if y < 150 else 120, LEV)
    PL = 215.0
    if lbl == 'F':
        k = int(n[-2:])
        return (0, (k - 5.5) * 7.0, PL)
    if lbl == 'G':
        return (0, 0, PL - 45)
    if lbl == 'K':
        return (0, 330, PL)
    TX = 470.0
    if lbl == 'Q':
        return (0, 0, PL - 95)   # calço preso sob a face G: desce do prato
    if lbl == 'P':
        return (TX, 0, 35)
    if lbl == 'S':
        return (TX, 0, 35)
    if lbl == 'matriz':
        return (TX, 0, 75)
    if lbl == 'papel':
        return (TX, 0, 110)
    if lbl == 'R':
        return (TX, 0, 145)
    return (0, 0, 0)


_orig = {}


def explode(S, on):
    for name, ob in S['objs'].items():
        if name not in _orig:
            _orig[name] = ob.location.copy()
        ob.location = _orig[name] + (Vector(explode_offset(ob)) * U if on else Vector())


# ---------------------------------------------------------------- corte do mecanismo
_cut_state = {}


def tower_outline(S):
    """contorno da torre esquerda (arestas + furo D1) em traço fino, para o close em corte."""
    ob = bpy.data.objects.get('D_torre_esq_contorno')
    if ob:
        return ob
    bx = SPEC['parts']['D']['boxes'][0]
    X, Y, Z = bx['X'], bx['Y'], bx['Z']
    w = 0.9
    bm = bmesh.new()
    for y in Y:
        for z in Z:
            pg.box(bm, (X[0], X[1]), (y - w, y + w), (z - w, z + w))
        for x in X:
            pg.box(bm, (x - w, x + w), (y - w, y + w), (Z[0], Z[1]))
    for x in X:
        for z in Z:
            pg.box(bm, (x - w, x + w), (Y[0], Y[1]), (z - w, z + w))
    h = SPEC['parts']['D']['holes'][0]
    n = 48
    for y in Y:
        for k in range(n):
            a0, a1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
            r = h['d'] / 2
            p0 = (h['X'] + r * math.cos(a0), h['Z'] + r * math.sin(a0))
            p1 = (h['X'] + r * math.cos(a1), h['Z'] + r * math.sin(a1))
            pts = [(p0[0], p0[1]), (p1[0], p1[1]), (p1[0] * 1.0, p1[1] + 0.0)]
            pg.box(bm, (min(p0[0], p1[0]) - w * 0.6, max(p0[0], p1[0]) + w * 0.6), (y - w, y + w),
                   (min(p0[1], p1[1]) - w * 0.6, max(p0[1], p1[1]) + w * 0.6))
    ob = pg._bm_to_obj(bm, 'D_torre_esq_contorno', Vector((130, 9, 190)), S['C']['Corte'])
    bm.free()
    ob.data.materials.append(S['M']['outline'])
    return ob


def section(S, on):
    """corte no plano Y = 50: peças de madeira cortadas (face de corte em cor própria), torre esquerda só em contorno, aço inteiro."""
    cutter = S['cutter']
    ol = tower_outline(S)
    ol.hide_render = not on
    ol.hide_viewport = not on
    for name, ob in S['objs'].items():
        if name not in _cut_state:
            vs = [ob.matrix_world @ v.co for v in ob.data.vertices]
            ymin, ymax = min(v.y for v in vs) / U, max(v.y for v in vs) / U
            _cut_state[name] = (ymin, ymax)
        ymin, ymax = _cut_state[name]
        if name == 'D_torre_esq':
            # torre da frente só em contorno (traço fino): o vidro fosco escondia o corte
            ob.hide_render = on
            ob.hide_viewport = on
            continue
        steel = ob['dens'] == 'steel' and ob['kind'] != 'parafuso'
        if steel or ob['label'] == 'W3':
            continue
        if ymax <= 50.0:
            ob.hide_render = on
            ob.hide_viewport = on
            continue
        if ymin < 50.0:
            md = ob.modifiers.get('corte')
            if md is None:
                md = ob.modifiers.new('corte', 'BOOLEAN')
                md.operation = 'DIFFERENCE'
                md.solver = 'EXACT'
                md.object = cutter
                try:
                    md.material_mode = 'TRANSFER'   # faces do corte com a cor de corte (desenho técnico)
                except Exception:
                    pass
            md.show_render = on
            md.show_viewport = on


def camera(name, coll, loc, target, lens, fstop=None, focus=None, shift=(0, 0)):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.sensor_width = 36.0
    cd.sensor_fit = 'HORIZONTAL'
    cd.shift_x, cd.shift_y = shift
    cd.clip_start = 0.01
    cd.clip_end = 60
    ob = bpy.data.objects.new(name, cd)
    coll.objects.link(ob)
    ob.location = Vector(loc)
    look_at(ob, target)
    if fstop:
        cd.dof.use_dof = True
        cd.dof.aperture_fstop = fstop
        cd.dof.focus_distance = (Vector(focus or target) - ob.location).length
    return ob


def sph(center, az, el, dist):
    a, e = math.radians(az), math.radians(el)
    return (center[0] + dist * math.cos(a) * math.cos(e), center[1] + dist * math.sin(a) * math.cos(e), center[2] + dist * math.sin(e))


def mmv(*v):
    return tuple(x * U for x in v)


# az: ângulo da câmera medido a partir de +X (frente da prensa); -90 = lado esquerdo (Y negativo)
LIGHT_E = dict(key=280.0, fill=40.0, rim=170.0, top=45.0)
SHOTS = {
    'conjunto': dict(theta=TH_C, travel=0.0, ex=False, cut=False, bench=False, c=mmv(470, 150, 215), az=-48, el=25, d=2.45, lens=70),
    'aberta': dict(theta=TH_OPEN, travel=TRAVEL, ex=False, cut=False, bench=True, c=mmv(400, 60, 470), az=-42, el=17, d=3.7, lens=55),
    'explodida': dict(theta=0.0, travel=0.0, ex=True, cut=False, bench=False, c=mmv(520, 150, 420), az=-36, el=22, d=4.3, lens=60),
    # corte com a prensa inteira no quadro (nada cortado pela borda da imagem)
    'mecanismo': dict(theta=TH_C, travel=0.0, ex=False, cut=True, bench=False, c=mmv(480, 60, 185), az=-70, el=24, d=2.45, lens=70),
}


def bench_layout(S, on):
    """papel e feltro sobre a bancada, ao lado da mesa de entrada (render da prensa aberta)."""
    gp, gf = S['gpap'], S['gfel']
    tr = S['gtr'].location.copy()
    if on:
        gp.location = Vector((470.0, -250.0, 3.3)) * U - tr      # centro do papel (a borda cai 3 mm)
        gp.rotation_euler = (0, 0, math.radians(-7))
        gf.location = Vector((170.0, -265.0, 0.0)) * U - tr      # fundo do feltro na bancada
        gf.rotation_euler = (0, 0, math.radians(4))
    else:
        gp.location = S['rest']['pap'] * U
        gf.location = S['rest']['fel'] * U
        gp.rotation_euler = gf.rotation_euler = (0, 0, 0)


def configure_shot(S, name):
    sh = SHOTS[name]
    explode(S, False)
    set_pose(S, sh['theta'], sh['travel'])
    bench_layout(S, sh['bench'])
    section(S, sh['cut'])
    explode(S, sh['ex'])
    cam = bpy.data.objects['Cam_' + name]
    bpy.context.scene.camera = cam
    c = sh['c']
    place_cyc(S['cyc'], cam.location, c, 0.0)
    L = S['lights']
    tgt = Vector(c)
    k = max(1.0, sh['d'] / 3.0)
    for nm_, e0 in LIGHT_E.items():
        L[nm_].data.energy = e0 * k * k * sh.get('light', 1.0)
    place_light(L['key'], tgt, cam.location, 55, 42, 3.0 * k)
    place_light(L['fill'], tgt, cam.location, -75, 18, 3.8 * k)
    place_light(L['rim'], tgt, cam.location, 165, 38, 2.7 * k)
    place_light(L['top'], tgt, cam.location, 10, 80, 3.2 * k)
    bpy.context.view_layer.update()


def main():
    S = build_scene()
    setup_render()
    for nm, sh in SHOTS.items():
        loc = sph(sh['c'], sh['az'], sh['el'], sh['d'])
        camera('Cam_' + nm, S['C']['Estudio'], loc, sh['c'], sh['lens'], fstop=sh.get('f'), focus=sh.get('focus'))
    log('cena pronta:', len(S['objs']), 'peças')
    for nm in ONLY:
        if nm not in SHOTS:
            continue
        configure_shot(S, nm)
        fp = os.path.join(RENDERS, 'render-%s%s.png' % (nm, TAG))
        bpy.context.scene.render.filepath = fp
        t = time.time()
        bpy.ops.render.render(write_still=True)
        log('render', nm, '%.1fs' % (time.time() - t), fp)
    if SAVE_BLEND:
        configure_shot(S, 'conjunto')
        bpy.context.scene.render.filepath = os.path.join(RENDERS, 'render-')
        fp = os.path.join(OUT, 'prensa-r3.blend')
        bpy.ops.wm.save_as_mainfile(filepath=fp, compress=True)
        log('blend salvo', fp)


if __name__ == '__main__':
    main()
