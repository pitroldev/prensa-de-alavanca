"""Folhas de desenho da Prensa de alavanca R3 (A4 retrato, 1º diedro).

A geometria vem de spec/prensa-r3-geometria.json (gerada por tools/gera_spec.py).
Sistema do conjunto: X para a frente (lado de quem opera), Y para a direita, Z para cima.
"""
import json
import math
import pathlib

from draw import (Sheet, frame_and_titleblock, notes_block, text_w, fmt, cabe, quebra,
                  FRAME, ARROW_L)

ROOT = pathlib.Path(__file__).resolve().parent.parent
SPEC = json.loads((ROOT / "spec" / "prensa-r3-geometria.json").read_text(encoding="utf-8"))
PT = SPEC["parts"]
HW = SPEC["hardware"]
LEV = SPEC["lever"]
T = SPEC["plywood_thickness"]
PREFIX = SPEC["drawing_prefix"]
TITLE = "PRENSA DE ALAVANCA · PROJETO DE FABRICAÇÃO"
NSHEETS = 9

PIV = (LEV["pivot_axis"]["X"], LEV["pivot_axis"]["Z"])
KX = HW["K"]["cyl"]["X"]
TH_MIN = LEV["theta_min_deg"]
TH_OPEN = LEV["theta_open_deg"]
D_ROD = HW["K"]["cyl"]["d"]


def nb(v, d=None):
    """número no padrão brasileiro (vírgula decimal)."""
    s = fmt(round(v, d)) if d is not None else fmt(v)
    return s.replace(".", ",")


def box(p, i=0):
    d = PT[p]
    return d["boxes"][i] if "boxes" in d else d["box"]


def hole(p, hid):
    return next(h for h in PT[p]["holes"] if h["id"] == hid)


def span(b, ax):
    return b[ax][1] - b[ax][0]


def tb(part, scale, material, qty, num, **kw):
    d = dict(title=TITLE, part=part, scale=scale, material=material, qty=qty,
             dwg=f"{PREFIX}-{num:02d}", sheet=f"{num:02d}/{NSHEETS:02d}",
             rev_note=f"{SPEC['revision']} · para fabricação", rev=SPEC['revision'])
    d.update(kw)
    return d


# ---------------------------------------------------------------------------
# pilha usada nos cortes (exemplo do JSON: matriz de madeira de 18 mm, calços 6 + 3)
# ---------------------------------------------------------------------------
EX = next(e for e in SPEC["stack"]["examples"] if abs(e["altura"] - 18.0) < 0.01)
Z_TAMPO = box("C")["Z"][1]
Z_FACE = box("G")["Z"][0]


def stack_layers():
    """de baixo para cima: bandeja, matriz, papel, feltro, calços (presos sob a face G)."""
    out = [("P", Z_TAMPO, Z_TAMPO + 6, "bandeja"),
           ("mat", Z_TAMPO + 6, Z_TAMPO + 6 + EX["altura"], "matriz")]
    zq = Z_FACE
    qs = []
    for c in sorted(EX["calcos"], reverse=True):          # o mais grosso encostado na face G
        qs.append(("Q", zq - c, zq, f"calço {c}"))
        zq -= c
    out.append(("R", zq - 3, zq, "feltro"))               # o papel (0,3) fica comprimido sob o feltro
    out += qs[::-1]
    return out, Z_TAMPO + 6 + EX["altura"]


LAYERS, Z_PAPEL = stack_layers()
L_P, L_MAT, L_R, L_Q1, L_Q2 = LAYERS                       # L_Q1 = calço de baixo, L_Q2 = calço junto da face G
QB = PT["Q"]["box_exemplo"]                                # calços: mesma planta da face G
PAPER_X0 = next(st["box"]["X"][1] for st in PT["S"]["strips"] if st["fn"] == "papel, fundo")


def lever_pt(x, z, th):
    """ponto (x, z) do sistema local da alavanca (origem no pivô) girado de th graus."""
    a = math.radians(th)
    return (PIV[0] + x * math.cos(a) - z * math.sin(a), PIV[1] + x * math.sin(a) + z * math.cos(a))


ARM = box("H", 0)
ARM_LOC = [(ARM["X"][0] - PIV[0], ARM["Z"][0] - PIV[1]), (ARM["X"][1] - PIV[0], ARM["Z"][0] - PIV[1]),
           (ARM["X"][1] - PIV[0], ARM["Z"][1] - PIV[1]), (ARM["X"][0] - PIV[0], ARM["Z"][1] - PIV[1])]
JB = [box("J", 0), box("J", 1)]                       # empunhadura: duas camadas deitadas sobre os braços
J_ALL = {"X": JB[0]["X"], "Y": JB[0]["Y"], "Z": [JB[0]["Z"][0], JB[1]["Z"][1]]}
JX = (J_ALL["X"][0] + J_ALL["X"][1]) / 2
J_LOC = [(J_ALL["X"][0] - PIV[0], J_ALL["Z"][0] - PIV[1]), (J_ALL["X"][1] - PIV[0], J_ALL["Z"][0] - PIV[1]),
         (J_ALL["X"][1] - PIV[0], J_ALL["Z"][1] - PIV[1]), (J_ALL["X"][0] - PIV[0], J_ALL["Z"][1] - PIV[1])]
Z_OPEN_MAX = max(lever_pt(x, z, TH_OPEN)[1] for x, z in ARM_LOC + J_LOC)


# ---------------------------------------------------------------------------
# vista: mapeia coordenadas do modelo (a, b) para o papel
# ---------------------------------------------------------------------------
class View:
    def __init__(self, S, ox, oy, s, h="X", v="Z", hs=1, vs=-1):
        self.S, self.ox, self.oy, self.s = S, ox, oy, s
        self.h, self.v, self.hs, self.vs = h, v, hs, vs

    def x(self, a):
        return self.ox + self.hs * a * self.s

    def y(self, b):
        return self.oy + self.vs * b * self.s

    def p(self, a, b):
        return (self.x(a), self.y(b))

    def _r(self, a0, a1, b0, b1):
        x0, x1 = sorted((self.x(a0), self.x(a1)))
        y0, y1 = sorted((self.y(b0), self.y(b1)))
        return x0, y0, x1 - x0, y1 - y0

    def rect(self, a0, a1, b0, b1, c="k", fill="#fff"):
        x, y, w, h = self._r(a0, a1, b0, b1)
        self.S.rect(x, y, w, h, c, fill=fill)

    def box(self, b, c="k", fill="#fff"):
        self.rect(b[self.h][0], b[self.h][1], b[self.v][0], b[self.v][1], c, fill)

    def sec(self, a0, a1, b0, b1, ang=45, step=1.5, c="k"):
        """seção cortada: fundo branco, hachura e contorno."""
        x, y, w, h = self._r(a0, a1, b0, b1)
        self.S.rect(x, y, w, h, c, fill="#fff")
        self.S.hatch_rect(x, y, w, h, step=step, ang=ang)
        self.S.rect(x, y, w, h, c)

    def opn(self, a0, a1, b0, b1, c="k", ang=None, step=1.5):
        """retângulo interrompido em a1 (linha de ruptura desenhada à parte); hachurado se ang."""
        x, y, w, h = self._r(a0, a1, b0, b1)
        self.S.rect(x, y, w, h, "a", fill="#fff")
        if ang is not None:
            self.S.hatch_rect(x, y, w, h, step=step, ang=ang)
        self.S.pline([(self.x(a1), self.y(b0)), (self.x(a0), self.y(b0)), (self.x(a0), self.y(b1)),
                      (self.x(a1), self.y(b1))], c)

    def line(self, a0, b0, a1, b1, c="k"):
        self.S.line(self.x(a0), self.y(b0), self.x(a1), self.y(b1), c)

    def circle(self, a, b, r, c="k", fill=None):
        self.S.circle(self.x(a), self.y(b), r * self.s, c, fill=fill)

    def poly(self, pts, c="p", close=True, fill=None):
        self.S.pline([self.p(a, b) for a, b in pts], c, close=close, fill=fill)

    def cl_h(self, b, a0, a1):
        self.S.cl(self.x(a0), self.y(b), self.x(a1), self.y(b))

    def cl_v(self, a, b0, b1):
        self.S.cl(self.x(a), self.y(b0), self.x(a), self.y(b1))

    def cmark(self, a, b, r, ext=2.0):
        self.S.centermark(self.x(a), self.y(b), r * self.s, ext)


def ball(S, bx, by, label, tx, ty, end="dot"):
    """balão; marcas de duas letras (W1…W4) em 2,5 mm para caber no círculo."""
    S.balloon(bx, by, label, tx, ty, h=2.5 if len(label) > 1 else 3.5, end=end)


def zig(S, x0, y0, x1, y1, amp=1.2):
    """linha de ruptura (contínua estreita, em zigue-zague no meio)."""
    L = math.hypot(x1 - x0, y1 - y0)
    ux, uy = (x1 - x0) / L, (y1 - y0) / L
    nx, ny = -uy, ux
    m = L / 2
    pts = [(x0 - ux * 1.5, y0 - uy * 1.5), (x0 + ux * (m - 2), y0 + uy * (m - 2)),
           (x0 + ux * (m - 0.7) + nx * amp, y0 + uy * (m - 0.7) + ny * amp),
           (x0 + ux * (m + 0.7) - nx * amp, y0 + uy * (m + 0.7) - ny * amp),
           (x0 + ux * (m + 2), y0 + uy * (m + 2)), (x1 + ux * 1.5, y1 + uy * 1.5)]
    S.pline(pts, "n")


def cut_end(S, x, y, along, look, label, h=5.0):
    """extremidade da linha de corte (ISO 128-40): traço largo, seta no sentido de observação e letra."""
    ax, ay = along
    lx, ly = look
    S.line(x, y, x + ax * 6, y + ay * 6, "k")
    ex, ey = x + ax * 5, y + ay * 5
    S.line(ex, ey, ex + lx * 4.5, ey + ly * 4.5, "n")
    S.arrow(ex + lx * 7, ey + ly * 7, math.atan2(ly, lx))
    tx, ty = ex + lx * 9.5, ey + ly * 9.5
    if abs(lx) > 0.5:          # seta horizontal: letra ao lado
        S.text(tx + (0 if lx > 0 else 0), ty + h / 2, label, h, "start" if lx > 0 else "end")
    else:
        S.text(tx, ty + (h if ly > 0 else 0), label, h, "middle")


def view_title(S, x, y, s1, s2=None, anchor="start", h=3.5):
    S.text(x, y, s1, h, anchor, bold=True)
    if s2:
        S.text(x, y + 4.2, s2, 2.5, anchor)


def table(S, x, y, rows, widths, head, h=2.5, rh=5.0, title=None, align=None):
    """tabela com texto de 2,5 mm (as de 1,8 mm ficam só na lista de peças)."""
    if title:
        S.text(x, y - 2.0, title, 2.5, bold=True)
    W = sum(widths)
    n = len(rows) + 1
    S.rect(x, y, W, rh * n, "k3", fill="#fff")
    S.line(x, y + rh, x + W, y + rh, "k3")
    for i in range(2, n):
        S.line(x, y + i * rh, x + W, y + i * rh, "n")
    xx = x
    for w in widths[:-1]:
        xx += w
        S.line(xx, y, xx, y + rh * n, "n")
    for r, row in enumerate([head] + rows):
        xx = x
        for j, (w, cell) in enumerate(zip(widths, row)):
            cabe(cell, h, w - 2.0, "tabela")
            if align and align[j] == "c":
                S.text(xx + w / 2, y + r * rh + rh / 2 + h / 2, cell, h, "middle", bold=(r == 0), halo=False)
            else:
                S.text(xx + 1.2, y + r * rh + rh / 2 + h / 2, cell, h, bold=(r == 0), halo=False)
            xx += w
    return y + rh * n


def parts_list(S, x0, y_top, rows, widths, head, rh=3.1, h=1.8, center=(0, 2, 5)):
    """lista de peças (texto de 1,8 mm, como os campos da legenda)."""
    allr = [head] + rows
    n = len(allr)
    W = sum(widths)
    S.rect(x0, y_top, W, n * rh, "k3", fill="#fff")
    for i in range(1, n):
        S.line(x0, y_top + i * rh, x0 + W, y_top + i * rh, "k3" if i == 1 else "n")
    xx = x0
    for w in widths[:-1]:
        xx += w
        S.line(xx, y_top, xx, y_top + n * rh, "n")
    for i, row in enumerate(allr):
        yb = y_top + (i + 1) * rh
        xx = x0
        for j, (w, cell) in enumerate(zip(widths, row)):
            mid = j in center
            cabe(cell, h, w - 1.6, "lista de peças")
            S.text(xx + w / 2 if mid else xx + 0.9, yb - rh / 2 + h / 2, cell, h,
                   "middle" if mid else "start", bold=(i == 0), halo=False)
            xx += w
    return y_top + n * rh


def dims3(p):
    a, b, c = PT[p]["size"]
    return f"{nb(a)} × {nb(b)} × {nb(c)}"


def rod_len(k):
    c = HW[k]["cyl"] if "cyl" in HW[k] else HW[k]["cyls"][0]
    return c["Y"][1] - c["Y"][0]


BOM = [
    ("A", "Longarina", PT["A"]["qty"], "compensado 18", dims3("A"), "05"),
    ("B", "Travessa do berço", PT["B"]["qty"], "compensado 18", dims3("B"), "05"),
    ("C", "Tampo do berço", PT["C"]["qty"], "compensado 18", dims3("C"), "05"),
    ("D", "Torre", PT["D"]["qty"], "compensado 18", dims3("D"), "06"),
    ("E", "Encosto da alavanca", PT["E"]["qty"], "compensado 18", dims3("E"), "06"),
    ("O", "Batente da bandeja", PT["O"]["qty"], "compensado 18", dims3("O"), "05"),
    ("F", "Lâmina do prato", PT["F"]["qty"], "compensado 18", dims3("F"), "07"),
    ("G", "Face do prato", PT["G"]["qty"], "compensado 18", dims3("G"), "07"),
    ("H", "Braço (camada)", PT["H"]["qty"], "compensado 18", dims3("H"), "08"),
    ("I", "Travessa da alavanca", PT["I"]["qty"], "compensado 18", dims3("I"), "08"),
    ("J", "Empunhadura (camada)", PT["J"]["qty"], "compensado 18", dims3("J"), "08"),
    ("K", "Eixo do prato", HW["K"]["qty"], "aço trefilado", f"Ø{nb(D_ROD)} × {nb(rod_len('K'))}", "08"),
    ("L", "Pino do pivô", HW["L"]["qty"], "aço trefilado", f"Ø{nb(D_ROD)} × {nb(rod_len('L'))}", "08"),
    ("M", "Arruela lisa 3/4\"", HW["M"]["qty"], "aço", "Ø20 × Ø37 × 2,5", "08"),
    ("N", "Trava (arruela larga)", HW["N"]["qty"], "aço", "Ø40, furo 5 a 6,5", "08"),
    ("P", "Bandeja", PT["P"]["qty"], "MDF 6", dims3("P"), "09"),
    ("Q", "Calço", PT["Q"]["qty"], "MDF", f"{nb(span(QB, 'X'))} × {nb(span(QB, 'Y'))} × 18/6/3", "09"),
    ("R", "Feltro de prensa", PT["R"]["qty"], "feltro de lã", dims3("R"), "09"),
    ("S", "Tira de registro", PT["S"]["qty"], "MDF 3", "tiras, ver folha 09", "09"),
    ("W1", "Parafuso cab. chata", HW["W1"]["qty"], "aço zincado", "4,5 × 50", "—"),
    ("W2", "Parafuso cab. chata", HW["W2"]["qty"], "aço zincado", "5 × 70", "—"),
    ("W3", "Parafuso cab. panela", HW["W3"]["qty"], "aço zincado", "4,5 × 16", "—"),
    ("W4", "Parafuso cab. chata", HW["W4"]["qty"], "aço zincado", "4 × 30", "—"),
    ("—", "Cola resistente à água", "—", "PVA", HW["cola"]["qty"], "—"),
]


# =====================================================================
# FOLHA 01 — CONJUNTO GERAL (1:10)
# =====================================================================
def f01():
    S = Sheet()
    s = 0.1
    # ---------------- vista lateral (observador em −Y: X para a direita) ----------------
    V = View(S, 57.0, 122.0, s, "X", "Z", 1, -1)
    V.box(box("F", 0))
    V.box(box("G"))
    for (k, z0, z1, _n) in LAYERS:
        if k == "mat":
            V.rect(75, 285, z0, z1)
        elif k == "R":
            V.rect(60, 300, z0, z1)
        elif k == "Q":
            V.rect(QB["X"][0], QB["X"][1], z0, z1)
        else:
            V.rect(box("P")["X"][0], box("P")["X"][1], z0, z1)
    V.box(box("C"))
    V.box(box("A", 0))
    V.box(box("H", 0))
    wI = HW["W2"]["positions"]["braço_em_travessa_I"]
    for z in wI["at_Z"]:
        V.circle(wI["at_X"][0], z, 5, "n", fill="#fff")
    for (u, z) in W4_ARM:
        V.circle(ARM["X"][0] + u, ARM["Z"][0] + z, 4, "n", fill="#fff")
    for b in JB:
        V.box(b)
    V.box(box("D", 0))
    xt = box("D", 0)["X"][1]
    for z in (ARM["Z"][0], ARM["Z"][1]):
        V.line(ARM["X"][0], z, xt, z, "h")
    V.line(ARM["X"][0], ARM["Z"][0], ARM["X"][0], ARM["Z"][1], "h")
    g = box("G")
    V.line(g["X"][0], g["Z"][0], xt, g["Z"][0], "h")
    V.line(g["X"][0], g["Z"][0], g["X"][0], ARM["Z"][0], "h")
    w2 = HW["W2"]["positions"]["torre_longarina_travessa"]
    for X in w2["at_X"]:
        for z in w2["at_Z"]:
            V.circle(X, z, 5, "n", fill="#fff")
    V.circle(PIV[0], PIV[1], D_ROD / 2, "k", fill="#fff")
    nL = HW["N"]["discs"][0]
    V.circle(nL["X"], nL["Z"], nL["d"] / 2, "k", fill="#fff")
    V.circle(nL["X"], nL["Z"], 4.5, "n")
    V.circle(KX, PIV[1], D_ROD / 2, "h")
    V.cmark(PIV[0], PIV[1], D_ROD / 2, 1.5)
    V.cmark(KX, PIV[1], D_ROD / 2, 1.5)
    for th in (TH_OPEN, TH_MIN):
        V.poly([lever_pt(x, z, th) for x, z in ARM_LOC], "p")
        V.poly([lever_pt(x, z, th) for x, z in J_LOC], "p")
    jx, jz = lever_pt(J_LOC[2][0], J_LOC[2][1], TH_OPEN)
    S.text(V.x(jx) + 7.0, V.y(Z_OPEN_MAX) - 2.5, f"ABERTA ({nb(TH_OPEN, 0)}°)", 2.5)
    jx, jz = lever_pt(J_LOC[1][0], J_LOC[1][1], TH_MIN)
    S.text(V.x(jx) + 2.0, V.y(jz) + 1.0, f"MAIS BAIXA ({nb(TH_MIN, 1).replace('-', '−')}°)", 2.5)
    xmin = min(lever_pt(x, z, TH_OPEN)[0] for x, z in ARM_LOC)
    xd1 = V.x(xmin) - 5
    S.dim_v(V.x(0), V.y(0), V.x(0), V.y(380), xd1, "380")
    top_pt = max((lever_pt(x, z, TH_OPEN) for x, z in ARM_LOC + J_LOC), key=lambda p: p[1])
    S.dim_v(V.x(0) - 0.5, V.y(0), V.x(top_pt[0]) - 1, V.y(top_pt[1]), xd1 - 7, f"≈{nb(Z_OPEN_MAX, 0)}")

    # ---------------- vista superior (abaixo; Y para cima) ----------------
    U = View(S, V.ox, 175.5, s, "X", "Y", 1, -1)
    for i in range(2):
        U.box(box("A", i))
    for b in PT["B"]["boxes"]:
        U.box(b)
    U.box(box("C"))
    U.box(box("P"))
    for st in PT["S"]["strips"]:
        U.box(st["box"])
    U.box(box("O"))
    U.box(box("F", 0) | {"Y": [box("F", 0)["Y"][0], box("F", 9)["Y"][1]]})
    for i in range(1, 10):
        yb = box("F", i)["Y"][0]
        U.line(60, yb, 300, yb, "n")
    jy = J_ALL["Y"]
    for i in range(4):
        U.box(box("H", i))
    U.box(box("I"))
    U.box(J_ALL)
    for i in range(2):
        U.box(box("E", i))
    for i in range(2):
        U.box(box("D", i))
    for d in HW["N"]["discs"]:
        U.rect(d["X"] - d["d"] / 2, d["X"] + d["d"] / 2, d["Y"][0], d["Y"][1])
    w2j = HW["W2"]["positions"]["empunhadura_em_braço"]
    for X, Y in w2j["at_XY"]:
        U.circle(X, Y, 5, "n")
    cut_end(S, U.x(-6), U.y(150), (-1, 0), (0, -1), "A", 3.5)
    cut_end(S, U.x(ARM["X"][1]) + 17, U.y(150), (1, 0), (0, -1), "A", 3.5)
    cut_end(S, U.x(KX), U.y(0) + 1.5, (0, 1), (-1, 0), "B", 3.5)
    cut_end(S, U.x(KX), U.y(300) - 1.5, (0, -1), (-1, 0), "B", 3.5)
    S.dim_h(U.x(0), V.y(0) + 1, U.x(840), U.y(box("A", 1)["Y"][1]), V.y(0) + 6.5, "840")
    S.dim_h(U.x(0), V.y(0) + 1, U.x(ARM["X"][1]), U.y(ARM_Y_TOP), V.y(0) + 12.5, "970")
    S.dim_v(U.x(box("D", 1)["X"][1]), U.y(300), U.x(box("D", 0)["X"][1]), U.y(0), U.x(ARM["X"][1]) + 6, "300")
    S.dim_v(U.x(J_ALL["X"][1]), U.y(jy[1]), U.x(J_ALL["X"][1]), U.y(jy[0]), U.x(ARM["X"][1]) + 13, "450")

    # ---------------- vista frontal (de quem opera; Y para a direita) ----------------
    Fv = View(S, 57.0, 234.0, s, "Y", "Z", 1, -1)
    Fv.box(box("E", 1))
    for i in range(2):
        Fv.box(box("D", i))
    Fv.box(box("F", 0) | {"Y": [60, 240]})
    Fv.box(box("G"))
    for (k, z0, z1, _n) in LAYERS:
        if k == "mat":
            Fv.rect(76, 224, z0, z1)
        elif k in ("R", "Q"):
            Fv.rect(60, 240, z0, z1)
        else:
            Fv.rect(box("P")["Y"][0], box("P")["Y"][1], z0, z1)
    Fv.box(box("C"))
    Fv.box(box("I"))
    for i in range(2):
        Fv.box(box("A", i))
    Fv.box(box("B", 10))
    for i in range(4):
        Fv.box(box("H", i))
    for b in JB:
        Fv.box(b)
    for d in HW["N"]["discs"]:
        Fv.rect(d["Y"][0], d["Y"][1], d["Z"] - d["d"] / 2, d["Z"] + d["d"] / 2)
    Fv.cl_v(150, -8, 395)
    S.dim_h(Fv.x(0), Fv.y(0), Fv.x(300), Fv.y(0), Fv.y(0) + 6, "300")
    S.dim_h(Fv.x(jy[0]), Fv.y(J_ALL["Z"][0]), Fv.x(jy[1]), Fv.y(J_ALL["Z"][0]), Fv.y(0) + 12, "450")
    S.dim_v(Fv.x(0), Fv.y(0), Fv.x(0), Fv.y(380), Fv.x(jy[0]) - 4, "380")
    view_title(S, 118, 200, "VISTA FRONTAL (DE QUEM OPERA)", "ESCALA 1:10 · Y para a direita")

    # ---------------- balões ----------------
    B = lambda *a, **k: ball(S, *a, **k)
    # vista lateral: acima do braço, à direita e junto da torre
    B(112, 88.6, "H", V.x(560), V.y(275))
    B(122, 88.6, "W4", V.x(ARM["X"][0] + W4_ARM[2][0]), V.y(ARM["Z"][0] + W4_ARM[2][1]))
    B(132, 88.6, "W2", V.x(wI["at_X"][0]), V.y(wI["at_Z"][1]))
    B(162, 96, "J", V.x(JX) + 1.5, V.y(J_ALL["Z"][1]) + 1.2)
    B(152, 125.5, "A", V.x(780), V.y(50))
    B(49.5, 90, "D", V.x(20), V.y(300))
    B(86, 54, "K", V.x(KX) + 0.7, V.y(PIV[1]) - 0.7, end="arrow")
    B(78, 64, "L", V.x(PIV[0]) + 0.6, V.y(PIV[1]) - 0.8)
    B(49.5, 99, "N", V.x(nL["X"] - 15), V.y(nL["Z"] - 7))
    B(49.5, 108, "W3", V.x(nL["X"]) - 0.3, V.y(nL["Z"]) + 0.3)
    w1e = HW["W1"]["positions"]["torre_em_encosto"]
    for X in w1e["at_X"]:
        V.circle(X, w1e["at_Z"][0], 4.5, "n", fill="#fff")
    B(76, 30, "W1", V.x(w1e["at_X"][1]), V.y(w1e["at_Z"][0]))
    # vista superior: à esquerda e à direita
    B(34, 139, "E", U.x(42), U.y(270))
    B(34, 147.5, "O", U.x(9), U.y(200))
    B(34, 160, "S", U.x(21), U.y(130))
    B(34, 168, "F", U.x(200), U.y(100))
    B(44, 177, "M", U.x(PIV[0]), U.y(20.5), end="arrow")
    B(187, 138, "W2", U.x(w2j["at_XY"][3][0]), U.y(w2j["at_XY"][3][1]))
    B(196, 141, "B", U.x(831), U.y(200))
    B(187, 153, "I", U.x(590), U.y(150))
    B(187, 176, "P", U.x(325), U.y(70))
    view_title(S, 160, 112, "VISTA LATERAL", "ESCALA 1:10")
    view_title(S, 100, 186, "VISTA SUPERIOR", "ESCALA 1:10")
    # vista frontal
    B(104, 210, "G", Fv.x(150), Fv.y(163))
    B(114, 216, "Q", Fv.x(200), Fv.y((L_Q2[1] + L_Q2[2]) / 2))
    B(104, 222, "R", Fv.x(220), Fv.y((L_R[1] + L_R[2]) / 2))
    B(114, 228, "P", Fv.x(275), Fv.y((L_P[1] + L_P[2]) / 2))
    B(104, 236, "C", Fv.x(235), Fv.y(104))
    S.text(124, 216, "Pilha do exemplo: matriz de madeira", 2.5)
    S.text(124, 220.2, f"de 18 mm; calços {' + '.join(str(c) for c in sorted(EX['calcos'], reverse=True))} presos", 2.5)
    S.text(124, 224.4, "sob a face G (ver folhas 02 e 09).", 2.5)
    S.text(124, 232, "Corte A–A: folha 02. Corte B–B: folha 03.", 2.5)
    parts_list(S, 95.0, 9.5, [[r[0], r[1], str(r[2]), r[3], r[4], r[5]] for r in BOM],
               [11, 31, 8, 20, 27, 10.5], ["MARCA", "DENOMINAÇÃO", "QTD.", "MATERIAL", "DIMENSÕES (mm)", "FOLHA"], rh=3.0)
    frame_and_titleblock(S, tb("CONJUNTO GERAL", "1:10", "conforme a lista de peças", "1 conjunto", 1))
    return S.svg("Folha 01 — Conjunto geral, escala 1:10")

# =====================================================================
# FOLHA 02 — CORTE LONGITUDINAL A–A DO CABEÇOTE (1:2)
# =====================================================================
XB = 310.0          # ruptura à direita


def f02():
    S = Sheet()
    s = 0.5
    V = View(S, 44.0, 215.0, s, "X", "Z", 1, -1)
    d = box("D", 1)
    V.rect(0, d["X"][1], 0, d["Z"][1])                       # torre direita, ao fundo
    V.opn(0, XB, 0, 100)                                     # longarina direita, ao fundo
    V.opn(ARM["X"][0], XB, ARM["Z"][0], ARM["Z"][1])         # braço direito, atrás do plano
    for i, b in enumerate(PT["B"]["boxes"]):
        if b["X"][1] <= XB:
            V.sec(b["X"][0], b["X"][1], 0, 100, ang=45 if i % 2 else 135, step=2.0)
    V.opn(0, XB, 100, 118, ang=45, step=2.0)                 # tampo C
    ob = box("O")
    V.sec(ob["X"][0], ob["X"][1], ob["Z"][0], ob["Z"][1], ang=135, step=2.0)   # batente O
    angs = [45, 135]
    for i, (k, z0, z1, _n) in enumerate(LAYERS):
        if k == "Q":
            V.sec(QB["X"][0], QB["X"][1], z0, z1, ang=angs[i % 2], step=1.0)
        elif k == "P":
            V.opn(box("P")["X"][0], XB, z0, z1, ang=angs[i % 2], step=0.9)
        elif k == "mat":
            V.sec(75, 285, z0, z1, ang=135, step=3.0)
        elif k == "R":
            V.sec(60, 300, z0, z1, ang=45, step=0.5)
    zS = L_P[2]
    for st in PT["S"]["strips"]:
        b = st["box"]
        if b["Y"][0] <= 150 <= b["Y"][1]:
            V.sec(b["X"][0], b["X"][1], zS, zS + 3, ang=45, step=0.7)
    V.line(PAPER_X0, Z_PAPEL, XB, Z_PAPEL, "k")   # papel
    g = box("G")
    V.sec(g["X"][0], g["X"][1], g["Z"][0], g["Z"][1], ang=135, step=2.0)
    f = box("F", 5)
    V.sec(f["X"][0], f["X"][1], f["Z"][0], f["Z"][1], ang=45, step=2.0)
    for i in range(2):
        e = box("E", i)
        V.sec(e["X"][0], e["X"][1], e["Z"][0], e["Z"][1], ang=45 if i else 135, step=2.0)
    # eixo K cortado (aço) e furo F1
    V.circle(KX, PIV[1], D_ROD / 2, "k", fill="#fff")
    r = D_ROD / 2 * s
    cx, cy = V.p(KX, PIV[1])
    S.clip_begin(f'<circle cx="{fmt(cx)}" cy="{fmt(cy)}" r="{fmt(r)}"/>')
    S.el.append(f'<g class="dt-n">' + "".join(
        f'<line x1="{fmt(cx - r + k * 0.7)}" y1="{fmt(cy + r)}" x2="{fmt(cx - r + k * 0.7 + 2 * r)}" y2="{fmt(cy - r)}"/>'
        for k in range(-int(2 * r / 0.7) - 1, int(2 * r / 0.7) + 2)) + "</g>")
    S.clip_end()
    V.circle(KX, PIV[1], D_ROD / 2, "k")
    # ocultas: braço atrás do prato, furo H1 com o pino L
    V.line(ARM["X"][0], ARM["Z"][0], f["X"][1], ARM["Z"][0], "h")
    V.line(ARM["X"][0], ARM["Z"][0], ARM["X"][0], f["Z"][1], "h")
    V.circle(PIV[0], PIV[1], D_ROD / 2, "h")
    V.cmark(PIV[0], PIV[1], D_ROD / 2, 2.5)
    V.cmark(KX, PIV[1], D_ROD / 2, 2.5)
    # rupturas
    zig(S, V.x(XB), V.y(0), V.x(XB), V.y(Z_PAPEL))
    zig(S, V.x(XB), V.y(ARM["Z"][0]), V.x(XB), V.y(ARM["Z"][1]))
    # --- cotas ---
    top = V.y(380)
    S.run_h(V.x(0), top, [
        (V.x(60), V.y(367) + 0.0, "60", 0.0),
        (V.x(PIV[0]), V.y(ARM["Z"][1]) - 1, "140", 0.0),
        (V.x(KX), V.y(ARM["Z"][1]) - 1, "180", 0.0),
        (V.x(260), top, "260"),
        (V.x(300), V.y(ARM["Z"][1]) - 1, "300", 0.0),
    ], yd=top - 7)
    S.dim_h(V.x(PIV[0]), V.y(ARM["Z"][1]) - 2, V.x(KX), V.y(ARM["Z"][1]) - 2, V.y(306), "40")
    S.run_v(V.x(0), V.y(0), [
        (V.x(0), V.y(100), "100", 0.0),
        (V.x(0), V.y(118), "118", 0.0),
        (V.x(0), V.y(136), "136", 0.0),
        (V.x(60), V.y(154), "154"),
        (V.x(60), V.y(172), "172"),
        (V.x(60), V.y(242), "242"),
        (V.x(60), V.y(282), "282"),
        (V.x(24), V.y(331), "331"),
        (V.x(24), V.y(367), "367"),
        (V.x(0), V.y(380), "380", 0.0),
    ], xd=V.x(0) - 7)
    S.dim_v(V.x(60), V.y(118), V.x(60), V.y(154), V.x(42), "36", ty=V.y(131))
    feats = []
    for (x0, x1) in PT["B"]["x_faces"]:
        if x1 <= XB:
            if x0 > 0:
                feats.append((V.x(x0), V.y(0), nb(x0), 0.0))
            feats.append((V.x(x1), V.y(0), nb(x1), 0.0))
    S.run_h(V.x(0), V.y(0), feats, yd=V.y(0) + 7)
    # --- balões e chamadas ---
    B = lambda *a, **k: ball(S, *a, **k)
    B(180, 34, "D", V.x(250), V.y(372))
    B(190, 42, "H", V.x(305), V.y(270))
    B(180, 50, "L", V.x(PIV[0]) + 2.5, V.y(PIV[1]) - 4.0, end="arrow")
    B(180, 66, "K", V.x(KX) + 3, V.y(PIV[1]) - 3)
    B(190, 58, "F", V.x(280), V.y(270))
    B(80, 40, "E", V.x(50), V.y(350))
    # chamadas da pilha: coluna na ordem das camadas; alvos com X decrescente de cima para baixo (sem cruzamentos)
    mid = lambda L: (L[1] + L[2]) / 2
    qn = lambda L: f"Q calço {nb(L[2] - L[1])}"
    pilha = [("G", 150, 163), (qn(L_Q2), 135, mid(L_Q2)), (qn(L_Q1), 122, mid(L_Q1)),
             ("R feltro 3", 110, mid(L_R)), ("papel", 98, Z_PAPEL), ("matriz", 85, mid(L_MAT)),
             ("S", 68.5, zS + 1.5), ("P bandeja 6", 50, mid(L_P))]
    for i, (lab, tx, tz) in enumerate(pilha):
        S.leader([V.p(tx, tz), (70.0, 99.0 + i * 3.9)], [lab], h=2.5, end="dot", align="left", shoulder=2.0)
    S.leader([V.p(9, mid(L_P) + 6), (55.0, 141.2)], ["O"], h=2.5, end="dot", align="right", shoulder=1.5)
    B(62, 183, "C", V.x(40), V.y(109))
    B(62, 195, "A", V.x(45), V.y(60))
    B(62, 207, "B", V.x(72), V.y(40))
    S.text(27, 13, "CORTE A–A · ESCALA 1:2", 2.5, bold=True)
    for i, t in enumerate([
        "Plano médio Y 150 (folha 01), visto da esquerda, com a alavanca horizontal. Ao fundo: torre D e longarina A",
        "do lado direito. Braço H tracejado onde fica atrás do prato. Pilha do exemplo, de baixo para cima: bandeja 6,",
        f"matriz 18, papel, feltro 3 e calços {' + '.join(str(c) for c in sorted(EX['calcos'], reverse=True))} = 36 (folha 09). Os calços Q ficam presos sob a face G e sobem",
        "com o prato; a bandeja desliza sobre o tampo até o batente O. Travessas B a cada 36 sob o prato.",
    ]):
        S.text(27, 236 + i * 4.2, t, 2.5)
    frame_and_titleblock(S, tb("CORTE LONGITUDINAL DO CABEÇOTE", "1:2", "ver lista de peças (folha 01)", "—", 2, part_h=3.5))
    return S.svg("Folha 02 — Corte longitudinal A–A do cabeçote, escala 1:2")


# =====================================================================
# FOLHA 03 — CORTE TRANSVERSAL B–B PELO EIXO K (1:2) + DETALHE C (1:1)
# =====================================================================
STEEL = dict(step=0.6, ang=45)


def steel_sec(V, a0, a1, b0, b1):
    V.sec(a0, a1, b0, b1, ang=45, step=0.6)


def f03():
    S = Sheet()
    s = 0.5
    Z0, Z1 = 80.0, 300.0                      # vista parcial
    V = View(S, 40.0, 185.0, s, "Y", "Z", 1, -1)
    rk = D_ROD / 2
    zk0, zk1 = PIV[1] - rk, PIV[1] + rk
    d2 = hole("D", "D2")
    rh = d2["d"] / 2
    # torres (cortadas); a direita tem o furo D2 no plano do corte
    V.sec(0, 18, Z0, Z1, ang=45, step=2.0)
    V.sec(282, 300, Z0, PIV[1] - rh, ang=135, step=2.0)
    V.sec(282, 300, PIV[1] + rh, Z1, ang=135, step=2.0)
    V.line(282, PIV[1] - rh, 300, PIV[1] - rh, "k")
    V.line(282, PIV[1] + rh, 300, PIV[1] + rh, "k")
    for i in range(2):
        a = box("A", i)
        V.sec(a["Y"][0], a["Y"][1], Z0, 100, ang=135 if i == 0 else 45, step=2.0)
    V.sec(36, 264, Z0, 100, ang=45, step=2.0)                       # travessa B
    V.sec(18, 282, 100, 118, ang=135, step=2.0)                     # tampo C
    for i, (k, z0, z1, _n) in enumerate(LAYERS):
        if k == "P":
            V.sec(box("P")["Y"][0], box("P")["Y"][1], z0, z1, ang=45, step=0.9)
        elif k == "Q":
            V.sec(QB["Y"][0], QB["Y"][1], z0, z1, ang=[45, 135][i % 2], step=1.0)
        elif k == "mat":
            V.sec(76, 224, z0, z1, ang=135, step=3.0)
        elif k == "R":
            V.sec(60, 240, z0, z1, ang=45, step=0.5)
    zS = L_P[2]
    for st in PT["S"]["strips"]:
        b = st["box"]
        if b["X"][0] <= KX <= b["X"][1]:
            V.sec(b["Y"][0], b["Y"][1], zS, zS + 3, ang=45, step=0.7)
    V.line(45, Z_PAPEL, 255, Z_PAPEL, "k")
    g = box("G")
    V.sec(g["Y"][0], g["Y"][1], g["Z"][0], g["Z"][1], ang=135, step=2.0)
    for i in range(10):
        f = box("F", i)
        V.sec(f["Y"][0], f["Y"][1], f["Z"][0], f["Z"][1], ang=45 if i % 2 == 0 else 135, step=2.0)
    for i in range(4):
        h = box("H", i)
        V.sec(h["Y"][0], h["Y"][1], h["Z"][0], h["Z"][1], ang=135 if i % 2 == 0 else 45, step=2.0)
    # eixo K: corte longitudinal de eixo não se hachura
    ky = HW["K"]["cyl"]["Y"]
    V.rect(ky[0], ky[1], zk0, zk1, "k")
    V.cl_h(PIV[1], ky[0] - 6, ky[1] + 6)
    # além do plano (X 140): arruelas M (traço fino), pinos L (ocultos), travas N
    for m in HW["M"]["cyls"]:
        V.rect(m["Y"][0], m["Y"][1], PIV[1] - m["d"] / 2, PIV[1] + m["d"] / 2, "n")
    for c in HW["L"]["cyls"]:
        V.rect(c["Y"][0], c["Y"][1], zk0, zk1, "h", fill=None)
    for dn in HW["N"]["discs"]:
        V.rect(dn["Y"][0], dn["Y"][1], dn["Z"] - dn["d"] / 2, dn["Z"] + dn["d"] / 2, "k")
    # rupturas
    zig(S, V.x(-4), V.y(Z0), V.x(304), V.y(Z0))
    zig(S, V.x(-2), V.y(Z1), V.x(20), V.y(Z1), amp=0.8)
    zig(S, V.x(280), V.y(Z1), V.x(302), V.y(Z1), amp=0.8)
    # detalhe C (círculo fino)
    cxC, cyC = V.p(30, 234)
    S.circle(cxC, cyC, 17.0, "n")
    S.text(cxC - 21.0, cyC - 8.0, "C", 5.0, "end")
    # cotas
    top = V.y(Z1)
    zt = ARM["Z"][1]
    S.dim_h(V.x(23), V.y(zt), V.x(59), V.y(zt), top - 5, "36")
    S.dim_h(V.x(241), V.y(zt), V.x(277), V.y(zt), top - 5, "36")
    S.dim_h(V.x(60), V.y(282), V.x(240), V.y(282), top - 11, "180")
    S.dim_h(V.x(ky[0]), V.y(zk1), V.x(ky[1]), V.y(zk1), top - 17, nb(ky[1] - ky[0]))
    S.dim_h(V.x(0), top, V.x(300), top, top - 23, "300")
    bot = V.y(Z0)
    S.dim_h(V.x(36), bot, V.x(264), bot, bot + 7, "228")
    S.dim_h(V.x(18), bot, V.x(282), bot, bot + 14, "264")
    # balões
    B = lambda *a, **k: ball(S, *a, **k)
    yb = V.y(293)
    B(V.x(75), yb, "F", V.x(84), V.y(265))
    B(V.x(95), yb, "G", V.x(104), V.y(160))
    B(V.x(135), yb, "K", V.x(144), V.y(PIV[1]))
    # camadas da pilha: balões nas margens, na altura de cada camada
    mid = lambda L: (L[1] + L[2]) / 2
    B(31.0, V.y(mid(L_Q2)) - 4.0, "Q", V.x(64), V.y(mid(L_Q2)))
    B(31.0, V.y(mid(L_Q2)) + 3.6, "R", V.x(64), V.y(mid(L_R)))
    B(31.0, V.y(mid(L_Q2)) + 11.2, "S", V.x(25), V.y(zS + 1.5))
    B(197.5, V.y(mid(L_P)) - 3.0, "P", V.x(270), V.y(mid(L_P)))
    B(V.x(225), yb, "H", V.x(250), V.y(270))
    B(197.5, V.y(270), "D", V.x(291), V.y(280))
    B(197.5, V.y(200), "N", V.x(301.2), V.y(250))
    B(197.5, V.y(110), "C", V.x(275), V.y(109))
    B(197.5, V.y(90), "A", V.x(273), V.y(90))
    B(31.0, V.y(90), "B", V.x(60), V.y(90))
    S.text(27, bot + 21, "CORTE B–B · ESCALA 1:2", 3.5, bold=True)
    S.text(27, bot + 25.2, f"Plano X {nb(KX)} (eixo K; folha 01), visto da frente. Vista parcial de Z {nb(Z0)} a Z {nb(Z1)}.", 2.5)
    S.text(27, bot + 29.4, "Arruelas M e pinos L ficam em X 140, atrás do plano: traço fino e tracejado.", 2.5)

    # ---------------- detalhe C: corte pelo eixo do pivô (X 140), 1:1 ----------------
    D = View(S, 45.0, 193.0 + 262.0, 1.0, "Y", "Z", 1, -1)
    ya, yb2, za, zb = -8.0, 72.0, 208.0, 262.0
    S.text(27, 182.5, "DETALHE C · CORTE PELO EIXO DO PIVÔ (X 140) · ESCALA 1:1", 3.5, bold=True)
    x0, y0, w, h = D._r(ya, yb2, za, zb)
    S.clip_begin(f'<rect x="{fmt(x0)}" y="{fmt(y0)}" width="{fmt(w)}" height="{fmt(h)}"/>')
    rp = hole("D", "D1")["d"] / 2
    for (a0, a1, an) in ((0, 18, 45), (23, 41, 135), (41, 59, 45)):
        D.sec(a0, a1, 190, PIV[1] - rp, ang=an, step=2.0)
        D.sec(a0, a1, PIV[1] + rp, 280, ang=an, step=2.0)
    D.sec(60, 78, 190, 280, ang=135, step=2.0)
    for m in HW["M"]["cyls"][:2]:
        steel_sec(D, m["Y"][0], m["Y"][1], PIV[1] + m["bore"] / 2, PIV[1] + m["d"] / 2)
        steel_sec(D, m["Y"][0], m["Y"][1], PIV[1] - m["d"] / 2, PIV[1] - m["bore"] / 2)
    nL = HW["N"]["discs"][0]
    steel_sec(D, nL["Y"][0], nL["Y"][1], nL["Z"] - nL["d"] / 2, nL["Z"] + nL["d"] / 2)
    lc = HW["L"]["cyls"][0]
    D.rect(lc["Y"][0], lc["Y"][1], zk0, zk1, "k")
    zw = nL["Z"]                                   # parafuso W3 (cabeça panela, 4,5 × 16)
    lw3 = 16.0
    D.rect(nL["Y"][0] - 3.0, nL["Y"][0], zw - 4.5, zw + 4.5, "k")
    D.rect(nL["Y"][0], nL["Y"][0] + lw3, zw - 2.25, zw + 2.25, "k")
    S.clip_end()
    D.cl_h(PIV[1], ya - 2, 63)
    D.cl_h(zw, ya - 2, nL["Y"][0] + lw3 + 3)
    for (p0, p1) in (((ya, za), (yb2, za)), ((ya, zb), (yb2, zb))):
        zig(S, D.x(p0[0]), D.y(p0[1]), D.x(p1[0]), D.y(p1[1]), amp=1.0)
    zig(S, D.x(yb2), D.y(zb), D.x(yb2), D.y(za), amp=1.0)
    zig(S, D.x(ya), D.y(zb), D.x(ya), D.y(za), amp=1.0)
    yd = D.y(zb) - 5
    S.dim_h(D.x(0), D.y(zb), D.x(18), D.y(zb), yd, "18")
    S.dim_h(D.x(23), D.y(zb), D.x(59), D.y(zb), yd, "36")
    S.dim_h(D.x(59), D.y(zb), D.x(60), D.y(zb), yd, "1", side="right")
    S.dim_v(D.x(0), D.y(zk1), D.x(0), D.y(zk0), D.x(ya) - 3, f"Ø{nb(D_ROD)}")
    B2 = lambda *a, **k: ball(S, *a, **k)
    B2(128, 197, "M", D.x(19.25), D.y(256))
    B2(128, 205, "L", D.x(30), D.y(PIV[1] + 3))
    B2(128, 213, "H", D.x(50), D.y(218))
    B2(128, 221, "F", D.x(68), D.y(228))
    B2(128, 229, "D", D.x(9), D.y(214))
    B2(128, 237, "N", D.x(-1.2), D.y(238))
    B2(128, 245, "W3", D.x(10), D.y(zw))
    notes_block(S, 137, 196, [
        "Todos os furos com broca chata de 3/4 pol. (19 mm). O eixo e os pinos devem girar à mão nos braços e nas torres; se prenderem, alargue o furo com lixa.",
        "Entre torre e braço: duas arruelas M de 2,5; mude a quantidade para deixar 1 mm entre braço e prato (nos dois lados).",
        "O eixo K entra pelo furo D2 da torre direita; a trava N o cobre.",
    ])
    frame_and_titleblock(S, tb("CORTE TRANSVERSAL PELO EIXO K", "1:2", "ver lista de peças (folha 01)", "—", 3, part_h=3.5))
    return S.svg("Folha 03 — Corte transversal B–B (1:2) e detalhe C da junta do pivô (1:1)")


# =====================================================================
# FOLHA 04 — PLANO DE CORTE (1:10)
# =====================================================================
def f04(outros=True):
    """outros=False: só o que a loja de compensado usa (tools/build_pedido_corte.py)."""
    S = Sheet()
    cp = SPEC["cut_plan"]
    s = 0.1
    W, Hh = cp["sheet"]
    x0, y0 = 38.0, 24.0
    S.text(27, 12.0, f"PLANO DE CORTE · MEIA CHAPA DE COMPENSADO 18 · ESCALA 1:10", 3.5, bold=True)
    S.rect(x0, y0, W * s, Hh * s, "k", fill="#fff")
    counts = {}
    for it in cp["items"]:
        k, u0, v0, lu, lv = it
        counts[k] = counts.get(k, 0) + 1
        S.rect(x0 + u0 * s, y0 + v0 * s, lu * s, lv * s, "k", fill="#f2f2f2")
        cx, cy = x0 + (u0 + lu / 2) * s, y0 + (v0 + lv / 2) * s
        if lv * s >= 6.5:
            S.text(cx, cy + 1.75, k, 3.5, "middle", bold=True, halo=False)
        elif lv * s >= 3.3:
            S.text(cx, cy + 1.25, k, 2.5, "middle", bold=True, halo=False)
        else:
            ex = x0 + (u0 + lu) * s
            S.leader([(ex - 3, cy), (ex + 3, cy)], [k], h=2.5, end="dot", shoulder=1.0)
    S.dim_h(x0, y0, x0 + W * s, y0, y0 - 6, nb(W))
    S.dim_v(x0, y0, x0, y0 + Hh * s, x0 - 6, nb(Hh))
    S.text(x0 + W * s, y0 + Hh * s + 4.5, f"Serra de {nb(cp['kerf'])} mm entre peças. Áreas brancas: sobra.", 2.5, "end")
    # listas de corte
    rows = []
    for k in sorted(counts):
        lu, lv = next((it[3], it[4]) for it in cp["items"] if it[0] == k)
        rows.append([k, PT[k]["name"], str(counts[k]), f"{nb(lu)} × {nb(lv)}"])
    yt = y0 + Hh * s + 15
    y1 = table(S, 27, yt, rows, [12, 43, 11, 21], ["PEÇA", "NOME", "QTD.", "C × L"],
               title="COMPENSADO 18 (desta chapa)", align="clcl")
    S_rows = [["S", f"{st['fn']}", "1", f"{nb(span(st['box'], 'X'))} × {nb(span(st['box'], 'Y'))}"] for st in PT["S"]["strips"]]
    QD = f"{nb(span(QB, 'X'))} × {nb(span(QB, 'Y'))}"
    rows2 = [["P", "bandeja, MDF 6", "1", "330 × 260"],
             ["Q", "calço, MDF 18", "1", QD],
             ["Q", "calço, MDF 6", "1", QD],
             ["Q", "calço, MDF 3", "1", QD]] + [[r[0], "MDF 3: " + r[1], r[2], r[3]] for r in S_rows] + [
             ["R", "feltro de lã 3", "1", f"{nb(PT['R']['size'][0])} × {nb(PT['R']['size'][1])}"],
             ["K", f"aço Ø{nb(D_ROD)}", "1", f"{nb(rod_len('K'))}"],
             ["L", f"aço Ø{nb(D_ROD)}", "2", f"{nb(rod_len('L'))}"]]
    if outros:
        table(S, 117, yt, rows2, [12, 41, 11, 20], ["PEÇA", "MATERIAL / USO", "QTD.", "MEDIDAS"],
              title="OUTROS MATERIAIS", align="clcl")
    notes_block(S, *((27, max(y1, yt + 5 * (len(rows2) + 1)) + 7) if outros else (117, yt)), [
        "Corte primeiro as faixas ao longo de 1600 (braços H e longarinas A), depois as peças menores de cada faixa.",
        "Peças iguais saem com a mesma regulagem da serra: as quatro camadas H, as dez lâminas F e as onze travessas B têm de sair idênticas.",
        "Cotas da lista: comprimento × largura em mm, espessura 18. A fibra da capa corre ao longo de 1600.",
    ])
    frame_and_titleblock(S, tb("PLANO DE CORTE", "1:10", "compensado 18 · 1600 × 1100", "1 meia chapa", 4))
    return S.svg("Folha 04 — Plano de corte da meia chapa, escala 1:10")


def f04_mdf():
    """Plano de corte do MDF (1:5), terceira página do pedido de corte (tools/build_pedido_corte.py).
    Não é uma das nove folhas do projeto."""
    S = Sheet()
    s = 0.2
    k = SPEC["cut_plan"]["kerf"]
    PL, PW = PT["P"]["size"][:2]
    QL, QW = span(QB, "X"), span(QB, "Y")
    tiras = sorted(((max(span(st["box"], "X"), span(st["box"], "Y")), min(span(st["box"], "X"), span(st["box"], "Y")), st["fn"])
                    for st in PT["S"]["strips"]), reverse=True)
    S.text(27, 12.0, "PLANO DE CORTE DO MDF · TRÊS ESPESSURAS · ESCALA 1:5", 3.5, bold=True)

    def plano(x0, y0, esp, pecas):
        """pecas = [(letra, u0, v0, comprimento, largura)]; o contorno é o menor retalho que dá todas."""
        W, H = max(p[1] + p[3] for p in pecas), max(p[2] + p[4] for p in pecas)
        S.text(x0, y0 - 12.5, f"MDF {esp}", 2.5, bold=True)
        S.rect(x0, y0, W * s, H * s, "k", fill="#fff")
        finas = [p for p in pecas if p[4] * s < 12]
        for letra, u0, v0, lu, lv in pecas:
            S.rect(x0 + u0 * s, y0 + v0 * s, lu * s, lv * s, "k", fill="#f2f2f2")
            if lv * s >= 12:
                cx, cy = x0 + (u0 + lu / 2) * s, y0 + (v0 + lv / 2) * s
                S.text(cx, cy - 0.6, letra, 3.5, "middle", bold=True, halo=False)
                S.text(cx, cy + 4.2, f"{nb(lu)} × {nb(lv)}", 2.5, "middle", halo=False)
        for i, (letra, u0, v0, lu, lv) in enumerate(finas):          # tiras: chamada à direita do retalho
            ky = y0 + (finas[0][2] + finas[0][4] / 2) * s - 0.5 + i * 4.5
            S.leader([(x0 + (u0 + lu) * s - 3, y0 + (v0 + lv / 2) * s), (x0 + W * s + 4, ky)],
                     [f"{letra} · {nb(lu)} × {nb(lv)}"], h=2.5, end="dot", shoulder=2.0)
        S.dim_h(x0, y0, x0 + W * s, y0, y0 - 6, nb(W))
        S.dim_v(x0, y0, x0, y0 + H * s, x0 - 6, nb(H))
        return y0 + H * s

    faixas, v = [], QW + k                                            # MDF 3: o calço e, abaixo dele, as quatro tiras
    for c, l, _fn in tiras:
        faixas.append(("S", 0, v, c, l))
        v += l + k
    plano(38.0, 34.0, 18, [("Q", 0, 0, QL, QW)])
    yb = plano(110.0, 34.0, 3, [("Q", 0, 0, QL, QW)] + faixas)
    plano(38.0, yb + 22.0, 6, [("P", 0, 0, PL, PW), ("Q", PL + k, 0, QL, QW)])
    yt = yb + 22.0 + PW * s + 16.0
    QD = f"{nb(QL)} × {nb(QW)}"
    rows = [["18", "Q", "Calço", "1", QD],
            ["6", "P", "Bandeja", "1", f"{nb(PL)} × {nb(PW)}"],
            ["6", "Q", "Calço", "1", QD],
            ["3", "Q", "Calço", "1", QD]] + [["3", "S", f"Tira: {fn}", "1", f"{nb(c)} × {nb(l)}"] for c, l, fn in tiras]
    table(S, 27, yt, rows, [11, 12, 36, 11, 22], ["MDF", "PEÇA", "NOME", "QTD.", "C × L"],
          title="PEÇAS DE MDF", align="cclcl")
    notes_block(S, 123, yt, [
        f"As cotas de cada plano são as do menor retalho que dá as peças, com {nb(k)} mm de serra entre elas. Áreas brancas: sobra.",
        "Cortes retos e em esquadro, sem furo nem encaixe.",
        "Tiras S: corte as faixas na largura e depois acerte o comprimento de cada uma.",
        "Cotas da lista: comprimento × largura em mm.",
    ])
    frame_and_titleblock(S, tb("PLANO DE CORTE DO MDF", "1:5", "MDF 18, 6 e 3", f"{len(rows)} peças", 4,
                               dwg=f"{PREFIX}-04A", sheet="04A", tol="LINEAR ±1"))
    return S.svg("Plano de corte do MDF de 18, 6 e 3 mm, escala 1:5")


# =====================================================================
# FOLHA 05 — BERÇO: LONGARINAS A, TRAVESSAS B, TAMPO C, BATENTE O (1:5)
# =====================================================================
def f05():
    S = Sheet()
    s = 0.2
    # ---------------- planta sem o tampo (X para baixo, Y para a direita) ----------------
    V = View(S, 40.0, 26.0, s, "Y", "X", 1, 1)
    for i in range(2):
        V.box(box("A", i))
    for b in PT["B"]["boxes"]:
        V.box(b)
    wt = HW["W1"]["positions"]["tampo_em_travessa"]
    for X in wt["at_X"]:
        for Y in wt["at_Y"]:
            V.circle(Y, X, 4.5, "k", fill="#fff")
            V.cmark(Y, X, 4.5, 1.2)
    S.run_h(V.x(18), V.y(0), [
        (V.x(36), V.y(0), "18", 0.0),
        (V.x(wt["at_Y"][0]), V.y(wt["at_X"][0]) - 2.0, nb(wt["at_Y"][0] - 18), 0.0),
        (V.x(wt["at_Y"][1]), V.y(wt["at_X"][0]) - 2.0, nb(wt["at_Y"][1] - 18), 0.0),
        (V.x(264), V.y(0), "246", 0.0),
        (V.x(282), V.y(0), "264", 0.0),
    ], yd=V.y(0) - 6)
    feats = [(V.x(36), V.y(x0), nb(x0), 0.0) for (x0, x1) in PT["B"]["x_faces"] if x0 > 0]
    feats.append((V.x(18), V.y(840), "840", 0.0))
    S.run_v(V.x(18), V.y(0), feats, xd=V.x(18) - 6)
    b2 = PT["B"]["x_faces"][1]
    S.dim_v(V.x(282), V.y(b2[0]), V.x(282), V.y(b2[1]), V.x(282) + 4, "18", side="right_h")
    S.leader([(V.x(wt["at_Y"][1]) + 0.7, V.y(wt["at_X"][4]) + 0.7), (V.x(160), V.y(470))],
             ["W1"], align="left")
    S.text(V.x(150), V.y(840) + 8, "PLANTA, SEM O TAMPO C", 2.5, "middle", bold=True)
    S.text(V.x(150), V.y(840) + 12.2, "o tampo C cobre de X 0 a X 600", 2.5, "middle")
    # ---------------- vista lateral (de −Y: Z para a direita) ----------------
    L = View(S, 110.0, 26.0, s, "Z", "X", 1, 1)
    L.box(box("A", 0))
    L.box(box("C"))
    L.box(box("O"))
    wl = HW["W1"]["positions"]["longarina_em_travessa"]
    for X in wl["at_X"]:
        for z in wl["at_Z"]:
            L.circle(z, X, 4.5, "k", fill="#fff")
            L.cmark(z, X, 4.5, 1.2)
    w2 = HW["W2"]["positions"]["torre_longarina_travessa"]
    for X in w2["at_X"]:
        for z in w2["at_Z"]:
            L.cmark(z, X, 2.5, 1.0)
    S.run_h(L.x(0), L.y(0), [(L.x(100), L.y(0), "100", 0.0), (L.x(118), L.y(0), "118", 0.0),
                            (L.x(136), L.y(0), "136", 0.0)], yd=L.y(0) - 6)
    S.run_h(L.x(0), L.y(840), [(L.x(z), L.y(wl["at_X"][-1]) + 2.0, nb(z), 0.0) for z in wl["at_Z"]],
            yd=L.y(840) + 6)
    S.leader([(L.x(70) + 0.7, L.y(wl["at_X"][1]) + 0.7), (L.x(118) + 2, L.y(430))],
             ["W1"], align="right", shoulder=2.0)
    S.leader([(L.x(70) + 0.3, L.y(w2["at_X"][4]) + 0.3), (L.x(118) + 2, L.y(270))],
             ["W2"], align="right", shoulder=2.0)
    S.text(L.x(68), L.y(840) + 15, "VISTA LATERAL", 2.5, "middle", bold=True)
    # ---------------- peças soltas ----------------
    q = 0.2
    bx0, by0 = 150.0, 27.0
    S.text(bx0 - 3, 14.0, f"B · TRAVESSA · {PT['B']['qty']} PEÇAS", 2.5, bold=True)
    S.rect(bx0, by0, 228 * q, 100 * q, "k")
    S.dim_h(bx0, by0, bx0 + 228 * q, by0, by0 - 5, "228")
    S.dim_v(bx0 + 228 * q, by0, bx0 + 228 * q, by0 + 100 * q, bx0 + 228 * q + 4.5, "100")
    oy0 = 66.0
    ob = PT["O"]["size"]
    S.text(bx0 - 3, oy0 - 10.5, "O · BATENTE · SEÇÃO 18 × 18", 2.5, bold=True)
    S.rect(bx0 - 3, oy0, ob[0] * q, ob[1] * q, "k")
    S.dim_h(bx0 - 3, oy0, bx0 - 3 + ob[0] * q, oy0, oy0 - 4, nb(ob[0]))
    t = 0.1
    cx0, cy0 = 151.0, 94.0
    S.text(bx0 - 3, 82.0, "C E A · ESCALA 1:10", 2.5, bold=True)
    S.rect(cx0, cy0, 264 * t, 600 * t, "k")
    S.dim_h(cx0, cy0, cx0 + 264 * t, cy0, cy0 - 5, "264")
    S.dim_v(cx0, cy0, cx0, cy0 + 600 * t, cx0 - 4, "600")
    S.text(cx0 + 13.2, cy0 + 31.5, "C", 3.5, "middle", bold=True, halo=False)
    ax0 = 186.0
    S.rect(ax0, cy0, 100 * t, 840 * t, "k")
    S.dim_h(ax0, cy0, ax0 + 100 * t, cy0, cy0 - 5, "100")
    S.dim_v(ax0 + 100 * t, cy0, ax0 + 100 * t, cy0 + 840 * t, ax0 + 100 * t + 4.5, "840")
    S.text(ax0 + 5, cy0 + 43, "A", 3.5, "middle", bold=True, halo=False)
    S.text(cx0 - 6, cy0 + 600 * t + 9, "C: 1 peça", 2.5)
    S.text(cx0 - 6, cy0 + 600 * t + 13.2, "A: 2 peças", 2.5)
    S.text(cx0 - 6, cy0 + 600 * t + 17.4, "espessura 18", 2.5)
    notes_block(S, 27, 218, [
        "Monte o quadro numa bancada plana: longarinas A de pé, travessas B entre elas nas posições da planta. Cola PVA em todas as juntas.",
        f"W1 (4,5 × 50): pela face de fora das longarinas e pelo tampo, no meio da espessura de cada travessa. Os W2 vêm pela torre (folha 06).",
        "Pré-furo Ø3 e escareado em cada parafuso, furando na montagem. Cole o tampo C rente a X 0 e o batente O sobre ele, rente a X 0, entre as torres (só cola).",
    ])
    frame_and_titleblock(S, tb("BERÇO (A, B, C, O)", "1:5", "compensado 18", "A 2 · B 11 · C 1 · O 1", 5, part_h=3.5))
    return S.svg("Folha 05 — Berço (A, B, C, O), escala 1:5")


# =====================================================================
# FOLHA 06 — TORRE D E ENCOSTO E (1:2)
# =====================================================================
def f06():
    S = Sheet()
    s = 0.5
    d = box("D", 0)
    V = View(S, 46.0, 216.0, s, "X", "Z", 1, -1)
    V.rect(0, d["X"][1], 0, d["Z"][1])
    # ocultas: longarina, tampo e encosto por dentro
    V.line(0, 100, d["X"][1], 100, "h")
    V.line(0, 118, d["X"][1], 118, "h")
    e = box("E", 0)
    V.rect(box("E", 0)["X"][0], box("E", 1)["X"][1], e["Z"][0], e["Z"][1], "h", fill=None)
    V.line(e["X"][1], e["Z"][0], e["X"][1], e["Z"][1], "h")
    ob = box("O")
    V.rect(ob["X"][0], ob["X"][1], ob["Z"][0], ob["Z"][1], "h", fill=None)      # batente O, por dentro
    d1, d2 = hole("D", "D1"), hole("D", "D2")
    for hh in (d1, d2):
        V.circle(hh["X"], hh["Z"], hh["d"] / 2, "k", fill="#fff")
        V.cmark(hh["X"], hh["Z"], hh["d"] / 2, 2.5)
    nL, nR = HW["N"]["discs"]
    for dn in (nL, nR):
        V.circle(dn["X"], dn["Z"], dn["d"] / 2, "p")
        V.circle(dn["X"], dn["Z"], 1.5, "k", fill="#fff")
    w2 = HW["W2"]["positions"]["torre_longarina_travessa"]
    for X in w2["at_X"]:
        for z in w2["at_Z"]:
            V.circle(X, z, 2.5, "k", fill="#fff")
            V.cmark(X, z, 2.5, 1.0)
    w1 = HW["W1"]["positions"]["torre_em_encosto"]
    for X in w1["at_X"]:
        V.circle(X, w1["at_Z"][0], 2.25, "k", fill="#fff")
        V.cmark(X, w1["at_Z"][0], 2.25, 1.0)
    top, bot = V.y(380), V.y(0)
    S.run_h(V.x(0), top, [
        (V.x(w1["at_X"][0]), V.y(w1["at_Z"][0]) - 3, nb(w1["at_X"][0]), 0.0),
        (V.x(w1["at_X"][1]), V.y(w1["at_Z"][0]) - 3, nb(w1["at_X"][1]), 0.0),
        (V.x(d1["X"]), V.y(d1["Z"] + 9.5) - 3, nb(d1["X"]), 0.0),
        (V.x(nR["X"]), V.y(nR["Z"]) - 2, nb(nR["X"]), 0.0),
        (V.x(d2["X"]), V.y(d2["Z"] + 9.5) - 3, nb(d2["X"]), 0.0),
        (V.x(260), top, "260", 0.0),
    ], yd=top - 7)
    feats = [(V.x(X), V.y(w2["at_Z"][0]) + 2.2, nb(X), 0.0) for X in w2["at_X"]]
    feats.append((V.x(260), bot, "260", 0.0))
    S.run_h(V.x(0), bot, feats, yd=bot + 7)
    S.run_v(V.x(0), bot, [
        (V.x(w2["at_X"][0]) - 2.2, V.y(w2["at_Z"][0]), nb(w2["at_Z"][0]), 0.0),
        (V.x(w2["at_X"][0]) - 2.2, V.y(w2["at_Z"][1]), nb(w2["at_Z"][1]), 0.0),
        (V.x(0), V.y(100), "100", 0.0),
        (V.x(0), V.y(118), "118", 0.0),
        (V.x(nL["X"]) - 1.5, V.y(nL["Z"]), nb(nL["Z"]), 0.0),
        (V.x(d1["X"] - 9.5) - 3, V.y(d1["Z"]), nb(d1["Z"]), 0.0),
        (V.x(w1["at_X"][0]) - 2.2, V.y(w1["at_Z"][0]), nb(w1["at_Z"][0]), 0.0),
        (V.x(0), top, "380", 0.0),
    ], xd=V.x(0) - 7)
    # chamadas
    S.leader([(V.x(d1["X"]) - 3.4, V.y(d1["Z"]) - 3.4), (V.x(105), V.y(295))],
             ["D1 Ø19 passante", "(pino L), nas duas"], align="left")
    S.leader([(V.x(d2["X"]) + 3.0, V.y(d2["Z"]) + 3.8), (V.x(205), V.y(195))],
             ["D2 Ø19", "passante, só", "na torre direita"], align="right")
    S.leader([(V.x(nL["X"]) + 0.8, V.y(nL["Z"]) + 0.8), (V.x(175), V.y(150))],
             ["N e W3 da torre", "esquerda (pré-furo Ø3)"], align="right")
    S.leader([(V.x(nR["X"]) + 0.8, V.y(nR["Z"]) - 0.8), (V.x(200), V.y(290))],
             ["N e W3 da", "torre direita"], align="right")
    S.leader([(V.x(w2["at_X"][3]) + 0.9, V.y(w2["at_Z"][1]) - 0.9), (V.x(175), V.y(128))],
             ["W2 5 × 70: 14 por torre,", "pré-furo Ø3, escarear"], align="right")
    S.leader([(V.x(w1["at_X"][1]) + 0.9, V.y(w1["at_Z"][0]) + 0.9), (V.x(85), V.y(320))],
             ["W1 4,5 × 50", "(no encosto E)"], align="right")
    S.text(V.x(30), V.y(84), "longarina A (por dentro)", 2.5)
    # ---------------- encosto E ----------------
    E = View(S, 184.0, 42.0, s, "Z", "Y", 1, 1)     # tira de pé: comprimento para baixo
    S.text(181.0, 30.0, "E · 2 TIRAS", 2.5, bold=True)
    E.rect(0, 36, 0, 264)
    S.dim_h(E.x(0), E.y(0), E.x(36), E.y(0), E.y(0) - 4.5, "36")
    S.dim_v(E.x(0), E.y(0), E.x(0), E.y(264), E.x(0) - 3.5, "264")
    sx, sy = 184.0, 186.0
    S.rect(sx, sy, 18, 18, "k", fill="#fff")
    S.hatch_rect(sx, sy, 9, 18, step=2.0, ang=45)
    S.hatch_rect(sx + 9, sy, 9, 18, step=2.0, ang=135)
    S.rect(sx, sy, 18, 18, "k")
    S.line(sx + 9, sy, sx + 9, sy + 18, "k")
    S.text(sx + 9, sy + 23, "SEÇÃO", 2.5, "middle")
    S.text(sx + 9, sy + 27.2, "36 × 36", 2.5, "middle")
    notes_block(S, 27, 236, [
        "D: 2 peças; vista pelo lado de fora da torre esquerda (a direita é a imagem espelhada e leva o furo D2). Todos os furos com broca chata de 3/4 pol. (19 mm). O eixo e os pinos devem girar à mão nos braços e nas torres; se prenderem, alargue o furo com lixa.",
    ])
    frame_and_titleblock(S, tb("TORRE D · ENCOSTO E", "1:2", "compensado 18", "D 2 · E 2", 6))
    return S.svg("Folha 06 — Torre D e encosto E, escala 1:2")


# =====================================================================
# FOLHA 07 — PRATO: LÂMINAS F E FACE G (1:2)
# =====================================================================
# parafusos-grampo W4 das lâminas (u da ponta de trás, z da aresta de baixo)
W4_F = {"A": [(30, 85), (210, 85), (100, 25)], "B": [(50, 85), (190, 85), (140, 25)]}


def f07():
    S = Sheet()
    s = 0.5
    f = box("F", 0)
    LU, LZ = span(f, "X"), span(f, "Z")
    f1 = hole("F", "F1")
    hu, hz, hr = f1["X"] - f["X"][0], f1["Z"] - f["Z"][0], f1["d"] / 2
    V = View(S, 50.0, 84.0, s, "X", "Z", 1, -1)
    S.text(27, 12.3, f"F · LÂMINA DO PRATO · {PT['F']['qty']} PEÇAS", 3.5, bold=True)
    V.rect(0, LU, 0, LZ)
    V.circle(hu, hz, hr, "k", fill="#fff")
    V.cmark(hu, hz, hr, 2.5)
    for k, pts in W4_F.items():
        for (u, z) in pts:
            V.circle(u, z, 2.0, "k", fill="#fff")
            V.cmark(u, z, 2.0, 1.0)
            S.text(V.x(u) + 1.6, V.y(z) - 1.6, k, 2.5)
    top, bot = V.y(LZ), V.y(0)
    S.run_h(V.x(0), top, [
        (V.x(30), V.y(85) - 2.2, "30", 0.0), (V.x(50), V.y(85) - 2.2, "50", 0.0),
        (V.x(hu), V.y(hz) - hr * s - 3, nb(hu), 0.0),
        (V.x(190), V.y(85) - 2.2, "190", 0.0), (V.x(210), V.y(85) - 2.2, "210", 0.0),
        (V.x(LU), top, nb(LU), 0.0)], yd=top - 7)
    S.run_h(V.x(0), bot, [(V.x(100), V.y(25) + 2.2, "100", 0.0), (V.x(140), V.y(25) + 2.2, "140", 0.0),
                          (V.x(LU), bot, nb(LU), 0.0)], yd=bot + 7)
    S.run_v(V.x(0), bot, [(V.x(100) - 2.2, V.y(25), "25", 0.0), (V.x(hu) - hr * s - 3, V.y(hz), nb(hz), 0.0),
                          (V.x(30) - 2.2, V.y(85), "85", 0.0), (V.x(0), top, nb(LZ), 0.0)], xd=V.x(0) - 7)
    S.leader([(V.x(hu) + hr * s * 0.7, V.y(hz) + hr * s * 0.7), (V.x(160), V.y(48)), (V.x(170), V.y(48))],
             ["F1 Ø19"], align="right")
    # vista lateral (espessura)
    ex0 = V.x(LU) + 12
    S.rect(ex0, top, 9, LZ * s, "k")
    S.line(ex0, V.y(hz + hr), ex0 + 9, V.y(hz + hr), "h")
    S.line(ex0, V.y(hz - hr), ex0 + 9, V.y(hz - hr), "h")
    S.cl(ex0 - 2.5, V.y(hz), ex0 + 11.5, V.y(hz))
    S.dim_h(ex0, top, ex0 + 9, top, top - 7, "18")
    # ---------------- bloco colado, visto de frente (Y para a direita) ----------------
    g = box("G")
    W = View(S, 16.0, 258.0, s, "Y", "Z", 1, -1)
    S.text(27, 106.0, "BLOCO COLADO (10 LÂMINAS F + FACE G), VISTO DE FRENTE", 3.5, bold=True)
    for i in range(10):
        W.box(box("F", i))
    W.box(g)
    ky = HW["K"]["cyl"]["Y"]
    rk = D_ROD / 2
    for z in (PIV[1] - rk, PIV[1] + rk):
        W.line(60, z, 240, z, "h")
        W.line(ky[0], z, 60, z, "p")
        W.line(240, z, ky[1], z, "p")
    W.line(ky[0], PIV[1] - rk, ky[0], PIV[1] + rk, "p")
    W.line(ky[1], PIV[1] - rk, ky[1], PIV[1] + rk, "p")
    W.cl_h(PIV[1], ky[0] - 4, ky[1] + 4)
    S.text(W.x(240) + 2.0, W.y(PIV[1] + rk) - 2.0, "eixo K", 2.5)
    bot2 = W.y(g["Z"][0])
    S.dim_h(W.x(60), bot2, W.x(240), bot2, bot2 + 7, "180 (10 × 18)")
    S.dim_h(W.x(60), W.y(282), W.x(78), W.y(282), W.y(282) - 6, "18")
    S.run_v(W.x(240), bot2, [(W.x(240), W.y(g["Z"][1]), "18", 0.0),
                            (W.x(ky[1]) + 4, W.y(PIV[1]), nb(PIV[1] - g["Z"][0]), 0.0),
                            (W.x(240), W.y(282), nb(282 - g["Z"][0]), 0.0)], xd=W.x(ky[1]) + 8)
    S.text(W.x(150), W.y(163) + 1.25, "G", 2.5, "middle", halo=False)
    # ---------------- face G (1:5) ----------------
    q = 0.2
    gx, gy = 150.0, 202.0
    S.text(140.0, 191.0, "G · FACE DO PRATO · ESCALA 1:5", 2.5, bold=True)
    S.rect(gx, gy, 240 * q, 180 * q, "k")
    S.dim_h(gx, gy, gx + 240 * q, gy, gy - 4.5, "240")
    S.dim_v(gx, gy, gx, gy + 180 * q, gx - 4, "180")
    S.text(gx + 24, gy + 20, "esp. 18", 2.5, "middle")
    notes_block(S, 27, 203, [
        "F: 10 peças iguais. Fure F1 numa lâmina e use-a como gabarito para furar as outras, duas ou três por vez (broca chata de 3/4 pol.).",
        "W4 (4 × 30) servem de grampo: lâminas 2, 4, 6, 8 e 10 nas posições A; lâminas 3, 5, 7 e 9 nas posições B; a lâmina 1 não leva.",
        "Cole com o eixo K enfiado nos furos F1 para alinhar e com a aresta de baixo de todas as lâminas apoiada numa superfície plana.",
        "Cole G sob o bloco, sobre a mesma superfície. G não leva parafuso: é a face que encosta no feltro.",
    ], w=105)
    frame_and_titleblock(S, tb("PRATO: LÂMINAS F · FACE G", "1:2", "compensado 18", "F 10 · G 1", 7))
    return S.svg("Folha 07 — Prato (lâminas F e face G), escala 1:2")


# =====================================================================
# FOLHA 08 — ALAVANCA: H, I, J, K, L, M, N (1:5, detalhes 1:1, 1:2, 1:10)
# =====================================================================
def f08():
    S = Sheet()
    LU, LZ = span(ARM, "X"), span(ARM, "Z")
    h1, h2 = hole("H", "H1"), hole("H", "H2")
    hu = lambda X: X - ARM["X"][0]
    hz = lambda Z: Z - ARM["Z"][0]
    rh = h1["d"] / 2
    wI = HW["W2"]["positions"]["braço_em_travessa_I"]
    wJ = HW["W2"]["positions"]["empunhadura_em_braço"]
    # ---------------- braço H inteiro, 1:5 (comprimento para baixo) ----------------
    s = 0.2
    H = View(S, 44.0, 22.0, s, "Z", "X", 1, 1)       # a = z local, b = u local
    S.text(27, 13, f"H · BRAÇO (CAMADA) · {PT['H']['qty']} PEÇAS", 2.5, bold=True)
    H.rect(0, LZ, 0, LU)
    for hh in (h1, h2):
        H.circle(hz(hh["Z"]), hu(hh["X"]), rh, "k", fill="#fff")
        H.cmark(hz(hh["Z"]), hu(hh["X"]), rh, 1.2)
    for (u, z) in W4_ARM:
        H.circle(z, u, 2.0, "k", fill="#fff")
    for z in wI["at_Z"]:
        H.circle(hz(z), hu(wI["at_X"][0]), 2.5, "k", fill="#fff")
    ju0, ju1 = hu(J_ALL["X"][0]), hu(J_ALL["X"][1])
    H.rect(LZ, LZ + span(J_ALL, "Z"), ju0, ju1, "p", fill=None)
    jus = sorted({hu(x) for x, _y in wJ["at_XY"]})
    for u in jus:
        H.rect(LZ + span(J_ALL, "Z") - 70, LZ + span(J_ALL, "Z"), u - 2.5, u + 2.5, "h", fill=None)
    S.dim_h(H.x(0), H.y(0), H.x(LZ), H.y(0), H.y(0) - 5, nb(LZ))
    S.run_v(H.x(0), H.y(0), [(H.x(hz(h1["Z"]) - rh) - 1.5, H.y(hu(h1["X"])), nb(hu(h1["X"])), 0.0),
                            (H.x(hz(h2["Z"]) - rh) - 1.5, H.y(hu(h2["X"])), nb(hu(h2["X"])), 0.0),
                            (H.x(hz(wI["at_Z"][0])) - 1.5, H.y(hu(wI["at_X"][0])), nb(hu(wI["at_X"][0])), 0.0),
                            (H.x(0), H.y(LU), nb(LU), 0.0)], xd=H.x(0) - 7)
    feats = [(H.x(z) + 1.5, H.y(u), nb(u), 0.0) for (u, z) in W4_ARM]
    feats += [(H.x(LZ + 36), H.y(u), nb(u), 0.0) for u in jus]
    S.run_v(H.x(LZ), H.y(0), feats, xd=H.x(LZ + 36) + 5)
    S.circle(H.x(45), H.y(70), 12.0, "n")
    S.text(H.x(LZ) + 1.5, H.y(70) + 12.5, "D", 5.0)
    # ---------------- detalhe D: cabeça do braço, 1:1 ----------------
    D = View(S, 98.0, 112.0, 1.0, "X", "Z", 1, -1)
    ub = 100.0
    D.opn(0, ub, 0, LZ)
    zig(S, D.x(ub), D.y(0), D.x(ub), D.y(LZ), amp=1.5)
    for hh in (h1, h2):
        D.circle(hu(hh["X"]), hz(hh["Z"]), rh, "k", fill="#fff")
        D.cmark(hu(hh["X"]), hz(hh["Z"]), rh, 3.0)
    S.run_h(D.x(0), D.y(LZ), [(D.x(hu(h1["X"])), D.y(hz(h1["Z"]) + rh) - 4, nb(hu(h1["X"])), 0.0),
                              (D.x(hu(h2["X"])), D.y(hz(h2["Z"]) + rh) - 4, nb(hu(h2["X"])), 0.0)], yd=D.y(LZ) - 6)
    S.run_v(D.x(0), D.y(0), [(D.x(hu(h1["X"]) - rh) - 4, D.y(hz(h1["Z"])), nb(hz(h1["Z"])), 0.0),
                             (D.x(0), D.y(LZ), nb(LZ), 0.0)], xd=D.x(0) - 6)
    S.leader([(D.x(hu(h2["X"])) + rh * 0.72, D.y(hz(h2["Z"])) + rh * 0.72), (D.x(80), D.y(14))],
             ["H1 e H2: Ø19 passante", "(broca chata 3/4 pol.).", "O eixo e os pinos devem",
              "girar à mão nos braços", "e nas torres; se prenderem,", "alargue o furo com lixa."], align="left")
    S.text(98.0, 120.5, "DETALHE D · ESCALA 1:1", 3.5, bold=True)
    # ---------------- alavanca montada, vista de cima, 1:10 ----------------
    t = 0.1
    A = View(S, 105.5, 134.0 - ARM["X"][0] * t, t, "Y", "X", 1, 1)
    S.text(98.0, 127.0, "ALAVANCA MONTADA, DE CIMA", 2.5, bold=True)
    S.text(98.0, 131.0, "ESCALA 1:10", 2.5)
    for i in range(4):
        A.box(box("H", i))
    A.box(box("I"))
    A.box(J_ALL)
    for X, Y in wJ["at_XY"]:
        A.circle(Y, X, 5, "n")
    A.cl_h(PIV[0], -10, 310)
    A.cl_h(KX, -10, 310)
    yI = A.y(box("I")["X"][1]) + 0.0
    S.dim_h(A.x(59), A.y(400), A.x(241), A.y(400), A.y(400), "182")
    S.dim_h(A.x(J_ALL["Y"][0]), A.y(J_ALL["X"][1]), A.x(J_ALL["Y"][1]), A.y(J_ALL["X"][1]), A.y(J_ALL["X"][1]) + 5, "450")
    S.run_v(A.x(-10), A.y(PIV[0]), [(A.x(23), A.y(590), "450"), (A.x(J_ALL["Y"][0]), A.y(JX), "800")],
            xd=A.x(-75) - 3, origin_label="pivô")
    # ---------------- J e I, 1:5 ----------------
    S.text(150.0, 133.5, "J E I · ESCALA 1:5", 2.5, bold=True)
    Jv = View(S, 158.0 - J_ALL["X"][0] * s, 144.0 - J_ALL["Y"][0] * s, s, "X", "Y", 1, 1)
    Jv.rect(J_ALL["X"][0], J_ALL["X"][1], J_ALL["Y"][0], J_ALL["Y"][1])
    for X, Y in wJ["at_XY"]:
        Jv.circle(X, Y, 2.5, "k", fill="#fff")
    S.dim_h(Jv.x(J_ALL["X"][0]), Jv.y(-75), Jv.x(J_ALL["X"][1]), Jv.y(-75), Jv.y(-75) - 4, nb(span(J_ALL, "X")))
    S.run_v(Jv.x(J_ALL["X"][0]), Jv.y(-75),
            [(Jv.x(X) - 1.5, Jv.y(Y), nb(Y + 75), 0.0) for X, Y in sorted(wJ["at_XY"], key=lambda p: p[1])]
            + [(Jv.x(J_ALL["X"][0]), Jv.y(375), "450", 0.0)], xd=Jv.x(J_ALL["X"][0]) - 4)
    S.text(Jv.x(JX), Jv.y(375) + 6.5, "J", 3.5, "middle", bold=True)
    ib = box("I")
    ix0, iy0 = 176.0, 144.0
    S.rect(ix0, iy0, span(ib, "Z") * s, span(ib, "Y") * s, "k")
    S.dim_h(ix0, iy0, ix0 + span(ib, "Z") * s, iy0, iy0 - 4, nb(span(ib, "Z")))
    S.dim_v(ix0 + span(ib, "Z") * s, iy0, ix0 + span(ib, "Z") * s, iy0 + span(ib, "Y") * s,
            ix0 + span(ib, "Z") * s + 4, nb(span(ib, "Y")))
    S.text(ix0 + 9, iy0 + span(ib, "Y") * s / 2 + 1.75, "I", 3.5, "middle", bold=True, halo=False)
    notes_block(S, 170.0, 192.0, [
        "J: 2 camadas coladas; parafuse sobre os braços com W2 (5 × 70) de cima para baixo.",
        "W4 a 25 e 65 da aresta de baixo; W2 da travessa I a 23 e 67.",
    ], w=28.0)
    # ---------------- K, L (aço), M e N ----------------
    S.text(27, 205.0, "K: ESCALA 1:5 · L, M E N: ESCALA 1:2", 2.5, bold=True)
    kL = rod_len("K")
    kx0, ky0 = 33.0, 217.0
    S.rect(kx0, ky0, kL * s, D_ROD * s, "k")
    S.cl(kx0 - 2, ky0 + D_ROD * s / 2, kx0 + kL * s + 2, ky0 + D_ROD * s / 2)
    S.dim_h(kx0, ky0, kx0 + kL * s, ky0, ky0 - 3.5, nb(kL))
    S.text(27.0, ky0 + 3.2, "K", 3.5, bold=True)
    q = 0.5
    lL = rod_len("L")
    lx0, ly0 = 30.0, 232.0
    S.rect(lx0, ly0, lL * q, D_ROD * q, "k")
    S.cl(lx0 - 2, ly0 + D_ROD * q / 2, lx0 + lL * q + 1.5, ly0 + D_ROD * q / 2)
    S.dim_h(lx0, ly0, lx0 + lL * q, ly0, ly0 - 3.5, nb(lL))
    S.text(lx0, ly0 + D_ROD * q + 4.5, f"L (2×) · Ø{nb(D_ROD)}", 2.5)
    m = HW["M"]["cyls"][0]
    mx, my = 76.0, 236.0
    S.circle(mx, my, m["d"] / 2 * q, "k", fill="#fff")
    S.circle(mx, my, m["bore"] / 2 * q, "k")
    S.centermark(mx, my, m["d"] / 2 * q, 1.5)
    S.text(mx - 7.5, my - 11.5, "M Ø37/Ø20", 2.5)
    # trava N: arruela larga + parafuso W3, de lado (1:2), parafuso para baixo
    n = HW["N"]["discs"][0]
    nd, nt = n["d"] * q, (n["Y"][1] - n["Y"][0]) * q
    nx, ny = 101.0, 235.5                          # canto esquerdo da face de cima da arruela
    S.rect(nx, ny, nd, nt, "k", fill="#fff")
    hx = nx + nd / 2
    S.rect(hx - 4.5 * q, ny - 3.0 * q, 9.0 * q, 3.0 * q, "k", fill="#fff")      # cabeça panela Ø9 × 3
    S.rect(hx - 2.25 * q, ny + nt, 4.5 * q, 16.0 * q - nt, "k", fill="#fff")    # corpo 4,5 × 16
    S.cl(hx, ny - 3.0 * q - 1.5, hx, ny + 16.0 * q + 1.5)
    S.dim_v(hx - 2.25 * q, ny, hx - 2.25 * q, ny + 16.0 * q, nx - 2.5, "16")
    S.text(nx + nd + 2.0, ny + 0.5, f"N: arruela Ø{nb(n['d'])},", 2.5)
    S.text(nx + nd + 2.0, ny + 4.7, "furo 5 a 6,5", 2.5)
    S.text(nx + nd + 2.0, ny + 8.9, "W3: 4,5 × 16", 2.5)
    frame_and_titleblock(S, tb("ALAVANCA (H, I, J, K, L, M, N)", "1:5", "compensado 18 · aço", "H 4 · I 1 · J 2", 8, part_h=3.5))
    return S.svg("Folha 08 — Alavanca: braço, travessa, empunhadura, eixo e pinos")


# =====================================================================
# FOLHA 09 — BANDEJA P, TIRAS S, CALÇOS Q, FELTRO R (1:2)
# =====================================================================
def f09():
    S = Sheet()
    s = 0.5
    pb = box("P")
    u0, w0 = pb["X"][0], pb["Y"][0]
    PU, PW = span(pb, "X"), span(pb, "Y")
    T = View(S, 46.0, 26.0, s, "w", "u", 1, 1)          # a = Y da bandeja (direita), b = X da bandeja (para baixo)
    loc = lambda b: ((b["Y"][0] - w0, b["Y"][1] - w0), (b["X"][0] - u0, b["X"][1] - u0))
    T.rect(0, PW, 0, PU)
    for st in PT["S"]["strips"]:
        (a0, a1), (b0, b1) = loc(st["box"])
        T.rect(a0, a1, b0, b1, "k", fill="#e6e6e6")
    mat = SPEC["concept"]["matriz_maxima"]
    pap = SPEC["concept"]["papel_maximo"]
    ms = next(st["box"] for st in PT["S"]["strips"] if st["fn"] == "matriz, fundo")
    ml = next(st["box"] for st in PT["S"]["strips"] if st["fn"] == "matriz, lado")
    ps = next(st["box"] for st in PT["S"]["strips"] if st["fn"] == "papel, fundo")
    pl = next(st["box"] for st in PT["S"]["strips"] if st["fn"] == "papel, lado")
    mu0, mw0 = ms["X"][1] - u0, ml["Y"][1] - w0
    pu0, pw0 = ps["X"][1] - u0, pl["Y"][1] - w0
    T.rect(mw0, mw0 + mat["Y"], mu0, mu0 + mat["X"], "p", fill=None)
    T.rect(pw0, pw0 + pap["Y"], pu0, pu0 + pap["X"], "p", fill=None)
    S.text(T.x(mw0 + mat["Y"] / 2), T.y(mu0 + mat["X"] / 2), f"MATRIZ {mat['nome']} ({mat['X']} × {mat['Y']})", 2.5, "middle")
    S.text(T.x(pw0 + pap["Y"] / 2), T.y(pu0 + pap["X"]) - 3.0, f"PAPEL {pap['nome']} ({pap['X']} × {pap['Y']})", 2.5, "middle")
    S.run_v(T.x(0), T.y(0), [
        (T.x(0), T.y(pu0), nb(pu0), 0.0),
        (T.x(mw0) - 1, T.y(ms["X"][0] - u0), nb(ms["X"][0] - u0), 0.0),
        (T.x(mw0) - 1, T.y(mu0), nb(mu0), 0.0),
        (T.x(0), T.y(pl["X"][1] - u0), nb(pl["X"][1] - u0), 0.0),
        (T.x(mw0) - 1, T.y(mu0 + mat["X"]), nb(mu0 + mat["X"]), 0.0),
        (T.x(pw0) - 1, T.y(pu0 + pap["X"]), nb(pu0 + pap["X"]), 0.0),
        (T.x(0), T.y(PU), nb(PU), 0.0)], xd=T.x(0) - 7)
    S.run_h(T.x(0), T.y(0), [
        (T.x(pw0), T.y(pu0) - 1, nb(pw0), 0.0),
        (T.x(ml["Y"][0] - w0), T.y(ml["X"][0] - u0) - 1, nb(ml["Y"][0] - w0), 0.0),
        (T.x(mw0), T.y(mu0) - 1, nb(mw0), 0.0),
        (T.x(mw0 + mat["Y"]), T.y(ms["X"][0] - u0) - 1, nb(mw0 + mat["Y"]), 0.0),
        (T.x(pw0 + pap["Y"]), T.y(pu0) - 1, nb(pw0 + pap["Y"]), 0.0),
        (T.x(PW), T.y(0), nb(PW), 0.0)], yd=T.y(0) - 7)
    B = lambda *a, **k: ball(S, *a, **k)
    B(T.x(PW) + 9, T.y(20), "S", T.x(PW - 10), T.y(6))
    B(T.x(PW) + 9, T.y(100), "S", T.x(ms["Y"][1] - w0 - 20), T.y(ms["X"][0] - u0 + 6))
    B(T.x(PW) + 9, T.y(250), "P", T.x(PW - 20), T.y(PU - 20))
    S.text(T.x(PW / 2), T.y(PU) + 5.5, "BANDEJA P COM TIRAS S, DE CIMA (FRENTE EMBAIXO)", 2.5, "middle", bold=True)
    # tabela de calços
    rows = [[e["matriz"], nb(e["altura"]), " + ".join(str(c) for c in e["calcos"]), nb(e["pilha"])]
            for e in SPEC["stack"]["examples"]]
    y1 = table(S, 27, 205.5, rows, [49, 17, 20, 14], ["MATRIZ", "ALTURA", "CALÇOS Q", "PILHA"],
               title="CALÇOS POR MATRIZ (mm)", align="lccc", rh=4.0)
    # calço Q (1:5), mesma planta da face G
    q = 0.2
    QL, QW = span(QB, "X"), span(QB, "Y")
    qx, qy = 150.0, 209.0
    S.text(140.0, 200.5, "Q · CALÇO (3 CHAPAS) · ESCALA 1:5", 2.5, bold=True)
    S.rect(qx, qy, QL * q, QW * q, "k", fill="#fff")
    S.dim_h(qx, qy, qx + QL * q, qy, qy - 4.0, nb(QL))
    S.dim_v(qx, qy, qx, qy + QW * q, qx - 4, nb(QW))
    S.text(qx + QL * q / 2, qy + QW * q / 2 - 0.5, "MDF 18, 6 e 3", 2.5, "middle")
    for i, t in enumerate([
        "Q: presos sob a face G com fita dupla-face fina,",
        f"ou soltos sobre o feltro. R: feltro de lã {nb(PT['R']['size'][0])} × {nb(PT['R']['size'][1])} × 3.",
        "Pilha = bandeja 6 + matriz + papel + feltro 3 + calços = 36.",
        "S: tiras de MDF 3 coladas; linóleo de 3 mm: papelão de 2.",
    ]):
        S.text(27, y1 + 5 + i * 4.2, t, 2.5)
    frame_and_titleblock(S, tb("BANDEJA, REGISTRO E CALÇOS", "1:2", "MDF 6, MDF 3, MDF 18 · feltro", "P 1 · S 4 · Q 3 · R 1", 9, part_h=3.5))
    return S.svg("Folha 09 — Bandeja P, tiras S, calços Q e feltro R")


# W4 nos braços (posição local: u da ponta de trás, z da aresta de baixo), em quincôncio
W4_ARM = [(150, 25), (280, 65), (410, 25), (640, 65), (720, 25), (800, 65)]
ARM_Y_TOP = box("H", 3)["Y"][1]


SHEETS = {
    "f01": f01,
    "f02": f02,
    "f03": f03,
    "f04": f04,
    "f05": f05,
    "f06": f06,
    "f07": f07,
    "f08": f08,
    "f09": f09,
}

CAPTIONS = {
    "f01": "Folha 01/09: conjunto geral em escala 1:10, com vista lateral (alavanca horizontal em traço contínuo; posições aberta a 105° e mais baixa em traço-dois-pontos), vista superior com os planos de corte A–A e B–B, vista frontal de quem opera e lista de peças.",
    "f02": "Folha 02/09: corte longitudinal A–A do cabeçote pelo plano médio (Y 150), em escala 1:2, com berço, batente O e pilha de 36 mm (de baixo para cima: bandeja, matriz, papel, feltro e calços presos sob a face G), prato pendurado no eixo K e alavanca horizontal.",
    "f03": "Folha 03/09: corte transversal B–B pelo eixo K (X 180), vista parcial em escala 1:2, com as dez lâminas do prato entre os braços e a pilha (bandeja, matriz, papel, feltro e calços sob a face G), e detalhe C da junta do pivô (torre, arruelas, braço, folga de 1 mm e prato) em escala 1:1.",
    "f04": "Folha 04/09: plano de corte da meia chapa de compensado 1600 × 1100 em escala 1:10, lista de corte das peças de compensado e lista dos outros materiais (MDF, feltro e aço).",
    "f05": "Folha 05/09: berço em escala 1:5 (planta sem o tampo, com as onze travessas cotadas pela ponta de trás, e vista lateral com os parafusos W1 e W2); peças soltas B e O a 1:5, C e A a 1:10.",
    "f06": "Folha 06/09: torre D em escala 1:2, vista por fora, com os furos D1 e D2 e as posições dos parafusos W1, W2 e das travas N; encosto E (tira e seção) na mesma escala.",
    "f07": "Folha 07/09: prato em escala 1:2: lâmina F com o furo F1 e os parafusos-grampo W4 (posições A e B), bloco colado visto de frente com o eixo K como gabarito, e face G a 1:5.",
    "f08": "Folha 08/09: alavanca: braço H inteiro a 1:5 com detalhe D da cabeça a 1:1, alavanca montada vista de cima a 1:10, empunhadura J e travessa I a 1:5, eixo K a 1:5, pino L, arruela M e trava N a 1:2.",
    "f09": "Folha 09/09: bandeja P em escala 1:2, vista de cima, com as tiras de registro S e os contornos da matriz A5 e do papel A4 em traço-dois-pontos; calço Q (240 × 180, preso sob a face G) a 1:5 e tabela de calços Q por matriz.",
}


def build_all(which=None):
    out = []
    for k, fn in SHEETS.items():
        if which and k not in which:
            continue
        out.append((k, fn()))
    return out
