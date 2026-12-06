"""Capítulo "guia de montagem": um cartão por passo, com a imagem do modelo 3D (3d/scripts/guia.py),
as marcas e as setas desenhadas por cima, e esquemas 2D para marcar e furar.

As medidas dos esquemas saem da spec; o texto dos passos fica neste arquivo."""
import re
import base64, json, math, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
G3 = ROOT / "3d" / "guia"
MONO = "Space Mono,ui-monospace,Consolas,monospace"


def br(v, d=1):
    s = f"{v:.{d}f}".replace(".", ",")
    return s[:-2] if s.endswith(",0") else s


# ------------------------------------------------------------------ imagem 3D com marcas e setas
def _seta(x1, y1, x2, y2):
    a = math.atan2(y2 - y1, x2 - x1)
    L, w = 34.0, 14.0
    bx, by = x2 - L * math.cos(a), y2 - L * math.sin(a)
    pts = f"{x2:.1f},{y2:.1f} {bx + w * math.sin(a):.1f},{by - w * math.cos(a):.1f} {bx - w * math.sin(a):.1f},{by + w * math.cos(a):.1f}"
    ln = f'x1="{x1:.1f}" y1="{y1:.1f}" x2="{bx:.1f}" y2="{by:.1f}"'
    return (f'<line {ln} stroke="#fff" stroke-width="13" stroke-linecap="round"/>'
            f'<polygon points="{pts}" fill="#fff" stroke="#fff" stroke-width="7" stroke-linejoin="round"/>'
            f'<line {ln} stroke="#111" stroke-width="6"/><polygon points="{pts}" fill="#111"/>')


def _balao(m):
    t, x, y, lx, ly = m["t"], m["x"], m["y"], m["lx"], m["ly"]
    r = 29
    w = r + 9.5 * max(0, len(t) - 1)
    return (f'<line x1="{x}" y1="{y}" x2="{lx}" y2="{ly}" stroke="#fff" stroke-width="6"/>'
            f'<line x1="{x}" y1="{y}" x2="{lx}" y2="{ly}" stroke="#111" stroke-width="2.4"/>'
            f'<circle cx="{x}" cy="{y}" r="6.5" fill="#111" stroke="#fff" stroke-width="2"/>'
            f'<rect x="{lx - w:.1f}" y="{ly - r}" width="{2 * w:.1f}" height="{2 * r}" rx="{r}" fill="#fff" stroke="#111" stroke-width="3"/>'
            f'<text x="{lx}" y="{ly + 10}" text-anchor="middle" font-family="{MONO}" font-weight="700" font-size="29" fill="#111">{t}</text>')


def figura3d(P, pid, alt, canto=None):
    d = P[pid]
    b64 = base64.b64encode((G3 / d["img"]).read_bytes()).decode()
    ov = "".join(_seta(*s) for s in d["setas"])
    if d.get("arco"):
        pts = " ".join(f"{x},{y}" for x, y in d["arco"])
        ov += (f'<polyline points="{pts}" fill="none" stroke="#fff" stroke-width="13" stroke-linejoin="round"/>'
               f'<polyline points="{pts}" fill="none" stroke="#111" stroke-width="6" stroke-dasharray="20 12"/>')
        a = d["arco"]
        ov += _seta(*a[1], *a[0]) + _seta(*a[-2], *a[-1])
    ov += "".join(_balao(m) for m in d["marcas"])
    if canto:           # de onde a prensa é vista, quando não é de frente
        ov += (f'<text x="34" y="{d["h"] - 34}" font-family="{MONO}" font-size="27" fill="#111" stroke="#fff" stroke-width="7" '
               f'stroke-linejoin="round" paint-order="stroke">{canto}</text>')
    return (f'<div class="passo-img"><img src="data:image/webp;base64,{b64}" alt="{alt}" width="{d["w"]}" height="{d["h"]}" loading="lazy" decoding="async">'
            f'<svg class="passo-ov" viewBox="0 0 {d["w"]} {d["h"]}" aria-hidden="true" xmlns="http://www.w3.org/2000/svg">{ov}</svg></div>')


# ------------------------------------------------------------------ esquemas 2D
def esq(w, h, body, alt):
    return (f'<div class="passo-img esq"><svg viewBox="0 0 {w} {h}" role="img" aria-label="{alt}" xmlns="http://www.w3.org/2000/svg">{body}</svg></div>')


def t(x, y, s, cls="", anchor="middle"):
    c = f' class="{cls}"' if cls else ""
    return f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}"{c}>{s}</text>'


def cota_h(x1, x2, y, txt, yt=None, ext=None):
    """cota horizontal com traços oblíquos; ext = y de onde saem as linhas de chamada."""
    o = ""
    if ext is not None:
        for x in (x1, x2):
            o += f'<line class="ch" x1="{x:.1f}" y1="{ext:.1f}" x2="{x:.1f}" y2="{y + (8 if y > ext else -8):.1f}"/>'
    o += f'<line class="ct" x1="{x1:.1f}" y1="{y:.1f}" x2="{x2:.1f}" y2="{y:.1f}"/>'
    for x in (x1, x2):
        o += f'<line class="ct" x1="{x - 6:.1f}" y1="{y + 6:.1f}" x2="{x + 6:.1f}" y2="{y - 6:.1f}"/>'
    return o + t((x1 + x2) / 2, (y - 9) if yt is None else yt, txt)


def cota_v(x, y1, y2, txt, lado=-1, ext=None):
    o = ""
    if ext is not None:
        for y in (y1, y2):
            o += f'<line class="ch" x1="{ext:.1f}" y1="{y:.1f}" x2="{x + (8 if x > ext else -8):.1f}" y2="{y:.1f}"/>'
    o += f'<line class="ct" x1="{x:.1f}" y1="{y1:.1f}" x2="{x:.1f}" y2="{y2:.1f}"/>'
    for y in (y1, y2):
        o += f'<line class="ct" x1="{x - 6:.1f}" y1="{y + 6:.1f}" x2="{x + 6:.1f}" y2="{y - 6:.1f}"/>'
    return o + t(x + lado * 12, (y1 + y2) / 2 + 9, txt, anchor="end" if lado < 0 else "start")


def furo(cx, cy, r, nome=None, dx=0, dy=0):
    o = (f'<circle class="fu" cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}"/>'
         f'<line class="ax" x1="{cx - r - 12:.1f}" y1="{cy:.1f}" x2="{cx + r + 12:.1f}" y2="{cy:.1f}"/>'
         f'<line class="ax" x1="{cx:.1f}" y1="{cy - r - 12:.1f}" x2="{cx:.1f}" y2="{cy + r + 12:.1f}"/>')
    if nome:
        o += t(cx + dx, cy + dy, nome, "b")
    return o


def peca(x, y, w, h, qt=1, cls="pc"):
    """retângulo da peça; com qt > 1, cópias deslocadas atrás indicam a pilha."""
    o = ""
    for i in range(min(qt, 4) - 1, 0, -1):
        o += f'<rect class="pc2" x="{x + 7 * i:.1f}" y="{y - 7 * i:.1f}" width="{w:.1f}" height="{h:.1f}"/>'
    return o + f'<rect class="{cls}" x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}"/>'


def fila(itens, y0, W=1600, margem=20, fs=26, vao_max=90):
    """distribui itens (w, h, desenho(x, y), linhas) numa fila, alinhados por baixo, com o texto sob cada um."""
    cw = fs * 0.6
    slots = [max(i["w"], max(len(s) for s in i["linhas"]) * cw) for i in itens]
    hmax = max(i["h"] for i in itens)
    vao = min(vao_max, (W - 2 * margem - sum(slots)) / max(1, len(itens) - 1))
    assert vao >= 14, ("fila larga demais", sum(slots), vao)
    x = (W - sum(slots) - vao * (len(itens) - 1)) / 2
    o = ""
    for i, s in zip(itens, slots):
        o += i["des"](x + (s - i["w"]) / 2, y0 + hmax - i["h"])
        for k, ln in enumerate(i["linhas"]):
            o += t(x + s / 2, y0 + hmax + 40 + k * (fs + 6), ln, "b" if k == 0 else ("m" if k > 1 else ""))
        x += s + vao
    return o, y0 + hmax + 40 + (max(len(i["linhas"]) for i in itens) - 1) * (fs + 6) + 16


NOMES = dict(A="longarina", B="travessa do berço", C="tampo", D="torre", E="encosto", O="batente", F="lâmina do prato",
             G="face do prato", H="braço", I="travessa da alavanca", J="empunhadura")


def quadro_pecas(GEO):
    """as peças de compensado, todas na mesma escala, com letra, quantidade e medidas."""
    PA, k = GEO["parts"], 0.8

    def item(l):
        a, b = PA[l]["size"][:2]
        w, h = a * k, b * k
        q = PA[l]["qty"]
        return dict(w=w, h=h, des=lambda x, y, w=w, h=h, q=q: peca(x, y, w, h, q),
                    linhas=[f"{l} × {q}", NOMES[l], f"{br(a)} × {br(b)}"])
    o, y = "", 34
    for linha in (("H", "A"), ("C", "D", "G", "F"), ("J", "E", "O", "B", "I")):
        s, y = fila([item(l) for l in linha], y + 14)
        o += s
        y += 26
    return esq(1600, y - 20, o, "As peças de compensado desenhadas na mesma escala, com letra, quantidade e medidas"), sum(PA[l]["qty"] for l in NOMES)


def quadro_ferragens(GEO):
    PA, HW, k, k2 = GEO["parts"], GEO["hardware"], 0.8, 1.3
    tiras = [(b["box"]["Y"][1] - b["box"]["Y"][0], b["box"]["X"][1] - b["box"]["X"][0]) for b in PA["S"]["strips"]]
    tiras = [(max(a, b), min(a, b)) for a, b in tiras]

    def des_tiras(x, y):
        o, yy = "", y
        for a, b in sorted(tiras, reverse=True):
            o += f'<rect class="pc mdf" x="{x:.1f}" y="{yy:.1f}" width="{a * k:.1f}" height="{b * k:.1f}"/>'
            yy += b * k + 12
        return o
    h_tiras = sum(b * k + 12 for a, b in tiras) - 12
    mdf = [
        dict(w=330 * k, h=260 * k, des=lambda x, y: peca(x, y, 330 * k, 260 * k, 1, "pc mdf"), linhas=["P × 1", "bandeja", "MDF de 6 mm", "330 × 260"]),
        dict(w=240 * k, h=180 * k, des=lambda x, y: peca(x, y, 240 * k, 180 * k, 3, "pc mdf"), linhas=["Q × 3", "calços", "MDF de 18, 6 e 3 mm", "240 × 180"]),
        dict(w=max(a for a, b in tiras) * k, h=h_tiras, des=des_tiras, linhas=["S × 4", "tiras de registro", "MDF de 3 mm", "medidas na folha 09"]),
        dict(w=240 * k, h=180 * k, des=lambda x, y: peca(x, y, 240 * k, 180 * k, 1, "pc fel"), linhas=["R × 1", "feltro de lã", "3 mm", "240 × 180"]),
    ]
    o, y = fila(mdf, 30)

    def barra(L):
        return lambda x, y: f'<rect class="aco" x="{x:.1f}" y="{y:.1f}" width="{L * k2:.1f}" height="{19 * k2:.1f}" rx="3"/>'

    def arruela(d, furo_d, qt):
        def f(x, y):
            o = ""
            for i in range(min(qt, 3) - 1, -1, -1):
                o += (f'<circle class="aco" cx="{x + d * k2 / 2 + 7 * i:.1f}" cy="{y + d * k2 / 2 - 7 * i:.1f}" r="{d * k2 / 2:.1f}"/>'
                      f'<circle class="fu" cx="{x + d * k2 / 2 + 7 * i:.1f}" cy="{y + d * k2 / 2 - 7 * i:.1f}" r="{furo_d * k2 / 2:.1f}"/>')
            return o
        return f

    def paraf(L, d, panela=False):
        def f(x, y):
            c, r = y + 14, d * k2 * 0.75
            L2 = L * k2
            cab = (f'<path class="aco" d="M{x:.1f},{c - 2.4 * r:.1f} h{1.2 * r:.1f} v{4.8 * r:.1f} h{-1.2 * r:.1f} z"/>' if panela else
                   f'<path class="aco" d="M{x:.1f},{c - 2.2 * r:.1f} L{x + 1.6 * r:.1f},{c - r:.1f} V{c + r:.1f} L{x:.1f},{c + 2.2 * r:.1f} z"/>')
            x0 = x + (1.2 * r if panela else 1.6 * r)
            corpo = f'<path class="aco" d="M{x0:.1f},{c - r:.1f} H{x + L2 - 2.5 * r:.1f} L{x + L2:.1f},{c:.1f} L{x + L2 - 2.5 * r:.1f},{c + r:.1f} H{x0:.1f} z"/>'
            fil = "".join(f'<line class="ct" x1="{xx:.1f}" y1="{c - r:.1f}" x2="{xx + r:.1f}" y2="{c + r:.1f}"/>'
                          for xx in [x0 + 0.35 * (x + L2 - 2.5 * r - x0) + i * 7 for i in range(int(0.65 * (x + L2 - 2.5 * r - x0) / 7))])
            return cab + corpo + fil
        return f
    q = {kk: HW[kk]["qty"] for kk in ("W1", "W2", "W3", "W4", "M", "N")}
    fer = [
        dict(w=256 * k2, h=19 * k2, des=barra(256), linhas=["K × 1", "eixo do prato", "aço de 3/4 pol.", "256 mm"]),
        dict(w=59 * k2, h=19 * k2, des=barra(59), linhas=["L × 2", "pinos do pivô", "a mesma barra", "59 mm"]),
        dict(w=37 * k2 + 14, h=37 * k2, des=arruela(37, 20, q["M"]), linhas=[f"M × {q['M']}", "arruela lisa", "de 3/4 pol."]),
        dict(w=40 * k2 + 7, h=40 * k2, des=arruela(40, 7, q["N"]), linhas=[f"N × {q['N']}", "arruela larga", "de 40 mm"]),
        dict(w=70 * k2, h=28, des=paraf(70, 5), linhas=[f"W2 × {q['W2']}", "5 × 70"]),
        dict(w=50 * k2, h=28, des=paraf(50, 4.5), linhas=[f"W1 × {q['W1']}", "4,5 × 50"]),
        dict(w=30 * k2, h=28, des=paraf(30, 4), linhas=[f"W4 × {q['W4']}", "4 × 30"]),
        dict(w=16 * k2, h=28, des=paraf(16, 4.5, True), linhas=[f"W3 × {q['W3']}", "4,5 × 16"]),
    ]
    o2, y = fila(fer, y + 40, fs=24, vao_max=60)
    return esq(1600, y, o + o2, "As peças de MDF, o feltro, os três pedaços da barra de aço, as arruelas e os quatro tipos de parafuso")


def esq_barra():
    k, x0, y0, h = 3.0, 150, 110, 58
    o, x = "", x0
    for nome, L in (("K", 256), ("L", 59), ("L", 59)):
        o += f'<rect class="aco" x="{x:.1f}" y="{y0}" width="{L * k:.1f}" height="{h}"/>'
        o += t(x + L * k / 2, y0 + h / 2 + 10, nome, "b")
        o += cota_h(x, x + L * k, y0 - 30, str(L), ext=y0)
        x += L * k
        o += f'<line class="corte" x1="{x:.1f}" y1="{y0 - 14}" x2="{x:.1f}" y2="{y0 + h + 14}"/>'
        x += 6
    o += f'<path class="aco sobra" d="M{x:.1f},{y0} h70 l-14,{h / 2} l14,{h / 2} h-70 z"/>' + t(x + 36, y0 + h + 44, "sobra", "m")
    o += t(x0 + 256 * k / 2, y0 + h + 44, "eixo do prato", "m") + t(x0 + 256 * k + 6 + 59 * k, y0 + h + 44, "dois pinos do pivô", "m")
    return esq(1600, 250, o, "A barra de aço com as marcas de corte: um pedaço de 256 mm e dois de 59 mm")


def esq_torres(GEO):
    D = GEO["parts"]["D"]
    cw, ch = D["size"][:2]
    h = {f["id"]: f for f in D["holes"]}
    k, y0 = 1.3, 70
    r = 9.5 * k

    def torre(x0, d2):
        o = peca(x0, y0, cw * k, ch * k, 1 if d2 else 2)
        yb = y0 + ch * k
        cx1, cy = x0 + h["D1"]["X"] * k, yb - h["D1"]["Z"] * k
        o += furo(cx1, cy, r, "D1", 0, -30)
        o += cota_v(x0 - 46, cy, yb, br(h["D1"]["Z"]), ext=x0)
        if d2:
            cx2 = x0 + h["D2"]["X"] * k
            o += furo(cx2, cy, r, "D2", 0, -30)
            o += cota_h(x0, cx1, yb + 46, br(h["D1"]["X"]), ext=yb) + cota_h(cx1, cx2, yb + 46, br(h["D2"]["X"] - h["D1"]["X"]))
            o += cota_h(cx2, x0 + cw * k, yb + 46, br(cw - h["D2"]["X"]), ext=yb)
        else:
            o += cota_h(x0, cx1, yb + 46, br(h["D1"]["X"]), ext=yb) + cota_h(cx1, x0 + cw * k, yb + 46, br(cw - h["D1"]["X"]), ext=yb)
        o += t(x0 + 4, yb + 96, "trás", "m", "start") + t(x0 + cw * k - 4, yb + 96, "frente", "m", "end")
        return o
    xa, xb = 300, 920
    o = torre(xa, False) + torre(xb, True)
    o += t(xa + cw * k / 2, 40, "as duas torres juntas", "b") + t(xb + cw * k / 2, 40, "só a torre direita", "b")
    o += cota_v(xb + cw * k + 50, y0, y0 + ch * k, br(ch), 1, ext=xb + cw * k)
    return esq(1600, y0 + ch * k + 120, o, "Posição dos furos nas torres: D1 a 140 mm da borda de trás e 242 mm da base; D2, só na torre direita, 40 mm à frente de D1")


def esq_bracos(GEO):
    Hh = GEO["parts"]["H"]
    L, w = Hh["size"][:2]
    x_ini = Hh["boxes"][0]["X"][0]
    h1, h2 = (f["X"] - x_ini for f in Hh["holes"])
    k, x0, y0 = 1.55, 118, 120
    r = 9.5 * k
    yb = y0 + w * k
    o = peca(x0, y0, L * k, w * k, 2)
    o += furo(x0 + h1 * k, y0 + w * k / 2, r, "H1", 0, -34) + furo(x0 + h2 * k, y0 + w * k / 2, r, "H2", 0, -34)
    o += cota_h(x0, x0 + h1 * k, yb + 44, br(h1), ext=yb) + cota_h(x0 + h1 * k, x0 + h2 * k, yb + 44, br(h2 - h1))
    o += cota_v(x0 - 44, y0 + w * k / 2, yb, br(w / 2), ext=x0)
    o += cota_h(x0, x0 + L * k, yb + 100, br(L), ext=yb)
    o += t(x0 + 4, yb + 150, "ponta de trás (lado das torres)", "m", "start") + t(x0 + L * k - 4, yb + 150, "ponta da frente (lado da empunhadura)", "m", "end")
    o += t(x0 + L * k / 2, 56, "duas camadas de cada vez", "b")
    return esq(1600, yb + 176, o, "Posição dos furos nos braços: H1 a 50 mm da ponta de trás e H2 a 90 mm, os dois a meia largura"), h1, h2, w / 2


def esq_laminas(GEO):
    F = GEO["parts"]["F"]
    L, w = F["size"][:2]
    cx_mm = F["holes"][0]["X"] - F["boxes"][0]["X"][0]
    cz_mm = F["holes"][0]["Z"] - F["boxes"][0]["Z"][0]
    k, y0 = 2.0, 80
    r = 9.5 * k
    yb = y0 + w * k

    def lam(x0, qt, cotas):
        o = peca(x0, y0, L * k, w * k, qt)
        o += furo(x0 + cx_mm * k, yb - cz_mm * k, r, "F1", 0, -40)
        if cotas:
            o += cota_h(x0, x0 + cx_mm * k, yb + 46, br(cx_mm), ext=yb) + cota_h(x0 + cx_mm * k, x0 + L * k, yb + 46, br(L - cx_mm), ext=yb)
            o += cota_v(x0 - 46, yb - cz_mm * k, yb, br(cz_mm), ext=x0)
        o += t(x0 + L * k / 2, yb - 14, "borda de baixo", "m")
        return o
    xa, xb = 200, 920
    o = lam(xa, 1, True) + lam(xb, 4, False)
    o += t(xa + L * k / 2, 44, "a primeira lâmina", "b") + t(xb + L * k / 2, 44, "as outras nove, pelo furo da primeira", "b")
    o += _seta_esq(xa + L * k + 60, y0 + w * k / 2, xb - 50, y0 + w * k / 2)
    return esq(1600, yb + 80, o, "Posição do furo F1 na lâmina do prato: no meio do comprimento e a 70 mm da borda de baixo"), cx_mm, cz_mm


def _seta_esq(x1, y1, x2, y2):
    a = math.atan2(y2 - y1, x2 - x1)
    L, w = 26.0, 10.0
    bx, by = x2 - L * math.cos(a), y2 - L * math.sin(a)
    return (f'<line class="st" x1="{x1:.1f}" y1="{y1:.1f}" x2="{bx:.1f}" y2="{by:.1f}"/>'
            f'<polygon class="sp" points="{x2:.1f},{y2:.1f} {bx + w * math.sin(a):.1f},{by - w * math.cos(a):.1f} {bx - w * math.sin(a):.1f},{by + w * math.cos(a):.1f}"/>')


def esq_quadro(GEO):
    """vista de cima do quadro, com a posição de cada travessa medida da ponta de trás."""
    A, B = GEO["parts"]["A"], GEO["parts"]["B"]
    L = A["size"][0]
    xs = [b["X"][0] for b in B["boxes"]]
    y_in0, y_in1 = B["boxes"][0]["Y"]
    k, x0, y0 = 1.6, 128, 150
    esp = 18 * k
    ya, yb = y0, y0 + esp + (y_in1 - y_in0) * k
    o = f'<rect class="pc" x="{x0}" y="{ya:.1f}" width="{L * k:.1f}" height="{esp:.1f}"/><rect class="pc" x="{x0}" y="{yb:.1f}" width="{L * k:.1f}" height="{esp:.1f}"/>'
    o += t(x0 + L * k * 0.84, ya - 12, "A", "b") + t(x0 + L * k * 0.84, yb + esp + 30, "A", "b")
    for i, x in enumerate(xs):
        xx = x0 + x * k
        frente = i >= len(xs) - 4
        o += f'<rect class="{"pc" if frente else "pc cola"}" x="{xx:.1f}" y="{ya + esp:.1f}" width="{esp:.1f}" height="{yb - ya - esp:.1f}"/>'
        o += f'<line class="ch" x1="{xx:.1f}" y1="{ya - 6:.1f}" x2="{xx:.1f}" y2="{ya - (54 if i % 2 else 22):.1f}"/>'
        o += t(xx, ya - (62 if i % 2 else 30), br(x), "", "middle")
        if frente:
            for yy in (ya + esp / 2, yb + esp / 2):
                for dx in (-4.5, 4.5):
                    o += f'<circle class="pf" cx="{xx + esp / 2 + dx:.1f}" cy="{yy:.1f}" r="3.6"/>'
    o += t(x0 + 4, ya - 104, "distância da ponta de trás até a face de trás de cada travessa B", "m", "start")
    xm = x0 + (xs[0] + xs[6] + 18) / 2 * k
    o += f'<line class="ct" x1="{x0:.1f}" y1="{yb + esp + 56:.1f}" x2="{x0 + (xs[6] + 18) * k:.1f}" y2="{yb + esp + 56:.1f}"/>'
    o += t(xm, yb + esp + 90, "sete de trás: só cola", "", "middle")
    xf0 = x0 + xs[-4] * k
    o += f'<line class="ct" x1="{xf0:.1f}" y1="{yb + esp + 56:.1f}" x2="{x0 + L * k:.1f}" y2="{yb + esp + 56:.1f}"/>'
    o += t((xf0 + x0 + L * k) / 2, yb + esp + 90, "quatro da frente: cola e dois parafusos W1 em cada ponta", "", "middle")
    o += t(x0 - 14, (ya + yb + esp) / 2 + 9, "trás", "m", "end") + t(x0 + L * k + 14, (ya + yb + esp) / 2 + 9, "frente", "m", "start")
    # a corda do item 6: uma volta por fora do quadro todo, torcida com um pedaço de madeira
    f = 5
    o += f'<rect class="tr" style="stroke:var(--fg);stroke-width:2.4" x="{x0 - f}" y="{ya - f:.1f}" width="{L * k + 2 * f:.1f}" height="{yb + esp - ya + 2 * f:.1f}" rx="6"/>'
    xp = x0 + (xs[-3] + xs[-2] + 18) / 2 * k
    o += f'<rect class="pc" x="{xp - 7:.1f}" y="{yb + esp + 1:.1f}" width="14" height="46"/>'
    o += t(xp - 20, yb + esp + 34, "corda em volta do quadro, torcida com um pedaço de madeira", "m", "end")
    return esq(1600, yb + esp + 112, o, "Vista de cima do quadro: as onze travessas entre as duas longarinas, com a distância de cada uma até a ponta de trás, e a corda em volta do quadro"), xs


def esq_bandeja(GEO):
    """vista de cima da bandeja, com o fundo (lado do batente) no alto."""
    P, S = GEO["parts"]["P"], GEO["parts"]["S"]["strips"]
    X0, Y0 = P["box"]["X"][0], P["box"]["Y"][0]
    cx, cy = P["size"][:2]            # 330 (trás-frente) × 260 (esquerda-direita)
    k, x0, y0 = 1.5, 560, 96
    o = f'<rect class="pc mdf" x="{x0}" y="{y0}" width="{cy * k:.1f}" height="{cx * k:.1f}"/>'
    R = {}
    for s in S:
        b = s["box"]
        xa, xb = (b["Y"][0] - Y0) * k + x0, (b["Y"][1] - Y0) * k + x0
        ya, yb = (b["X"][0] - X0) * k + y0, (b["X"][1] - X0) * k + y0
        R[s["fn"]] = (xa, ya, xb, yb, b)
        o += f'<rect class="tira" x="{xa:.1f}" y="{ya:.1f}" width="{xb - xa:.1f}" height="{yb - ya:.1f}"/>'
    mf, ml, pf, pl = R["matriz, fundo"], R["matriz, lado"], R["papel, fundo"], R["papel, lado"]
    # contornos do papel A4 e da matriz A5
    o += f'<rect class="tr" x="{pl[2]:.1f}" y="{pf[3]:.1f}" width="{210 * k:.1f}" height="{297 * k:.1f}"/>'
    o += f'<rect class="tr" x="{ml[2]:.1f}" y="{mf[3]:.1f}" width="{148 * k:.1f}" height="{210 * k:.1f}"/>'
    o += t(ml[2] + 148 * k / 2, mf[3] + 210 * k * 0.75, "matriz A5", "m") + t(pl[2] + 210 * k - 12, pf[3] + 297 * k - 16, "papel A4", "m", "end")
    d_fundo = mf[4]["X"][0] - X0
    d_lado = ml[4]["Y"][0] - Y0
    assert mf[4]["Y"][0] == ml[4]["Y"][0] and mf[4]["X"][1] == ml[4]["X"][0]   # a tira do fundo vai até o canto do L
    o += cota_v(x0 + cy * k + 46, y0, mf[1], br(d_fundo), 1, ext=mf[2])
    o += cota_h(x0, ml[0], y0 + cx * k + 40, br(d_lado), ext=ml[3])
    o += t(x0 + cy * k / 2, y0 - 24, "fundo (lado do batente)", "m") + t(x0 + cy * k / 2, y0 + cx * k + 86, "frente (lado de quem opera)", "m")

    def chamada(px, py, tx, ty, txt, anchor):
        return (f'<line class="ct" x1="{px:.1f}" y1="{py:.1f}" x2="{tx:.1f}" y2="{ty:.1f}"/><circle class="pf" cx="{px:.1f}" cy="{py:.1f}" r="4"/>'
                + t(tx + (-10 if anchor == "end" else 10), ty + 9, txt, "", anchor))
    def med(r):
        a, b = r[4]["Y"][1] - r[4]["Y"][0], r[4]["X"][1] - r[4]["X"][0]
        return f"{br(max(a, b))} × {br(min(a, b))}"
    o += chamada(pf[0] + 60, (pf[1] + pf[3]) / 2, x0 - 60, y0 + 20, f"papel, no fundo · {med(pf)}", "end")
    o += chamada((pl[0] + pl[2]) / 2, (pl[1] + pl[3]) / 2, x0 - 60, y0 + 190, f"papel, do lado · {med(pl)}", "end")
    o += chamada(mf[2] - 30, (mf[1] + mf[3]) / 2, x0 + cy * k + 120, y0 + 130, f"matriz, no fundo · {med(mf)}", "start")
    o += chamada((ml[0] + ml[2]) / 2, ml[3] - 24, x0 + cy * k + 120, y0 + 236, f"matriz, do lado · {med(ml)}", "start")
    return (esq(1600, y0 + cx * k + 110, o, "Vista de cima da bandeja com as quatro tiras de registro, a matriz A5 e o papel A4"),
            d_fundo, d_lado, {k_: med(v) for k_, v in (("pf", pf), ("pl", pl), ("mf", mf), ("ml", ml))})


# ------------------------------------------------------------------ cartões
def esq_pinos_prato(GEO):
    """vista de frente, fora de escala na folga: o prato entre as pontas dos dois pinos L."""
    PA = GEO["parts"]
    ly = sorted(c["Y"] for c in GEO["hardware"]["L"]["cyls"])
    assert PA["G"]["box"]["Y"][0] - ly[0][1] == 1 and ly[1][0] - PA["G"]["box"]["Y"][1] == 1, ly   # 1 mm de cada lado
    ya, yb, pa, pb = 12, 156, 55, 113
    o = ""
    for x in (380, 1160):
        o += f'<rect class="pc" x="{x}" y="{ya}" width="60" height="{yb - ya}"/>' + t(x + 30, yb + 30, "torre", "m")
    o += f'<rect class="pc" x="584" y="{ya + 12}" width="432" height="{yb - ya - 24}"/>' + t(800, 94, "prato", "b")
    for x, lx, anc, tx in ((380, 505, "end", 362), (1030, 1095, "start", 1238)):
        o += f'<rect class="aco" x="{x}" y="{pa}" width="190" height="{pb - pa}"/>' + t(lx, pa - 12, "pino L", "m")
        o += t(tx, 92, "rente por fora", "m", anc)
    for x in (577, 1023):
        o += f'<line class="ct" x1="{x}" y1="{pb + 8}" x2="{x}" y2="{yb + 8}"/>' + t(x, yb + 30, "folga")
    return esq(1600, 196, o, "Vista de frente: o prato entre as pontas dos dois pinos L, que atravessam as torres, com folga dos dois lados")


def _nb(s):
    """prende o número à unidade e ao sinal de vezes, para a linha não quebrar entre eles."""
    s = re.sub(r"(\d) (mm\b|×)", "\\1\u00a0\\2", s)
    return re.sub(r"× (\d)", "×\u00a0\\1", s)


def passo(n, titulo, etapa, figs, acoes, usa, nota=None, confira=None, cuidado=None):
    acoes = [_nb(a) for a in acoes]
    nota, confira, cuidado = (x and _nb(x) for x in (nota, confira, cuidado))
    extra = ""
    if nota:
        extra += f'<p class="passo-p">{nota}</p>'
    if confira:
        extra += f'<p class="passo-c"><b>Confira.</b> {confira}</p>'
    if cuidado:
        extra += f'<p class="passo-c"><b>Cuidado.</b> {cuidado}</p>'
    so_esq = " so-esq" if figs[0].startswith('<div class="passo-img esq"') else ""
    return (f'<article class="passo{so_esq}" id="g{n:02d}"><div class="passo-h"><span class="passo-n">{n:02d}</span><h4>{titulo}</h4>'
            f'<span class="passo-e">{etapa}</span></div>{"".join(figs)}'
            f'<div class="passo-t"><div><ol class="passo-a">{"".join(f"<li>{a}</li>" for a in acoes)}</ol>{extra}</div>'
            f'<ul class="passo-u">{"".join(f"<li>{u}</li>" for u in usa)}</ul></div></article>')


def u(letra, nome, qt=None):
    return f'<b>{letra}</b><span>{qt}×</span>{nome}'


def f_(nome):
    return f'<i></i><span></span>{nome}'


def guia_html(GEO, th_min, th_open):
    P = json.loads((G3 / "passos.json").read_text(encoding="utf-8"))
    PA, HW = GEO["parts"], GEO["hardware"]
    fig_pecas, n_pecas = quadro_pecas(GEO)
    fig_torres = esq_torres(GEO)
    fig_bracos, h1, h2, meio = esq_bracos(GEO)
    fig_lam, fx, fz = esq_laminas(GEO)
    fig_quadro, xs = esq_quadro(GEO)
    fig_band, d_fundo, d_lado, TIRA = esq_bandeja(GEO)
    D1, D2 = PA["D"]["holes"]
    E = PA["E"]["boxes"]
    e_tras, e_topo = E[0]["X"][0], PA["D"]["size"][1] - E[0]["Z"][1]
    vao_torres = PA["D"]["boxes"][1]["Y"][0] - PA["D"]["boxes"][0]["Y"][1]
    larg_prato = PA["G"]["size"][1]
    i_meio = (PA["I"]["box"]["X"][0] + PA["I"]["box"]["X"][1]) / 2 - GEO["lever"]["pivot_axis"]["X"]
    j_ponta = PA["H"]["boxes"][0]["X"][1] - PA["J"]["boxes"][0]["X"][1]
    N = HW["N"]["discs"]
    n_baixo = GEO["lever"]["pivot_axis"]["Z"] - N[0]["Z"]
    vao = GEO["stack"]["gap_at_theta0"]
    for kk, med in (("W1", "4,5 × 50"), ("W2", "5 × 70"), ("W3", "4,5 × 16"), ("W4", "4 × 30")):
        assert med in HW[kk]["name"], (kk, HW[kk]["name"])        # as medidas dos parafusos escritas nos passos
    assert len(xs) == 11 and PA["B"]["qty"] == 11
    # os furos das torres caem no meio das sete travessas de trás, que ficam nos riscos do passo 06
    w2_x = HW["W2"]["positions"]["torre_longarina_travessa"]["at_X"]
    w2_meio = PA["B"]["size"][2] / 2
    assert w2_x == [x + w2_meio for x in xs[:7]] and w2_meio == 9, (w2_x, xs)

    tampo_topo = PA["C"]["box"]["Z"][1]
    j_meio = (PA["J"]["boxes"][0]["X"][0] + PA["J"]["boxes"][0]["X"][1]) / 2 - GEO["lever"]["pivot_axis"]["X"]
    k_folga = vao_torres - (HW["K"]["cyl"]["Y"][1] - HW["K"]["cyl"]["Y"][0])
    n_trav_tampo = sum(1 for x in xs if x + 18 <= PA["C"]["size"][0])
    assert vao == 36 and n_trav_tampo == 10 and j_meio == GEO["lever"]["handle_radius"]

    arm0 = PA["H"]["boxes"][0]["X"][0]
    pilha = PA["H"]["boxes"][0]["Z"][0] - tampo_topo           # altura do apoio que deixa a alavanca na horizontal
    tr0, tr1 = PA["I"]["box"]["X"][0] - arm0 - 11, PA["I"]["box"]["X"][1] - arm0 + 11
    j_livre = PA["H"]["size"][0] - (PA["J"]["boxes"][0]["X"][0] - arm0) + 7.5
    folga_lat = vao_torres - (PA["H"]["boxes"][3]["Y"][1] - PA["H"]["boxes"][0]["Y"][0])
    assert pilha == 79 and (tr0, tr1) == (480, 520) and j_livre == 60 and folga_lat == 10, (pilha, tr0, tr1, j_livre, folga_lat)
    # o centro de massa da alavanca tem de cair sobre o tampo, ou a pilha de apoio do passo 18 não a segura
    _cx = [(b_, (b_["X"][0] + b_["X"][1]) / 2) for b_ in PA["H"]["boxes"] + [PA["I"]["box"]] + PA["J"]["boxes"]]
    _vol = lambda b_: (b_["X"][1] - b_["X"][0]) * (b_["Y"][1] - b_["Y"][0]) * (b_["Z"][1] - b_["Z"][0])
    cg_alav = sum(_vol(b_) * x for b_, x in _cx) / sum(_vol(b_) for b_, x in _cx)
    assert PA["G"]["size"][0] + 60 < cg_alav < PA["C"]["box"]["X"][1] - 15, cg_alav
    assert HW["W4"]["uso"]["sobra"] == 1 and HW["W4"]["qty"] == 40
    assert N[1]["X"] == (D1["X"] + D2["X"]) / 2 and N[1]["Z"] == D1["Z"]
    e_pos = HW["W1"]["positions"]["torre_em_encosto"]
    e_par, e_par_z = e_pos["at_X"], PA["D"]["size"][1] - e_pos["at_Z"][0]
    assert e_par == [33, 51] and e_par_z == 31 and PA["E"]["size"][0] == vao_torres, (e_par, e_par_z)
    i_par = HW["W2"]["positions"]["braço_em_travessa_I"]
    hz0, hz1 = PA["H"]["boxes"][0]["Z"]
    i_px, i_pz = i_par["at_X"][0] - arm0, i_par["at_Z"][0] - hz0
    assert (i_px, i_pz) == (500, 23) and hz1 - i_par["at_Z"][1] == i_pz and i_px == (tr0 + tr1) / 2, (i_px, i_pz)
    cola = f_("cola de madeira")
    lt = f_("lápis e trena")
    fx3 = f_("furadeira, broca longa de 3 mm, escareador e chave de fenda")
    chata = f_("furadeira e broca chata de 3/4 pol.")
    S = []
    S.append('<h3 class="guia-etapa" id="g-prep"><span>etapa 1</span>Preparação: conferir, serrar e furar</h3>'
             '<p>Todos os furos e os cortes do aço são feitos antes de qualquer colagem. Com as peças ainda soltas é mais fácil prendê-las na bancada, '
             'e os pedaços da barra já ficam à mão para alinhar as colagens das etapas 3 e 4. As medidas vêm das folhas 06, 07 e 08.</p>'
             '<p>Use óculos de proteção ao serrar e ao furar. Prenda sempre a peça na bancada e, ao usar a broca chata, segure a furadeira com as duas mãos: '
             'ela pode agarrar na madeira e dar um tranco.</p>')
    S.append(passo(
        1, "Confira as peças", "preparação",
        [fig_pecas, quadro_ferragens(GEO),
         figura3d(P, "pecas", "Vista explodida da prensa, com a letra de cada peça")],
        ["Separe as peças por letra e escreva a letra a lápis numa face de cada uma.",
         "Confira as quantidades e, com a trena, as medidas. Peças de compensado com a mesma letra têm de ser iguais entre si (os calços Q e as tiras S têm medidas diferentes de propósito); se uma diferir das outras em mais de 1 mm, peça à loja que a refaça.",
         "Guarde as sobras da chapa. Elas protegem a saída dos furos na hora de furar, e uma delas apoia o prato na montagem (passo 17).",
         "Veja na terceira figura, a vista explodida, onde cada peça fica na prensa pronta."],
        [f_("lápis"), f_("trena")],
        nota=f"As duas primeiras figuras mostram tudo o que entra na prensa: {n_pecas} peças de compensado de 18 mm, desenhadas na mesma escala, "
             "e depois o MDF, o feltro, o aço, as arruelas e os parafusos. As medidas estão em milímetros. Dos 40 parafusos W4, um é de reserva."))
    S.append(passo(
        2, "Serre a barra de aço", "preparação · folha 08",
        [esq_barra()],
        ["Meça 256 mm a partir de uma ponta da barra e marque com a caneta.",
         "Deite a barra na beira da bancada, com a marca uns 30 mm para fora, ponha uma sobra de madeira por cima dela e aperte com os dois grampos, até a barra não girar. Corte na marca com a serra de arco.",
         "Meça 59 mm a partir da ponta nova, marque e corte. Faça o mesmo para o segundo pedaço de 59 mm; nesse último corte, prenda o pedaço de 59 mm e deixe a marca rente à beira da bancada.",
         "Lime as rebarbas, as lascas de aço que ficam no corte, e arredonde de leve as quinas das pontas. Com as quinas arredondadas, o aço entra nos furos sem lascar a madeira."],
        [u("K", "eixo do prato", 1), u("L", "pinos do pivô", 2), f_("serra de arco"), f_("lima"), f_("dois grampos e uma sobra de madeira"), f_("caneta e trena")],
        nota="O pedaço comprido é o eixo K, que atravessa o prato. Os dois curtos são os pinos L, em torno dos quais a alavanca gira. "
             "Cada pedaço é medido depois do corte anterior porque a serra come cerca de 1 mm da barra."))
    S.append(passo(
        3, "Fure as torres", "preparação · folha 06",
        [fig_torres],
        ["Ponha as duas torres D uma sobre a outra, com as bordas alinhadas, e prenda-as com dois grampos. Na falta deles, use dois parafusos W4 em cantos opostos e tire-os depois.",
         f"Escolha uma borda de {br(PA['D']['size'][0])} mm para ser a de baixo e uma de {br(PA['D']['size'][1])} mm para ser a de trás. Escreva <em>baixo</em> e <em>trás</em> a lápis nessas bordas, nas duas torres.",
         f"Marque o centro do furo D1 a {br(D1['X'])} mm da borda de trás e a {br(D1['Z'])} mm da borda de baixo.",
         "Ponha uma sobra de madeira por baixo e fure as duas torres de uma vez, com a broca chata de 3/4 pol. e a furadeira bem na vertical. A sobra impede que a saída do furo lasque.",
         f"Separe as torres e escolha uma para ser a da direita. Só nela, faça o furo D2, {br(D2['X'] - D1['X'])} mm à frente do D1 e na mesma altura."],
        [u("D", "torre", 2), chata, f_("grampos"), f_("sobra de madeira"), lt],
        nota="Furadas juntas, as duas torres ficam com o furo D1 no mesmo lugar, e os dois pinos do pivô saem alinhados. "
             "O furo D2 serve só para enfiar o eixo K na montagem; por isso existe numa torre só.",
        confira=f"Um pino L tem de entrar no furo D1 e girar à mão. Se agarrar, alargue o furo com uma lixa enrolada num lápis. Entre os centros dos furos D1 e D2 tem de haver {br(D2['X'] - D1['X'])} mm."))
    S.append(passo(
        4, "Fure os braços", "preparação · folha 08",
        [fig_bracos],
        ["Ponha duas camadas H uma sobre a outra, com as pontas e as bordas alinhadas, e prenda-as com grampos.",
         f"Escolha uma ponta para ser a de trás. A partir dela, marque o furo H1 a {br(h1)} mm e o H2 a {br(h2)} mm, os dois no meio da largura, a {br(meio)} mm de cada borda.",
         "Fure as duas de uma vez, com a furadeira bem na vertical e uma sobra de madeira por baixo.",
         "Ponha uma das camadas furadas sobre as outras duas, alinhe, prenda e fure passando a broca pelos furos prontos."],
        [u("H", "braço (camada)", 4), chata, f_("grampos"), f_("sobra de madeira"), lt],
        nota="Com a primeira camada servindo de gabarito, as quatro ficam com a mesma distância entre os furos.",
        confira="O eixo K tem de entrar no furo H2 das quatro camadas e girar à mão: é nesses furos que ele gira quando a alavanca sobe e desce. Se agarrar, alargue o furo com uma lixa enrolada num lápis.",
        cuidado=f"Os {br(h2 - h1)} mm entre os furos H1 e H2 definem quanto a prensa multiplica a força das mãos. Eles também têm de ser iguais aos "
                f"{br(D2['X'] - D1['X'])} mm entre os furos D1 e D2 da torre, ou o eixo K não entra na montagem. Meça duas vezes antes de furar."))
    S.append(passo(
        5, "Fure as lâminas do prato", "preparação · folha 07",
        [fig_lam],
        [f"Numa lâmina F, marque o furo F1 no meio do comprimento, a {br(fx)} mm de cada ponta, e a {br(fz)} mm da borda de baixo. Fure, com uma sobra de madeira por baixo.",
         "Ponha essa lâmina sobre outras duas ou três, bem alinhadas, prenda e fure as de baixo passando a broca pelo furo pronto.",
         "Repita até furar as dez. Em cada uma, risque uma seta apontando para a borda de baixo."],
        [u("F", "lâmina do prato", 10), chata, f_("grampos"), f_("sobra de madeira"), lt],
        nota="O furo fica mais perto da borda de cima que da de baixo. A seta evita que uma lâmina seja colada de cabeça para baixo.",
        confira="O eixo K tem de passar pelas dez lâminas empilhadas."))

    S.append('<h3 class="guia-etapa" id="g-berco"><span>etapa 2</span>Berço e torres</h3>'
             '<p>O berço é a base da prensa. Monte-o numa mesa plana, com as folhas 05 e 06 abertas ao lado.</p>')
    S.append(passo(
        6, "Monte o quadro", "berço · folha 05",
        [figura3d(P, "quadro", "As onze travessas B de pé entre as duas longarinas A, com os parafusos W1 entrando por fora"), fig_quadro],
        ["Escreva <em>trás</em> numa ponta de cada longarina A. Deite as duas lado a lado, encostadas, com essas pontas alinhadas. As faces viradas para cima serão as de dentro.",
         "Com o esquadro, risque nas duas, de uma vez, a posição de cada travessa (figura de baixo).",
         "Nas duas longarinas, faça os furos-guia das quatro travessas da frente, dois por travessa, nas posições da folha 05, com uma sobra por baixo. Vire-as e escareie os furos na face de fora.",
         "Ponha as longarinas de pé sobre a mesa, com os riscos para dentro e uma delas encostada numa parede. Comece pelas quatro travessas da frente, uma de cada vez: "
         "cola nas pontas e a travessa de pé entre as longarinas, com a face de trás no risco.",
         "Apertando a longarina livre contra a travessa, passe a broca pelos furos prontos até entrar nela e ponha os dois parafusos W1. "
         "Com as quatro presas, vire o quadro e faça o mesmo do outro lado.",
         "Cole as sete de trás, só com cola, abrindo um pouco as pontas das longarinas para não raspá-la. Amarre uma corda em volta do quadro todo, a meia altura, "
         "enfie um pedaço de madeira debaixo dela, gire-o até apertar e apoie a ponta dele numa longarina, para não desenrolar, até a cola secar."],
        [u("A", "longarina", 2), u("B", "travessa do berço", 11), u("W1", "parafuso 4,5 × 50", 16), cola, fx3, f_("esquadro"), f_("corda"), lt],
        confira="As travessas ficam rentes às longarinas em cima e embaixo, e as sete de trás, a menos de 3 mm do risco. "
                "Com a cola fresca, encoste o esquadro nos cantos; se sobrar fresta, uma longarina está à frente da outra: afrouxe os parafusos, empurre-a pela ponta até as duas pontas de trás ficarem rentes à travessa de trás e aperte de novo."))
    S.append(passo(
        7, "Cole o tampo e o batente", "berço · folha 05",
        [figura3d(P, "tampo", "O tampo C descendo sobre o quadro, com o batente O e os doze parafusos W1 acima dele")],
        ["Passe cola no topo das longarinas e das dez travessas que ficam debaixo do tampo C, e assente-o rente atrás e dos dois lados.",
         "Prenda o tampo com doze parafusos W1, nas posições da folha 05. Escareie um pouco mais fundo, para as cabeças ficarem 1 mm abaixo da superfície.",
         "Cole o batente O sobre o tampo, rente à borda de trás. Ele não leva parafuso."],
        [u("C", "tampo", 1), u("O", "batente", 1), u("W1", "parafuso 4,5 × 50", 12), cola, fx3, lt],
        nota="A bandeja desliza sobre o tampo; uma cabeça saliente a faria enroscar. O batente é onde ela para, debaixo do prato."))
    S.append(passo(
        8, "Cole as torres", "berço · folha 06",
        [figura3d(P, "torres", "As duas torres D encostando por fora das longarinas, com os parafusos W2")],
        ["Sem cola, encoste cada torre por fora de uma longarina, rente atrás e embaixo, com as bordas marcadas <em>trás</em> e <em>baixo</em> nos seus lugares. "
         "A do furo D2 vai à direita de quem olha da frente da prensa.",
         f"Confira se o centro do furo D1 fica a {br(D1['X'])} mm da ponta de trás e a {br(D1['Z'])} mm da mesa. Se não ficar, a torre está virada.",
         "Segurando a torre, faça os dois furos-guia da folha 06 mais afastados um do outro e ponha dois parafusos W2. Com ela presa, faça os outros doze. Os quatorze têm 60 mm de fundo (uma fita colada na broca marca a medida) e são escareados.",
         f"Tire os dois parafusos e a torre, passe cola em toda a parte dela que encosta na longarina e na borda do tampo, uma faixa de {br(PA['D']['size'][0])} × {br(tampo_topo)} mm, e encoste de novo.",
         f"Ponha os quatorze parafusos W2 de cada torre. Cada um entra no meio de uma das sete travessas de trás, conferidas no passo 06: os furos da folha 06 ficam {br(w2_meio)} mm à frente dos riscos."],
        [u("D", "torre", 2), u("W2", "parafuso 5 × 70", 28), cola, fx3, lt],
        cuidado="Esta junta colada segura toda a força da prensada. Espalhe a cola na faixa inteira, sem falhas; com os furos já feitos, os parafusos a apertam antes que ela comece a secar."))
    S.append(passo(
        9, "Prenda o encosto", "berço · folha 06",
        [figura3d(P, "encosto", "O encosto E descendo entre as torres, no alto, com dois parafusos W1 de cada lado")],
        ["Cole as duas tiras E uma na outra pelas faces largas e aperte com os dois grampos até a cola secar.",
         f"Por fora de cada torre, faça dois furos-guia escareados, a {br(e_par[0])} e a {br(e_par[1])} mm da borda de trás e {br(e_par_z)} mm abaixo do topo. Por dentro, risque uma linha a {br(e_tras)} mm dessa borda e outra a {br(e_topo)} mm do topo.",
         "Passe cola nas pontas da barra formada pelas tiras e encaixe-a entre as torres (se não entrar, lixe uma ponta), com uma tira atrás da outra, "
         "o lado de trás na primeira linha e o de cima na segunda. Passe a broca pelos furos até entrar nela e ponha os quatro parafusos W1."],
        [u("E", "encosto", 2), u("W1", "parafuso 4,5 × 50", 4), cola, fx3, f_("dois grampos"), lt]))

    S.append('<h3 class="guia-etapa" id="g-prato"><span>etapa 3</span>Prato</h3>'
             '<p>O prato é o bloco que aperta o papel. Ele é colado sobre uma superfície bem plana, como um vidro ou a própria mesa forrada com plástico, '
             'para a cola não grudar nela. As medidas estão na folha 07.</p>')
    S.append(passo(
        10, "Cole as lâminas", "prato · folha 07",
        [figura3d(P, "laminas", "As dez lâminas F de pé, enfiadas no eixo K, sendo encostadas umas nas outras")],
        ["Enfie o eixo K na primeira lâmina F e apoie-a de pé, com a borda de baixo na superfície plana.",
         "Passe cola na face, a 20 mm ou mais do furo, enfie a segunda lâmina no eixo e encoste as duas.",
         "Prenda a segunda na primeira com três parafusos W4, a 20 mm ou mais do furo e das bordas. As cabeças ficam rentes à madeira, porque a lâmina seguinte encosta nelas.",
         "Repita até a décima. A cada lâmina, gire o eixo, para ele não prender, e ponha os parafusos a uns 20 mm dos da lâmina anterior, para um não bater no outro."],
        [u("F", "lâmina do prato", 10), u("K", "eixo do prato", 1), u("W4", "parafuso 4 × 30", 27), cola, fx3],
        nota="O eixo alinha os furos, e a superfície plana, a face de baixo do bloco. Sem cola perto do furo, o eixo não fica preso."))
    S.append(passo(
        11, "Tire o eixo", "prato",
        [figura3d(P, "eixo", "O eixo K sendo puxado para fora do bloco de lâminas")],
        ["Assim que prender a décima lâmina, antes que a cola endureça, puxe o eixo K para fora, girando-o.",
         "Limpe a cola do eixo e da boca do furo com um pano úmido.",
         "Deixe o bloco secar e guarde o eixo para os passos 13 e 20."],
        [u("K", "eixo do prato", 1), f_("pano úmido")],
        nota="Sem pressa: girado a cada lâmina e sem cola perto do furo, o eixo sai fácil. Os parafusos já mantêm as lâminas no lugar."))
    S.append(passo(
        12, "Cole a face e confira os pinos", "prato · folha 07",
        [figura3d(P, "face", "O bloco de lâminas descendo sobre a face G"), esq_pinos_prato(GEO)],
        ["Com o bloco seco, encoste uma régua na face de baixo e lixe a lâmina que ficar saliente.",
         "Deite a face G na superfície plana, passe cola e assente o bloco em cima, com a face de baixo, a mais distante do furo, na cola e as bordas rentes.",
         "Ponha um peso sobre o bloco até a cola secar.",
         "Depois, enfie os pinos L nos furos D1, rentes por fora, e desça o prato entre eles, à frente do encosto E, com o furo virado para as torres. "
         "Se não passar com folga, lime a ponta dos pinos. Tire-os depois."],
        [u("G", "face do prato", 1), u("L", "pinos do pivô", 2), cola, f_("régua"), f_("lixa"), f_("lima"), f_("um peso")],
        nota="O prato trabalha entre as pontas dos pinos, com 1 mm de cada lado; com chapa mais grossa que 18 mm, sai mais largo. Lime os dois pinos por igual, 1 mm de cada vez; mesmo 2 ou 3 mm mais curtos, eles seguram a alavanca.",
        cuidado="Não ponha parafuso na face G: é ela que aperta o papel, e uma cabeça ali marcaria a estampa.",
        confira=f"O bloco pronto mede {br(PA['G']['size'][0])} × {br(larg_prato)} mm e {br(PA['F']['size'][1] + 18)} mm de altura."))

    S.append('<h3 class="guia-etapa" id="g-alavanca"><span>etapa 4</span>Alavanca</h3>'
             '<p>A alavanca tem dois braços, cada um feito de duas camadas coladas, ligados pela travessa e pela empunhadura. As medidas estão na folha 08.</p>')
    S.append(passo(
        13, "Cole os braços em pares", "alavanca · folha 08",
        [figura3d(P, "bracos", "As quatro camadas H formando dois braços, lado a lado, com o eixo K atravessando os dois e um pino L em cada um")],
        ["Passe cola numa camada H, a 20 mm ou mais dos furos, e encoste outra sobre ela. Faça o mesmo com as outras duas.",
         "Ponha os dois braços de pé, lado a lado, a cerca de 150 mm um do outro. Alinhe as camadas com o aço: passe o eixo K pelo furo H2 dos dois braços e enfie um pino L no furo H1 de cada um.",
         f"Prenda cada braço com seis parafusos W4, todos pela mesma face, espalhados pelo comprimento, com as cabeças rentes. Fique longe dos furos e deixe sem parafuso o lugar da travessa, de {br(tr0)} a {br(tr1)} mm da ponta de trás, e os últimos {br(j_livre)} mm da frente, onde entram os parafusos da empunhadura.",
         "Antes que a cola endureça, tire o eixo e os pinos, girando-os, e limpe-os."],
        [u("H", "braço (camada)", 4), u("K", "eixo do prato", 1), u("L", "pinos do pivô", 2), u("W4", "parafuso 4 × 30", 12), cola, fx3, lt],
        nota="Cada braço fica com 36 mm de espessura. O aço nos furos garante que as duas camadas de cada braço fiquem com os furos em linha, e sem cola perto deles o aço não fica preso."))
    S.append(passo(
        14, "Prenda a travessa", "alavanca · folha 08",
        [figura3d(P, "travessa", "A travessa I descendo entre os dois braços, com dois parafusos W2 de cada lado")],
        [f"Meça o prato pronto no sentido do furo, isto é, a soma das dez lâminas (cerca de {br(larg_prato)} mm), e some 2 mm. Esse é o comprimento que a travessa I deve ter.",
         "Meça a travessa. Com essa medida ou até 2 mm a mais, ela está boa. Se for mais curta, peça à loja outra na medida certa; se for mais comprida que isso, lixe as pontas.",
         f"Cole a travessa de pé entre os braços, rente a eles em cima e embaixo, com o meio dela a {br(i_meio)} mm do centro do furo H1. As cabeças dos parafusos W4 ficam viradas para fora; vire um braço, se preciso.",
         f"Prenda com um parafuso W2 de cada lado, por fora dos braços, a {br(i_px)} mm da ponta de trás e a {br(i_pz)} mm da borda de baixo. Ele entra no meio da espessura da travessa.",
         "Meça o vão entre os braços na ponta dos furos: tem de ser igual ao comprimento da travessa. "
         f"Se for menor, aproxime as pontas da frente dos braços; se for maior, afaste-as. Depois, sem tirar os braços do lugar, ponha o segundo parafuso de cada lado, a {br(i_pz)} mm da borda de cima, e meça outra vez."],
        [u("I", "travessa da alavanca", 1), u("W2", "parafuso 5 × 70", 4), cola, fx3, lt, f_("lixa")],
        nota="Com 1 mm de folga de cada lado, o prato sobe e desce entre os braços sem raspar."))
    S.append(passo(
        15, "Prenda a empunhadura", "alavanca · folha 08",
        [figura3d(P, "empunhadura", "As duas tiras J descendo sobre a ponta da frente dos braços, com quatro parafusos W2")],
        ["Cole as duas tiras J uma sobre a outra, sem esperar a cola secar.",
         f"Assente-as atravessadas sobre a ponta da frente dos braços, sobrando o mesmo dos dois lados, com a borda a {br(j_ponta)} mm da ponta dos braços. "
         f"O meio da empunhadura fica a {br(j_meio)} mm do centro do furo H1.",
         "Confira de novo o vão entre os braços na ponta dos furos. Depois cole e prenda com quatro parafusos W2, de cima para baixo, um no meio de cada camada dos braços, nas posições da folha 08.",
         "Lixe as quinas da empunhadura até ficarem arredondadas."],
        [u("J", "empunhadura", 2), u("W2", "parafuso 5 × 70", 4), cola, fx3, f_("lixa"), lt],
        nota=f"Os {br(j_meio)} mm das mãos ao pivô, divididos pelos {br(h2 - h1)} mm do pivô ao eixo do prato, dão a relação de 20 para 1."))

    S.append('<h3 class="guia-etapa" id="g-bandeja"><span>etapa 5</span>Bandeja</h3>'
             '<p>A bandeja leva a matriz, o papel e o feltro para baixo do prato. As tiras coladas nela põem a matriz e o papel sempre no mesmo lugar. '
             'As medidas das tiras estão também na folha 09.</p>')
    S.append(passo(
        16, "Cole as tiras de registro", "bandeja · folha 09",
        [figura3d(P, "bandeja", "As quatro tiras S descendo sobre a bandeja P"), fig_band],
        [f"Escolha uma das bordas de {br(PA['P']['size'][1])} mm da bandeja P para ficar no fundo, encostada no batente. Marque também a borda que fica à esquerda de quem opera.",
         f"Cole as duas tiras do papel rentes a essas bordas: a de {TIRA['pf']} mm no fundo e a de {TIRA['pl']} mm do lado esquerdo, encostada na primeira.",
         f"Cole as duas tiras da matriz em L, com o esquadro: a de {TIRA['mf']} mm fica a {br(d_fundo)} mm da borda do fundo, com a ponta a {br(d_lado)} mm da borda esquerda; a de {TIRA['ml']} mm encosta nela, também a {br(d_lado)} mm da borda esquerda. Meça da borda da bandeja até o lado mais próximo da tira."],
        [u("P", "bandeja", 1), u("S", "tira de registro", 4), cola, f_("esquadro"), lt],
        nota="Nessas posições, a matriz A5 e o papel A4 ficam centrados um no outro e debaixo do prato. "
             "Os calços Q e o feltro R não são colados; a <a href=\"#p08\">P-08</a> explica como usá-los."))

    S.append('<h3 class="guia-etapa" id="g-final"><span>etapa 6</span>Montagem final</h3>'
             '<p>Com as partes prontas e a cola seca, falta juntá-las com o aço. Nada é colado nesta etapa.</p>')
    S.append(passo(
        17, "Apoie o prato no berço", "montagem",
        [figura3d(P, "apoio", "Uma sobra de compensado de 18 mm e o calço de 18 mm sobre o tampo, entre as torres, e o prato descendo sobre eles")],
        [f"Ponha sobre o tampo, entre as torres, uma sobra de compensado de 18 mm que não passe de {br(PA['G']['size'][0])} × {br(larg_prato)} mm e, em cima dela, o calço Q de 18 mm.",
         "Apoie o prato em cima, à frente do encosto E, com a face G para baixo e o furo virado para as torres.",
         "Olhe pelo furo D2 da torre direita e empurre o prato para a frente ou para trás até ver o furo dele inteiro. Se ele ficar baixo, ponha papelão debaixo do calço Q; se ficar alto, troque a sobra por folhas de papelão que somem um pouco menos que ela."],
        [u("Q", "calço de 18 mm", 1), u("F+G", "prato", 1), f_("sobra de compensado de 18 mm")],
        nota=f"A sobra e o calço somam {br(vao)} mm, a altura que alinha o furo do prato com os furos das torres."))
    S.append(passo(
        18, "Desça a alavanca", "montagem",
        [figura3d(P, "alavanca", "Vista de trás da prensa: a pilha de apoio sobre o tampo, à frente do prato, e a alavanca montada descendo entre as torres", "vista de trás, em diagonal")],
        [f"Monte sobre o tampo uma pilha de livros ou revistas com {br(pilha)} mm de altura e 220 mm ou mais de largura, de um braço ao outro, do prato até a borda da frente do tampo.",
         "Segure a alavanca pelos braços, com a empunhadura por cima e os furos virados para as torres.",
         "Desça-a com um braço de cada lado do prato, até os braços se apoiarem na pilha."],
        [u("H+I+J", "alavanca", 1), f_("livros, revistas ou sobras de madeira"), f_("trena")],
        nota="A pilha segura a alavanca até o passo 21. Ela vai até a borda porque o peso da alavanca cai perto dali.",
        confira="Os furos H1 dos braços ficam de frente para os furos D1 das torres. Se não ficarem, acerte a altura da pilha, folha a folha, ou deslize a alavanca sobre ela."))
    S.append(passo(
        19, "Ponha os pinos e as arruelas", "montagem",
        [figura3d(P, "pinos", "Vista de trás da prensa: as arruelas M descendo entre a torre e o braço e o pino L entrando por fora da torre", "vista de trás, em diagonal")],
        [f"Empurre a alavanca para um lado, até o braço encostar na torre, e veja se as quatro arruelas M, juntas, entram sem forçar no espaço de cerca de {br(folga_lat)} mm "
         "que fica do outro lado. Se couberem, vão duas em cada pino; se não, ou na dúvida, uma só em cada pino.",
         "Passe uma linha pelo furo das arruelas de um pino e desça-as por esse espaço, penduradas nela, até ficarem alinhadas com o furo D1. "
         "Enfie a ponta de um pino L por fora da torre, por dentro delas, solte uma ponta da linha, puxe-a pela outra e empurre o pino para dentro do braço, até ficar rente à torre.",
         "Puxe a alavanca de volta até encostar nas arruelas e faça o mesmo do outro lado, com as outras arruelas e o outro pino."],
        [u("L", "pinos do pivô", 2), u("M", "arruela lisa", 4), f_("linha de costura")],
        nota="As arruelas mantêm a alavanca centrada entre as torres. O número tem de ser igual dos dois lados; com uma só em cada pino sobra uma folga para os lados, que não atrapalha. Se nem uma couber, monte sem arruelas. A linha, fina, sai pela folga entre a arruela e o pino."))
    S.append(passo(
        20, "Enfie o eixo do prato", "montagem",
        [figura3d(P, "eixok", "Vista de trás da prensa: o eixo K entrando pelo furo D2 da torre direita", "vista de trás, em diagonal")],
        ["Com a alavanca ainda apoiada na pilha, olhe pelo furo D2 da torre direita. "
         "Os furos H2 dos braços e o furo do prato têm de aparecer em linha; se o do prato não aparecer, acerte a posição dele como no passo 17.",
         "Enfie o eixo K pelo furo D2, girando-o, até atravessar o braço direito, o prato e o braço esquerdo.",
         "Empurre com a haste da chave de fenda ou um lápis, por dentro do furo, até o eixo parar na outra torre. A ponta dele fica cerca de 25 mm para dentro da face de fora da torre."],
        [u("K", "eixo do prato", 1), f_("chave de fenda")],
        nota=f"O eixo é {br(k_folga)} mm mais curto que a distância entre as torres e fica solto entre elas. Depois de entrar, só sai de novo pelo furo D2, que a trava do passo seguinte cobre. Se ele não passar do D2 para o braço, acerte a altura da pilha; se ainda faltar, alargue o D2 com uma lixa enrolada num lápis."))
    S.append(passo(
        21, "Parafuse as travas", "montagem · folha 06",
        [figura3d(P, "travas", "Vista de trás da prensa: a arruela larga N e o parafuso W3 na torre direita, entre os furos D1 e D2", "vista de trás, em diagonal")],
        [f"Na torre direita, marque o ponto no meio entre os furos D1 e D2. Na torre esquerda, marque {br(n_baixo)} mm abaixo do centro do pino.",
         "Faça um furo-guia de 3 mm em cada marca, com 12 mm de fundo no máximo; uma fita colada na broca marca essa medida. A broca não pode atravessar a torre.",
         "Parafuse uma arruela larga N em cada furo, com um parafuso W3, até ela encostar na torre. A cabeça dele, do tipo panela, é saliente e fica por cima da arruela, sem escarear."],
        [u("N", "arruela larga", 2), u("W3", "parafuso 4,5 × 16", 2), f_("furadeira, broca de 3 mm e chave de fenda"), lt],
        nota="À direita, a arruela cobre parte da ponta do pino e parte do furo D2; à esquerda, parte da ponta do pino. É o bastante para o pino e o eixo não saírem. "
             "O parafuso W3 é curto para não atravessar a torre e raspar no braço."))
    S.append(passo(
        22, "Teste o movimento", "montagem",
        [figura3d(P, "teste", "A prensa pronta, com a alavanca aberta e apoiada no encosto E, e o arco que a empunhadura percorre")],
        [f"Abra a alavanca devagar até o encosto E, a {br(th_open, 0)}°. O prato sobe pendurado no eixo. Ela tem de ficar aberta sozinha; se não ficar, feche-a e lixe aos poucos a quina do encosto onde os braços batem.",
         "Com ela aberta, tire os livros, o calço Q e a sobra e encoste a bandeja P no batente.",
         f"Feche devagar até os braços se apoiarem nas longarinas, um pouco abaixo da horizontal.",
         "Repita olhando o prato: ele tem de subir e descer sem raspar nos braços. Se raspar, feche a alavanca, empurre o prato para o outro lado e passe uma tira de lixa no vão que se abre, com o lado áspero virado para o prato, até ele correr livre."],
        [u("P", "bandeja", 1), f_("lixa")],
        cuidado="Solta no meio do caminho, a alavanca cai e o prato desce com força. Só ponha as mãos debaixo do prato com a alavanca apoiada no encosto.",
        nota="O prato corre de um lado para o outro, junto com o eixo, dentro da folga de 2 mm entre os braços. Antes de apertar com força, faça o primeiro teste da <a href=\"#p11\">P-11</a>."))
    # o título de cada etapa fica preso ao texto que o segue e, da etapa 2 em diante, ao primeiro passo dela
    out, n_passos, i = [], 0, 0
    while i < len(S):
        if S[i].startswith('<h3 class="guia-etapa"'):
            cab = f'<div class="guia-cab">{S[i]}</div>'
            if 'id="g-prep"' in S[i]:
                out.append(cab)
            else:
                out.append(f'<div class="guia-ini">{cab}{S[i + 1]}</div>')
                n_passos += 1
                i += 1
        else:
            out.append(S[i])
            n_passos += 1
        i += 1
    return "".join(out), n_passos


LEGENDA = (
    '<ul class="guia-leg">'
    '<li><svg viewBox="0 0 40 24" aria-hidden="true"><rect x="1" y="1" width="38" height="22" fill="#ead7b4" stroke="#111"/></svg>peça que entra no passo</li>'
    '<li><svg viewBox="0 0 40 24" aria-hidden="true"><rect x="1" y="1" width="38" height="22" fill="#d6d0c6" stroke="#111"/></svg>o que já está montado</li>'
    '<li><svg viewBox="0 0 40 24" aria-hidden="true"><line x1="2" y1="12" x2="26" y2="12" stroke="currentColor" stroke-width="3"/><polygon points="38,12 24,5 24,19" fill="currentColor"/></svg>para onde a peça vai</li>'
    f'<li><svg viewBox="0 0 40 24" aria-hidden="true"><circle cx="20" cy="12" r="10.5" fill="#fff" stroke="#111" stroke-width="1.6"/><text x="20" y="16.5" text-anchor="middle" font-family="{MONO}" font-weight="700" font-size="12" fill="#111">A</text></svg>letra da peça</li>'
    '</ul>')

GUIA_CSS = r"""
.guia-leg{display:flex;flex-wrap:wrap;gap:.4rem 1.5rem;list-style:none;max-width:none;margin:1.25rem 0;padding:.75rem 0;border-top:1px solid var(--line);border-bottom:1px solid var(--line);font:400 .75rem/1.5 var(--mono);color:var(--muted)}
.guia-leg li{display:flex;align-items:center;gap:.5rem;margin:0}.guia-leg svg{width:2.25rem;height:1.35rem;color:var(--fg)}
.guia-etapa{margin:3.5rem 0 .5rem;padding-top:1rem;border-top:1px solid var(--fg)}
.guia-etapa span{display:block;font:400 .75rem/1.6 var(--mono);color:var(--muted)}
.passo{margin:2.5rem 0 3rem}
.passo-h{display:flex;align-items:baseline;gap:.75rem;padding-top:.75rem;border-top:1px solid var(--line)}
.passo-n{padding-left:.1rem;font:700 1.75rem/1 var(--mono);font-variant-numeric:tabular-nums}
.passo-h h4{margin:0;font:700 1rem/1.3 var(--mono)}
.passo-e{margin-left:auto;font:400 .75rem/1.5 var(--mono);color:var(--muted);text-align:right}
.passo-img{position:relative;margin:.75rem 0 0;border:1px solid var(--line);background:#e7e0d6}
.passo-img img{display:block;width:100%;height:auto}
.passo-ov{position:absolute;inset:0;width:100%;height:100%}
.passo-img.esq{background:var(--bg)}.esq svg{display:block;width:100%;height:auto}
.esq text{font:400 26px var(--mono);fill:var(--fg)}.esq text.b{font-weight:700;font-size:28px}.esq text.m{fill:var(--muted);font-size:24px}
.esq .pc{fill:var(--shade);stroke:var(--fg);stroke-width:2}.esq .pc2{fill:var(--bg);stroke:var(--muted);stroke-width:1.5}
.esq .cola{fill:var(--bg)}.esq .fel{fill:var(--bg);stroke-dasharray:3 4}
.esq .fu{fill:var(--bg);stroke:var(--fg);stroke-width:2}.esq .aco{fill:var(--line);stroke:var(--fg);stroke-width:2;stroke-linejoin:round}
.esq .ct{stroke:var(--fg);stroke-width:1.5;fill:none}.esq .ch{stroke:var(--muted);stroke-width:1;fill:none}
.esq .ax{stroke:var(--muted);stroke-width:1;stroke-dasharray:9 3 2 3;fill:none}
.esq .tr{stroke:var(--muted);stroke-width:1.5;stroke-dasharray:9 6;fill:none}
.esq .corte{stroke:var(--fg);stroke-width:3;stroke-dasharray:7 5}.esq .sobra{stroke-dasharray:6 5}
.esq .tira{fill:var(--muted);stroke:var(--fg);stroke-width:1.5}.esq .pf{fill:var(--fg)}
.esq .st{stroke:var(--fg);stroke-width:4}.esq .sp{fill:var(--fg)}
.passo-t{display:grid;grid-template-columns:minmax(0,1fr) 12.5rem;gap:0 1.5rem;margin-top:.9rem}
.passo-a{margin:0;padding-left:1.9rem;max-width:none}.passo-a li::marker{font:700 .8125rem var(--mono)}
.passo-p,.passo-c{max-width:none;margin:.75rem 0 0;font:400 .9375rem/1.55 var(--sans)}
.passo-p{color:var(--muted)}
.passo-c{padding-left:1rem;border-left:.25rem solid var(--line)}
.passo-u{list-style:none;margin:0;padding:.1rem 0 0 1rem;max-width:none;border-left:1px solid var(--line);font:400 .75rem/1.5 var(--mono);color:var(--muted)}
.passo-u::before{content:"neste passo";display:block;margin-bottom:.4rem}
.passo-u li{display:grid;grid-template-columns:minmax(2.1rem,max-content) 2rem minmax(0,1fr);column-gap:.25rem;margin:0 0 .35rem}.passo-u b,.passo-u span{color:var(--fg)}
.passo-u i::before{content:"·";font-style:normal}
@media(max-width:639px){.passo{margin-left:calc(-1 * var(--gutter))}.passo-t{grid-template-columns:1fr}.passo-u{margin-top:.9rem;padding:.6rem 0 0;border-left:0;border-top:1px solid var(--line)}
 .passo-img.esq{overflow-x:auto}.passo-img.esq svg{min-width:640px}}
@media print{.passo{break-inside:avoid;margin:0 0 6mm}.guia-etapa{break-after:avoid;margin-top:5mm}.guia-etapa+p{break-after:avoid}
 .passo-t{grid-template-columns:minmax(0,1fr) 46mm;gap:0 5mm}.passo-p,.passo-c{font-size:9pt}.passo-u{font-size:7.5pt}}
"""
