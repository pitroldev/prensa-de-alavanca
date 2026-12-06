"""Auditoria automática das pranchas (desenho técnico).

Confere em todas as folhas, sem olhar o desenho:
  1. escala: cada cota escrita ÷ comprimento desenhado tem de bater com uma escala da folha;
  2. caligrafia: alturas de texto da série normalizada (NBR 8402 / ISO 3098) e mínimo para A4;
  3. legenda: nº do desenho, folha n/N, escala, símbolo do 1º diedro em todas;
  4. leiaute (no navegador): textos sobrepostos, nada fora do quadro, nada sobre a legenda.
uso: python tools/auditoria.py   (sai com código 1 se houver problema)
"""
import json, math, pathlib, re, sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import draw  # noqa: E402

ROOT = HERE.parent
REG = {"dims": [], "texts": [], "proj": 0}
cur = {"k": None}

SERIE = {2.5, 3.5, 5.0, 7.0}          # NBR 8402: alturas h normalizadas (mm)
MIN_TEXTO = 2.5                       # A4: cotas e notas
MIN_CAMPO = 1.8                       # nomes de campo da legenda e lista de itens (ISO 3098: 1,8 é tamanho nominal)

_text, _dh, _dv, _rh, _rv, _ps = (draw.Sheet.text, draw.Sheet.dim_h, draw.Sheet.dim_v,
                                  draw.Sheet.run_h, draw.Sheet.run_v, draw.Sheet.projection_symbol)


def num(lbl):
    m = re.search(r"(\d+(?:,\d+)?)", lbl.replace("Ø", ""))
    return float(m.group(1).replace(",", ".")) if m else None


def t_text(self, x, y, s, h=2.5, *a, **k):
    REG["texts"].append({"k": cur["k"], "h": h, "s": s, "x": x, "y": y, "campo": cur.get("campo", False)})
    return _text(self, x, y, s, h, *a, **k)


def t_dh(self, x1, y1, x2, y2, yd, txt, *a, **k):
    REG["dims"].append({"k": cur["k"], "L": abs(x2 - x1), "txt": txt, "at": (x1, yd)})
    return _dh(self, x1, y1, x2, y2, yd, txt, *a, **k)


def t_dv(self, x1, y1, x2, y2, xd, txt, *a, **k):
    REG["dims"].append({"k": cur["k"], "L": abs(y2 - y1), "txt": txt, "at": (xd, y1)})
    return _dv(self, x1, y1, x2, y2, xd, txt, *a, **k)


def t_rh(self, xo, yo, feats, yd, *a, **k):
    for f in feats:
        REG["dims"].append({"k": cur["k"], "L": abs(f[0] - xo), "txt": f[2], "at": (f[0], yd)})
    return _rh(self, xo, yo, feats, yd, *a, **k)


def t_rv(self, xo, yo, feats, xd, *a, **k):
    for f in feats:
        REG["dims"].append({"k": cur["k"], "L": abs(f[1] - yo), "txt": f[2], "at": (xd, f[1])})
    return _rv(self, xo, yo, feats, xd, *a, **k)


def t_ps(self, *a, **k):
    REG["proj"] += 1
    return _ps(self, *a, **k)


draw.Sheet.text, draw.Sheet.dim_h, draw.Sheet.dim_v = t_text, t_dh, t_dv
draw.Sheet.run_h, draw.Sheet.run_v, draw.Sheet.projection_symbol = t_rh, t_rv, t_ps
import sheets  # noqa: E402


def campo(fn):
    """textos de 1,8 mm só valem dentro da legenda e da lista de itens."""
    def w(*a, **k):
        cur["campo"] = True
        try:
            return fn(*a, **k)
        finally:
            cur["campo"] = False
    return w


sheets.parts_list = campo(sheets.parts_list)
sheets.frame_and_titleblock = campo(sheets.frame_and_titleblock)

probs = []
svgs = {}
if len(sheets.SHEETS) != sheets.NSHEETS:
    probs.append(f"{len(sheets.SHEETS)} folha(s) geradas; a legenda anuncia {sheets.NSHEETS}")
for k, fn in sheets.SHEETS.items():
    cur["k"] = k
    n0 = REG["proj"]
    svgs[k] = fn()
    if REG["proj"] - n0 != 1:
        probs.append(f"{k}: símbolo de projeção aparece {REG['proj'] - n0} vez(es)")
    num_f = int(k[1:])
    for need in (f"{sheets.PREFIX}-{num_f:02d}", f"{num_f:02d}/{sheets.NSHEETS:02d}"):
        if need not in svgs[k]:
            probs.append(f"{k}: legenda sem '{need}'")

for a in draw.AVISOS:
    probs.append("texto não cabe: " + a)

# 1. escala
ESC = {}
for k in sheets.SHEETS:
    tx = [t["s"] for t in REG["texts"] if t["k"] == k]
    decl = set()
    for s in tx:
        for m in re.finditer(r"(?:ESC(?:ALA|\.)\s*|^)1:(\d+)", s):
            decl.add(int(m.group(1)))
    ESC[k] = decl
print("escalas declaradas:", {k: sorted(v) for k, v in ESC.items()})
nd = 0
for d in REG["dims"]:
    v = num(d["txt"])
    if v is None or d["L"] < 1e-6 or d["txt"].strip() in ("0",):
        continue
    nd += 1
    r = v / d["L"]
    ok = any(abs(r - e) / e < 0.02 for e in ESC[d["k"]])
    if not ok:
        probs.append(f"{d['k']}: cota '{d['txt']}' desenhada com {d['L']:.2f} mm no papel "
                     f"(razão 1:{r:.2f}; escalas da folha {sorted(ESC[d['k']])}) em {tuple(round(a, 1) for a in d['at'])}")
print("cotas conferidas:", nd)

# 2. caligrafia
hs = {}
for t in REG["texts"]:
    hs.setdefault(t["k"], {}).setdefault(round(t["h"], 2), 0)
    hs[t["k"]][round(t["h"], 2)] += 1
print("alturas de texto por folha:", json.dumps(hs, sort_keys=True))
fora = {}
for t in REG["texts"]:
    h = round(t["h"], 2)
    if h in SERIE or (h == MIN_CAMPO and t["campo"]):
        continue
    fora.setdefault((t["k"], h), []).append(t["s"])
for (k, h), ss in sorted(fora.items()):
    probs.append(f"{k}: {len(ss)} texto(s) com h = {h} mm (fora da série 2,5/3,5/5/7), ex.: {ss[:3]}")

# 4. leiaute no navegador
F = draw.FRAME
TBY = F["y1"] - draw.TB_H
page = ["<!doctype html><meta charset=utf-8><style>body{margin:0}.pg{width:840px}" + draw.__dict__.get("DT_CSS", "")
        + "</style>"]
from preview import DT_CSS  # noqa: E402
page = ["<!doctype html><meta charset=utf-8><style>body{margin:0}.pg{width:840px}" + DT_CSS + "</style>"]
for k, s in svgs.items():
    page.append(f'<div class="pg" id="{k}">{s}</div>')
out = ROOT / "build" / "auditoria"
out.mkdir(parents=True, exist_ok=True)
(out / "folhas.html").write_text("\n".join(page), encoding="utf-8")
from playwright.sync_api import sync_playwright  # noqa: E402
JS = r"""([k, fx0, fy0, fx1, fy1, tby]) => {
  const svg = document.querySelector('#' + k + ' svg'), r0 = svg.getBoundingClientRect(), vb = svg.viewBox.baseVal;
  const s = vb.width / r0.width, R = [];
  const box = (e) => { const r = e.getBoundingClientRect();
    return [ (r.left - r0.left) * s + vb.x, (r.top - r0.top) * s + vb.y, (r.right - r0.left) * s + vb.x, (r.bottom - r0.top) * s + vb.y ]; };
  const els = [...svg.querySelectorAll('text')].filter(t => t.textContent.trim());
  // texto: caixa da tinta (cap height) e não a caixa da fonte, para não acusar linhas vizinhas de uma nota
  const T = els.map(t => { const b = box(t), rot = (t.getAttribute('transform') || '').includes('rotate');
    const fsz = parseFloat(t.getAttribute('font-size')) || 3, cap = fsz * 0.716;
    let bb;
    if (!rot) { const y = parseFloat(t.getAttribute('y')); bb = [b[0], y - cap, b[2], y]; }
    else { const x = parseFloat(t.getAttribute('x')); bb = [x - cap, b[1], x, b[3]]; }
    return { t: t.textContent.trim(), b: bb, tb: false }; });
  // marca os textos da legenda (abaixo de tby e dentro do quadro)
  for (const o of T) o.tb = o.b[1] >= tby - 0.01;
  for (let i = 0; i < T.length; i++) for (let j = i + 1; j < T.length; j++) {
    const a = T[i].b, b = T[j].b, w = Math.min(a[2], b[2]) - Math.max(a[0], b[0]), h = Math.min(a[3], b[3]) - Math.max(a[1], b[1]);
    if (w > 0.25 && h > 0.25) R.push(`textos sobrepostos: "${T[i].t}" × "${T[j].t}" (${w.toFixed(1)} × ${h.toFixed(1)} mm)`); }
  for (const o of T) { const b = o.b;
    if (b[0] < fx0 - 0.01 || b[2] > fx1 + 0.01 || b[1] < fy0 - 0.01 || b[3] > fy1 + 0.01) R.push(`texto fora do quadro: "${o.t}"`);
    else if (!o.tb && b[3] > tby + 0.3) R.push(`texto invade a legenda: "${o.t}" (até y ${b[3].toFixed(1)})`); }
  // qualquer linha do desenho (contorno, cota, chamada, eixo, oculta, legenda) atravessando texto:
  // a escrita não pode ser cortada por linha
  const TIPOS = new Set(['dt-k', 'dt-k3', 'dt-f', 'dt-n', 'dt-h', 'dt-c', 'dt-p']);
  const segs = [];
  for (const e of svg.querySelectorAll('line,rect,polyline,polygon')) {
    const c = e.getAttribute('class') || '';
    if (!TIPOS.has(c)) continue;
    if (e.closest('clipPath,defs,[clip-path]')) continue;
    const P = [];
    if (e.tagName === 'line') P.push([+e.getAttribute('x1'), +e.getAttribute('y1'), +e.getAttribute('x2'), +e.getAttribute('y2')]);
    else if (e.tagName === 'rect') { const x = +e.getAttribute('x'), y = +e.getAttribute('y'), w = +e.getAttribute('width'), h = +e.getAttribute('height');
      P.push([x, y, x + w, y], [x + w, y, x + w, y + h], [x, y + h, x + w, y + h], [x, y, x, y + h]); }
    else { const p = e.getAttribute('points').trim().split(/\s+/).map(q => q.split(',').map(Number));
      for (let i = 0; i + 1 < p.length; i++) P.push([...p[i], ...p[i + 1]]);
      if (e.tagName === 'polygon') P.push([...p[p.length - 1], ...p[0]]); }
    if (e.getAttribute('transform')) continue;
    segs.push(...P.map(q => [...q, c])); }
  const cruza = (b, q) => {   // segmento q corta o interior da caixa b (encolhida 0,2 mm)?
    const x0 = b[0] + .2, y0 = b[1] + .2, x1 = b[2] - .2, y1 = b[3] - .2; if (x1 <= x0 || y1 <= y0) return false;
    let [ax, ay, bx, by] = q, t0 = 0, t1 = 1; const dx = bx - ax, dy = by - ay;
    for (const [p, qq] of [[-dx, ax - x0], [dx, x1 - ax], [-dy, ay - y0], [dy, y1 - ay]]) {
      if (p === 0) { if (qq < 0) return false; } else { const r = qq / p; if (p < 0) { if (r > t1) return false; if (r > t0) t0 = r; } else { if (r < t0) return false; if (r < t1) t1 = r; } } }
    return t1 - t0 > 1e-6; };
  for (const o of T) for (const q of segs) if (cruza(o.b, q)) { R.push(`linha (${q[4]}) atravessa o texto "${o.t}" em x ${o.b[0].toFixed(1)}–${o.b[2].toFixed(1)}, y ${o.b[1].toFixed(1)}–${o.b[3].toFixed(1)}; linha ${q.slice(0, 4).map(v => (+v).toFixed(1)).join(", ")}`); break; }
  // geometria (tudo o que não é texto) fora do quadro
  for (const e of svg.querySelectorAll('line,polyline,polygon,rect,circle,path')) {
    if (e.closest('clipPath,defs,[clip-path]')) continue;
    if (e.tagName === 'rect' && +e.getAttribute('width') >= 209 && +e.getAttribute('height') >= 296) continue;   // fundo da página
    const b = box(e);
    if (b[0] < fx0 - 0.6 || b[2] > fx1 + 0.6 || b[1] < fy0 - 0.6 || b[3] > fy1 + 0.6)
      R.push(`${e.tagName} fora do quadro em (${b.map(v => v.toFixed(1)).join(', ')})`); }
  return R; }"""
with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge")
    pg = b.new_page(viewport={"width": 900, "height": 1200})
    pg.goto((out / "folhas.html").as_uri())
    pg.wait_for_timeout(300)
    for k in svgs:
        for r in pg.evaluate(JS, [k, F["x0"], F["y0"], F["x1"], F["y1"], TBY]):
            probs.append(f"{k}: {r}")
    b.close()

print()
print(f"{len(probs)} problema(s)")
for x in probs:
    print(" -", x)
sys.exit(1 if probs else 0)
