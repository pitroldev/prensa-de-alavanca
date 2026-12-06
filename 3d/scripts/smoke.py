# Teste rápido da geometria R3: constrói, instancia e confere malhas fechadas e volumes.
#   blender -b --factory-startup -P smoke.py
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, bmesh
import prensa_geom as pg
spec = pg.load_spec()
for kw in (dict(s=0.05, detail=False, bevel=0.0), dict(s=0.0, detail=True, bevel=0.8)):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    t = time.time()
    parts = pg.build(spec, **kw)
    t1 = time.time()
    objs = pg.instantiate(parts, bpy.context.scene.collection, smooth_angle=35 if kw['detail'] else None)
    t2 = time.time()
    bad = []
    nv = 0
    for n, o in objs.items():
        bm = bmesh.new()
        bm.from_mesh(o.data)
        nm = [e for e in bm.edges if not e.is_manifold]
        vol = bm.calc_volume()
        nv += len(bm.verts)
        if nm or vol <= 0 or len(bm.faces) == 0:
            bad.append((n, len(nm), round(vol * 1e9, 2), len(bm.faces)))
        bm.free()
    print("KW", kw, "parts", len(parts), "build %.1fs inst %.1fs" % (t1 - t, t2 - t1), "verts", nv)
    print("BAD", bad)
print('stack', pg.stack_height(), 'theta_c', pg.theta_contact(spec))
