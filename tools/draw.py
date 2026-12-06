"""Mini biblioteca de desenho técnico em SVG (unidades = mm de papel).

Convenções (ABNT NBR 8403 / ISO 128):
  k  contínua larga 0,5   arestas visíveis
  n  contínua estreita 0,25  cotas, linhas auxiliares, chamadas
  h  tracejada estreita 0,25  arestas não visíveis
  c  traço-ponto estreita 0,25  linhas de centro / eixos de simetria
  p  traço-dois-pontos estreita 0,25  peças adjacentes / posições extremas
Cotagem (ABNT NBR 10126 / ISO 129-1): setas cheias, linha auxiliar com 1 mm de
afastamento e 2 mm além da linha de cota, número acima da linha de cota e legível
de baixo ou da direita.
Caligrafia (ABNT NBR 8402 / ISO 3098): h = altura das maiúsculas.
"""
import math
from html import escape

CAP = 0.716  # altura das maiúsculas / corpo da fonte (Arial)
CENTER_PAT = (6.0, 1.0, 0.5, 1.0)
PHANTOM_PAT = (6.0, 1.0, 0.5, 1.0, 0.5, 1.0)
HIDDEN_PAT = (2.5, 1.0)
ARROW_L = 2.6
ARROW_W = 0.55  # meia largura


AVISOS = []   # textos que não cabem na célula/campo (lidos por tools/auditoria.py)


def cabe(s, h, w, onde):
    """registra aviso se o texto s, na altura h, não cabe na largura w (mm)."""
    if text_w(s, h) > w:
        AVISOS.append(f"{onde}: '{s}' ({text_w(s, h):.1f} mm) não cabe em {w:.1f} mm")


def quebra(s, h, w):
    """quebra o texto em linhas que caibam na largura w (mm) na altura h."""
    out, cur = [], ""
    for p in s.split(" "):
        t = (cur + " " + p).strip()
        if cur and text_w(t, h) > w:
            out.append(cur)
            cur = p
        else:
            cur = t
    if cur:
        out.append(cur)
    return out


def fmt(v):
    s = f"{v:.3f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def fs(h):
    """corpo da fonte para altura de maiúscula h."""
    return h / CAP


def text_w(s, h):
    """largura aproximada do texto (Arial) para altura de maiúscula h."""
    w = 0.0
    for ch in s:
        if ch in "1iIl.,:;|!'":
            w += 0.30
        elif ch in " ":
            w += 0.28
        elif ch in "MWmw":
            w += 0.85
        elif ch.isupper() or ch in "ØÇ×":
            w += 0.68
        else:
            w += 0.56
    return w * fs(h)


class Sheet:
    _count = 0          # ids únicos entre folhas (todas as folhas vão para o mesmo HTML)

    def __init__(self, w=210.0, h=297.0):
        self.w, self.h = w, h
        self.el = []
        self.defs = []
        self._id = 0
        Sheet._count += 1
        self._sid = Sheet._count

    # ---------- primitivas ----------
    def uid(self, p="d"):
        self._id += 1
        return f"{p}{self._sid}x{self._id}"

    def raw(self, s):
        self.el.append(s)

    def line(self, x1, y1, x2, y2, c="n", extra=""):
        self.el.append(
            f'<line class="dt-{c}" x1="{fmt(x1)}" y1="{fmt(y1)}" x2="{fmt(x2)}" y2="{fmt(y2)}"{extra}/>'
        )

    def pline(self, pts, c="n", close=False, fill=None, extra=""):
        d = " ".join(f"{fmt(x)},{fmt(y)}" for x, y in pts)
        tag = "polygon" if close else "polyline"
        f = f' fill="{fill or "none"}"'
        self.el.append(f'<{tag} class="dt-{c}" points="{d}"{f}{extra}/>')

    def rect(self, x, y, w, h, c="k", fill=None, extra=""):
        if w < 0:
            x, w = x + w, -w
        if h < 0:
            y, h = y + h, -h
        f = f' fill="{fill or "none"}"'
        self.el.append(
            f'<rect class="dt-{c}" x="{fmt(x)}" y="{fmt(y)}" width="{fmt(w)}" height="{fmt(h)}"{f}{extra}/>'
        )

    def circle(self, cx, cy, r, c="k", fill=None, extra=""):
        f = f' fill="{fill or "none"}"'
        self.el.append(f'<circle class="dt-{c}" cx="{fmt(cx)}" cy="{fmt(cy)}" r="{fmt(r)}"{f}{extra}/>')

    def path(self, d, c="k", fill=None, extra=""):
        f = f' fill="{fill or "none"}"'
        self.el.append(f'<path class="dt-{c}" d="{d}"{f}{extra}/>')

    def text(self, x, y, s, h=2.5, anchor="start", rot=0, bold=False, halo=True, cls=None, italic=False):
        attrs = [f'x="{fmt(x)}"', f'y="{fmt(y)}"', f'font-size="{fmt(fs(h))}"']
        if anchor != "start":
            attrs.append(f'text-anchor="{anchor}"')
        if rot:
            attrs.append(f'transform="rotate({fmt(rot)} {fmt(x)} {fmt(y)})"')
        if bold:
            attrs.append('font-weight="700"')
        if italic:
            attrs.append('font-style="italic"')
        c = cls or ("dt-t" if halo else "dt-tn")
        self.el.append(f'<text class="{c}" {" ".join(attrs)}>{escape(s)}</text>')

    # ---------- linhas com padrão alinhado ----------
    def patterned(self, x1, y1, x2, y2, c, pat, center=None):
        """linha tracejada com o padrão ajustado para cruzar um traço longo em `center`
        (distância a partir de (x1,y1)); sem center, começa com traço longo."""
        L = math.hypot(x2 - x1, y2 - y1)
        per = sum(pat)
        if center is None:
            off = 0.0
        else:
            # traço longo centrado em `center`
            off = (pat[0] / 2.0 - center) % per
        self.line(x1, y1, x2, y2, c, extra=f' stroke-dashoffset="{fmt(off)}"')

    def cl(self, x1, y1, x2, y2, center=None):
        L = math.hypot(x2 - x1, y2 - y1)
        if L <= CENTER_PAT[0] + 0.01:
            self.line(x1, y1, x2, y2, "n")  # curta: contínua estreita (ISO 128-20)
        else:
            if center is None:
                center = L / 2.0
            self.patterned(x1, y1, x2, y2, "c", CENTER_PAT, center)

    def phantom_line(self, x1, y1, x2, y2):
        self.line(x1, y1, x2, y2, "p")

    def centermark(self, cx, cy, r, ext=2.0, h=True, v=True, rot=0.0):
        e = r + ext
        ca, sa = math.cos(math.radians(rot)), math.sin(math.radians(rot))
        if h:
            self.cl(cx - e * ca, cy - e * sa, cx + e * ca, cy + e * sa)
        if v:
            self.cl(cx + e * sa, cy - e * ca, cx - e * sa, cy + e * ca)

    def hole(self, cx, cy, r, c="k", cm=True, ext=2.0, fill="#fff"):
        self.circle(cx, cy, r, c, fill=fill)
        if cm:
            self.centermark(cx, cy, r, ext)

    def hexagon(self, cx, cy, af, c="k", fill="#fff", rot=0.0):
        R = af / math.sqrt(3)
        pts = [(cx + R * math.cos(math.radians(rot + 60 * i)), cy + R * math.sin(math.radians(rot + 60 * i))) for i in range(6)]
        self.pline(pts, c, close=True, fill=fill)

    # ---------- setas ----------
    def arrow(self, x, y, ang):
        """seta cheia com ponta em (x,y) apontando para o ângulo ang (rad)."""
        bx, by = x - ARROW_L * math.cos(ang), y - ARROW_L * math.sin(ang)
        px, py = -math.sin(ang) * ARROW_W, math.cos(ang) * ARROW_W
        self.pline([(x, y), (bx + px, by + py), (bx - px, by - py)], "a", close=True, fill="#000")

    def dot(self, x, y, r=0.5):
        self.circle(x, y, r, "a", fill="#000")

    # ---------- cotas ----------
    def dim_h(self, x1, y1, x2, y2, yd, txt, h=2.5, gap=1.0, over=2.0, tx=None, side=None):
        """cota horizontal entre (x1,y1) e (x2,y2) com linha de cota em yd."""
        for (x, y) in ((x1, y1), (x2, y2)):
            if abs(yd - y) > gap + 0.01:
                d = 1 if yd > y else -1
                self.line(x, y + d * gap, x, yd + d * over, "n")
        if x2 < x1:
            x1, x2 = x2, x1
        span = x2 - x1
        tw = text_w(txt, h)
        if span >= 2 * ARROW_L + 1.5:
            self.line(x1, yd, x2, yd, "n")
            self.arrow(x1, yd, math.pi)
            self.arrow(x2, yd, 0)
            cx = (x1 + x2) / 2 if tx is None else tx
            self.text(cx, yd - 0.9, txt, h, "middle")
        else:  # setas por fora
            self.line(x1 - ARROW_L - 3, yd, x2 + ARROW_L + 3, yd, "n")
            self.arrow(x1, yd, 0)
            self.arrow(x2, yd, math.pi)
            if side == "left":
                self.text(x1 - ARROW_L - 3.5, yd - 0.9, txt, h, "end")
            elif side == "right":
                self.text(x2 + ARROW_L + 3.5, yd - 0.9, txt, h, "start")
            else:
                cx = (x1 + x2) / 2 if tx is None else tx
                self.text(cx, yd - 0.9, txt, h, "middle")

    def dim_v(self, x1, y1, x2, y2, xd, txt, h=2.5, gap=1.0, over=2.0, ty=None, side=None):
        """cota vertical entre (x1,y1) e (x2,y2) com linha de cota em xd; texto à esquerda, girado."""
        for (x, y) in ((x1, y1), (x2, y2)):
            if abs(xd - x) > gap + 0.01:
                d = 1 if xd > x else -1
                self.line(x + d * gap, y, xd + d * over, y, "n")
        if y2 < y1:
            y1, y2 = y2, y1
        span = y2 - y1
        if span >= 2 * ARROW_L + 1.5:
            self.line(xd, y1, xd, y2, "n")
            self.arrow(xd, y1, -math.pi / 2)
            self.arrow(xd, y2, math.pi / 2)
            cy = (y1 + y2) / 2 if ty is None else ty
            self.text(xd - 0.9, cy, txt, h, "middle", rot=-90)
        else:
            self.line(xd, y1 - ARROW_L - 3, xd, y2 + ARROW_L + 3, "n")
            self.arrow(xd, y1, math.pi / 2)
            self.arrow(xd, y2, -math.pi / 2)
            if side == "right_h":
                self.text(xd + 1.5, (y1 + y2) / 2 + h / 2, txt, h, "start")
            elif side == "up":
                self.text(xd - 0.9, y1 - ARROW_L - 3.5, txt, h, "start", rot=-90)
            elif side == "down":
                self.text(xd - 0.9, y2 + ARROW_L + 3.5, txt, h, "end", rot=-90)
            else:
                cy = (y1 + y2) / 2 if ty is None else ty
                self.text(xd - 0.9, cy, txt, h, "middle", rot=-90)

    def run_h(self, xo, yo, feats, yd, h=2.5, gap=1.0, over=2.0, origin_label="0"):
        """cotagem aditiva (em paralelo simplificada) horizontal.
        origem (xo, yo); feats = [(x, y_feature, label, gap_override)]; linha de cota em yd.
        números girados, junto às setas, do lado de fora (afastando-se da peça)."""
        up = yd < yo
        d = -1 if up else 1

        def ext(x, y, g):
            if abs(yd - y) > g + 0.01:
                self.line(x, y + d * g, x, yd + d * over, "n")

        ext(xo, yo, gap)
        xs = [xo]
        for f in feats:
            x, y, lab = f[0], f[1], f[2]
            g = f[3] if len(f) > 3 else gap
            ext(x, y, g)
            xs.append(x)
        xmax = max(xs)
        xmin = min(xs)
        self.line(xmin, yd, xmax, yd, "n")
        self.circle(xo, yd, 0.9, "n", fill="#fff")
        for f in feats:
            x = f[0]
            self.arrow(x, yd, 0 if x > xo else math.pi)
        allf = [(xo, origin_label)] + [(f[0], f[2]) for f in feats]
        for x, lab in allf:
            if up:
                self.text(x - 0.8, yd - 1.6, lab, h, "start", rot=-90)
            else:
                self.text(x - 0.8, yd + 1.6, lab, h, "end", rot=-90)

    def run_v(self, xo, yo, feats, xd, h=2.5, gap=1.0, over=2.0, origin_label="0"):
        """cotagem aditiva vertical. feats = [(x_feature, y, label, gap)]; linha em xd.
        números horizontais, acima da linha auxiliar, do lado de fora."""
        left = xd < xo
        d = -1 if left else 1

        def ext(x, y, g):
            if abs(xd - x) > g + 0.01:
                self.line(x + d * g, y, xd + d * over, y, "n")

        ext(xo, yo, gap)
        ys = [yo]
        for f in feats:
            x, y, lab = f[0], f[1], f[2]
            g = f[3] if len(f) > 3 else gap
            ext(x, y, g)
            ys.append(y)
        self.line(xd, min(ys), xd, max(ys), "n")
        self.circle(xd, yo, 0.9, "n", fill="#fff")
        for f in feats:
            y = f[1]
            self.arrow(xd, y, math.pi / 2 if y > yo else -math.pi / 2)
        # 5º elemento opcional "abaixo": número sob a linha auxiliar (cotas muito próximas)
        allf = [(yo, origin_label, None)] + [(f[1], f[2], f[4] if len(f) > 4 else None) for f in feats]
        for y, lab, pos in allf:
            yt = y + 0.8 + h if pos == "abaixo" else y - 0.8
            if left:
                self.text(xd - 1.6, yt, lab, h, "end")
            else:
                self.text(xd + 1.6, yt, lab, h, "start")

    def leader(self, pts, lines, h=2.5, end="arrow", shoulder=3.0, align=None, gap=0.8):
        """linha de chamada. pts = [(ponta), ..., (joelho)]; adiciona patamar horizontal e texto.
        end: 'arrow' (sobre contorno), 'dot' (dentro da peça), None."""
        (x0, y0), (x1, y1) = pts[0], pts[1]
        if end == "arrow":
            ang = math.atan2(y0 - y1, x0 - x1)
            self.arrow(x0, y0, ang)
        elif end == "dot":
            self.dot(x0, y0, 0.45)
        kx, ky = pts[-1]
        if align is None:
            align = "right" if kx >= pts[-2][0] else "left"
        sx = kx + shoulder if align == "right" else kx - shoulder
        self.pline(list(pts) + [(sx, ky)], "n")
        if isinstance(lines, str):
            lines = [lines]
        lh = h * 1.6
        anchor = "start" if align == "right" else "end"
        tx = sx + (0.8 if align == "right" else -0.8)
        livre = (FRAME["x1"] - 1.0 - tx) if align == "right" else (tx - FRAME["x0"] - 1.0)
        if max(text_w(t, h) for t in lines) > livre:      # não cabe até a margem: requebra o texto todo
            lines = quebra(" ".join(lines), h, livre)
        # primeira linha centrada verticalmente no patamar
        n = len(lines)
        y_first = ky + h / 2 - (n - 1) * lh / 2
        for i, s in enumerate(lines):
            self.text(tx, y_first + i * lh, s, h, anchor)

    def balloon(self, bx, by, label, tx, ty, r=3.6, h=3.5, end="dot"):
        ang = math.atan2(ty - by, tx - bx)
        sx, sy = bx + r * math.cos(ang), by + r * math.sin(ang)
        self.line(sx, sy, tx, ty, "n")
        if end == "dot":
            self.dot(tx, ty, 0.5)
        elif end == "arrow":
            self.arrow(tx, ty, ang)
        self.circle(bx, by, r, "n", fill="#fff")
        self.text(bx, by + h / 2, label, h, "middle", halo=False)

    def grain(self, x1, y1, x2, y2, label="FIBRA", h=2.5):
        """seta dupla indicando a direção da fibra da madeira."""
        self.line(x1, y1, x2, y2, "n")
        ang = math.atan2(y2 - y1, x2 - x1)
        self.arrow(x2, y2, ang)
        self.arrow(x1, y1, ang + math.pi)
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        deg = math.degrees(ang)
        if 90 < deg <= 270 or -270 <= deg < -90:
            deg += 180
        if abs(abs(deg) - 90) < 1:
            deg = -90
        # rótulo ao lado da seta, do lado para onde apontam as letras: a linha nunca corta o texto
        self.text(mx + 0.9 * math.sin(math.radians(deg)), my - 0.9 * math.cos(math.radians(deg)), label, h, "middle", rot=deg)

    def hatch_rect(self, x, y, w, h, step=1.5, ang=45):
        cid = self.uid("cp")
        self.defs.append(
            f'<clipPath id="{cid}"><rect x="{fmt(x)}" y="{fmt(y)}" width="{fmt(w)}" height="{fmt(h)}"/></clipPath>'
        )
        lines = []
        L = w + h
        k = -L
        while k < L * 2:
            x1 = x + k
            if ang == 135:
                lines.append(f'<line x1="{fmt(x1)}" y1="{fmt(y)}" x2="{fmt(x1 + h)}" y2="{fmt(y + h)}"/>')
            else:
                lines.append(f'<line x1="{fmt(x1)}" y1="{fmt(y + h)}" x2="{fmt(x1 + h)}" y2="{fmt(y)}"/>')
            k += step
        self.el.append(f'<g class="dt-n" clip-path="url(#{cid})">{"".join(lines)}</g>')

    def clip_begin(self, shape):
        cid = self.uid("cp")
        self.defs.append(f'<clipPath id="{cid}">{shape}</clipPath>')
        self.el.append(f'<g clip-path="url(#{cid})">')

    def clip_end(self):
        self.el.append("</g>")

    # ---------- folha ----------
    def projection_symbol(self, cx, cy, h=3.5):
        """símbolo do 1º diedro (ISO 5456-2 / NBR 10067): tronco de cone à esquerda,
        vista de topo (círculos) à direita."""
        d2 = 2 * h  # diâmetro maior
        d1 = h  # menor
        L = 2 * h
        g = 1.5 * h
        x0 = cx - (L + g + d2) / 2
        # tronco de cone: lado estreito à esquerda
        self.pline(
            [(x0, cy - d1 / 2), (x0 + L, cy - d2 / 2), (x0 + L, cy + d2 / 2), (x0, cy + d1 / 2)],
            "k3",
            close=True,
        )
        ccx = x0 + L + g + d2 / 2
        self.circle(ccx, cy, d2 / 2, "k3")
        self.circle(ccx, cy, d1 / 2, "k3")
        self.patterned(x0 - 1.5, cy, ccx + d2 / 2 + 1.5, cy, "c", CENTER_PAT, center=(L / 2 + 1.5))
        self.line(ccx, cy - d2 / 2 - 1.5, ccx, cy + d2 / 2 + 1.5, "n")

    def svg(self, label):
        body = "\n".join(self.el)
        defs = f"<defs>{''.join(self.defs)}</defs>" if self.defs else ""
        return (
            f'<svg class="dt" viewBox="0 0 {fmt(self.w)} {fmt(self.h)}" width="{fmt(self.w)}mm" height="{fmt(self.h)}mm" '
            f'xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{escape(label)}">'
            f"<title>{escape(label)}</title>{defs}"
            f'<rect x="0" y="0" width="{fmt(self.w)}" height="{fmt(self.h)}" fill="#fff"/>'
            f"{body}</svg>"
        )


# ---------- quadro e legenda (NBR 10068 / NBR 10582) ----------
FRAME = dict(x0=25.0, y0=7.0, x1=203.0, y1=290.0)
TB_H = 40.0


def frame_and_titleblock(S, tb):
    x0, y0, x1, y1 = FRAME["x0"], FRAME["y0"], FRAME["x1"], FRAME["y1"]
    S.rect(x0, y0, x1 - x0, y1 - y0, "f")
    ty = y1 - TB_H
    S.rect(x0, ty, x1 - x0, TB_H, "f", fill="#fff")
    # grade
    c1, c2, c3 = x0 + 60, x0 + 118, x0 + 148
    r = [ty, ty + 8, ty + 16, ty + 24, ty + 32, y1]
    L = lambda a, b, c, d: S.line(a, b, c, d, "k3")
    L(x0, r[2], x1, r[2])
    L(x0, r[3], x1, r[3])
    L(x0, r[4], c2, r[4])
    L(c3, r[4], x1, r[4])
    L(c2, ty, c2, y1)
    L(c3, ty, c3, r[3])
    L(c3, r[4], c3, y1)
    L(c1, r[2], c1, y1)

    def lab(x, y, s):
        S.text(x + 1.2, y + 2.6, s, 1.8, halo=False)

    def val(x, y, s, h, w, anchor="start", bold=False):
        cabe(s, h, w, f"legenda {tb['dwg']}")
        S.text(x, y, s, h, anchor, bold=bold, halo=False)

    # título
    lab(x0, r[0], "TÍTULO")
    val(x0 + 2, r[0] + 7.2, tb["title"], 2.5, c2 - x0 - 4)
    val(x0 + 2, r[0] + 14.4, tb["part"], tb.get("part_h", 5.0), c2 - x0 - 4, bold=True)
    # projeção e escala
    lab(c2, r[0], "PROJEÇÃO")
    S.projection_symbol(c2 + 15, r[0] + 8.6, h=2.5)
    S.text(c2 + 15, r[0] + 14.6, "1º DIEDRO", 1.8, "middle", halo=False)
    lab(c3, r[0], "ESCALA")
    val(c3 + 15, r[0] + 12.5, tb["scale"], tb.get("scale_h", 5.0), x1 - c3 - 4, "middle", bold=True)
    # material / qtd / unidade / formato
    lab(x0, r[2], "MATERIAL")
    val(x0 + 2, r[2] + 6.6, tb["material"], 2.5, c1 - x0 - 3)
    lab(c1, r[2], "QUANTIDADE")
    val(c1 + 2, r[2] + 6.6, tb["qty"], 2.5, c2 - c1 - 3)
    lab(c2, r[2], "UNIDADE")
    S.text(c2 + 15, r[2] + 6.6, "mm", 2.5, "middle", halo=False)
    lab(c3, r[2], "FORMATO")
    S.text(c3 + 15, r[2] + 6.6, "A4", 2.5, "middle", halo=False)
    # tolerância / autor-data / nº desenho
    lab(x0, r[3], "TOLERÂNCIA GERAL")
    val(x0 + 2, r[3] + 6.6, tb.get("tol", "LINEAR ±1 · PARES: DIF. ≤ 0,5"), 2.5, c1 - x0 - 3)
    lab(c1, r[3], "DESENHO / DATA")
    val(c1 + 2, r[3] + 6.6, "petro cardoso · 2026-12-06", 2.5, c2 - c1 - 3)
    lab(c2, r[3], "DESENHO Nº")
    val(c2 + 30, r[3] + 7.0, tb["dwg"], 3.5, x1 - c2 - 4, "middle", bold=True)
    # verificação de impressão / revisão / folha / rev
    lab(x0, r[4], "CONTROLE DE IMPRESSÃO (100%)")
    bx, by = x0 + 2.5, r[4] + 5.8
    S.line(bx, by, bx + 50, by, "k3")
    for i in range(0, 6):
        t = 1.2 if i in (0, 5) else 0.7
        S.line(bx + i * 10, by - t, bx + i * 10, by + t, "n")
    S.text(bx + 50 + 1.0, by + 0.9, "50", 1.8, halo=False)
    lab(c1, r[4], "REVISÃO")
    val(c1 + 2, r[4] + 6.6, tb.get("rev_note", "0 · primeira emissão"), 2.5, c2 - c1 - 3)
    lab(c2, r[4], "FOLHA")
    val(c2 + 15, r[4] + 7.0, tb["sheet"], 3.5, c3 - c2 - 4, "middle", bold=True)
    lab(c3, r[4], "REV.")
    val(c3 + 15, r[4] + 7.0, tb.get("rev", "0"), 3.5, x1 - c3 - 4, "middle", bold=True)
    return ty


def notes_block(S, x, y, lines, h=2.5, title="NOTAS", w=None):
    """notas numeradas; cada nota quebra sozinha na largura disponível (até a margem do quadro)."""
    S.text(x, y, title, 2.5, bold=True)
    w = (FRAME["x1"] - 1.5 - (x + 5.0)) if w is None else w
    yy = y + 4.8
    k = 0
    junta = []                     # ("", texto) é continuação da nota anterior: vira uma nota só, quebrada aqui
    for ln in lines:
        if isinstance(ln, tuple) and not ln[0] and junta:
            junta[-1] = junta[-1] + " " + ln[1] if isinstance(junta[-1], str) else (junta[-1][0], junta[-1][1] + " " + ln[1])
        else:
            junta.append(ln)
    for ln in junta:
        if isinstance(ln, tuple):
            num, txt = ln
        else:
            k += 1
            num, txt = f"{k}.", ln
        if num:
            S.text(x, yy, num, h)
        for parte in quebra(txt, h, w):
            S.text(x + 5.0, yy, parte, h)
            yy += h * 1.6
    return yy
