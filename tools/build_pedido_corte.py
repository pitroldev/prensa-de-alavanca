"""Pedido de corte: o que se entrega na loja de compensado para ela cortar as peças.

    python tools/build_pedido_corte.py   ->  docs/prensa-de-alavanca-r3-pedido-de-corte.pdf

Três páginas A4: a folha de pedido (lista de peças, instruções de corte, MDF), o plano de corte
do compensado, que é a folha 04 do projeto sem a tabela dos materiais que a loja não corta, e o
plano de corte do MDF.
"""
import json, pathlib, sys
from collections import Counter

import fitz
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import sheets  # noqa: E402
from preview import DT_CSS  # noqa: E402

GEO = json.loads((ROOT / "spec" / "prensa-r3-geometria.json").read_text(encoding="utf-8"))
REV, DATA, PREFIXO = GEO["revision"], GEO["date"], GEO["drawing_prefix"]
SAIDA = ROOT / "docs" / f"prensa-de-alavanca-{REV.lower()}-pedido-de-corte.pdf"
TMP = ROOT / "build" / "pedido-de-corte"
TMP.mkdir(parents=True, exist_ok=True)
PA, CP = GEO["parts"], GEO["cut_plan"]


def br(v):
    return (f"{v:.1f}".rstrip("0").rstrip(".") if isinstance(v, float) else str(v)).replace(".", ",")


# ---- compensado: comprimento × largura de cada letra, como está no plano de corte
medida, qtd = {}, Counter()
for letra, _u, _v, comp, larg in CP["items"]:
    assert medida.setdefault(letra, (comp, larg)) == (comp, larg), letra
    qtd[letra] += 1
ORDEM = ["A", "B", "C", "D", "E", "F", "G", "H", "I", "J", "O"]
assert sorted(medida) == sorted(ORDEM) and all(qtd[k] == PA[k]["qty"] for k in ORDEM), qtd
for k in ORDEM:
    assert sorted(medida[k]) == sorted(PA[k]["size"][:2]) and PA[k]["size"][2] == 18, k
N_PECAS = sum(qtd.values())
AREA = sum(qtd[k] * medida[k][0] * medida[k][1] for k in ORDEM) / 1e6
CHAPA, SERRA = CP["sheet"], CP["kerf"]
assert N_PECAS == 37 and CHAPA == [1600, 1100] and SERRA == 3

linhas_comp = "".join(
    f'<tr><td class="l">{k}</td><td>{PA[k]["name"]}</td><td class="n">{qtd[k]}</td>'
    f'<td class="n">{medida[k][0]}</td><td class="n">{medida[k][1]}</td><td class="c"><i></i></td></tr>'
    for k in ORDEM)

# ---- MDF: bandeja, calços e tiras de registro
P = PA["P"]["size"]
tiras = []
for s_ in PA["S"]["strips"]:
    b = s_["box"]
    dx, dy = b["X"][1] - b["X"][0], b["Y"][1] - b["Y"][0]
    tiras.append((s_["fn"], max(dx, dy), min(dx, dy), b["Z"][1] - b["Z"][0]))
assert all(t[3] == 3 for t in tiras) and len(tiras) == PA["S"]["qty"] == 4
q = PA["Q"]["size"]
assert q[:2] == [240, 180] and q[2] == "18 / 6 / 3" and PA["Q"]["qty"] == 3
MDF = [("P", "Bandeja", 1, P[0], P[1], P[2])]
MDF += [("Q", "Calço", 1, q[0], q[1], e) for e in (18, 6, 3)]
MDF += [("S", "Tira de registro", 1, c, l, 3) for _fn, c, l, _e in sorted(tiras, key=lambda t: -t[1])]
linhas_mdf = "".join(
    f'<tr><td class="l">{l}</td><td>{nome}</td><td class="n">{n_}</td><td class="n">{br(c)}</td>'
    f'<td class="n">{br(w)}</td><td class="n">{e}</td><td class="c"><i></i></td></tr>'
    for l, nome, n_, c, w, e in MDF)

iguais = ", ".join(f"{qtd[k]} {k}" for k in ("B", "F", "H"))

HTML = f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><title>Pedido de corte · prensa de alavanca {REV}</title>
<style>
{(ROOT / "assets" / "fonts.css").read_text(encoding="utf-8")}
/* identidade ~/petro: Space Mono na estrutura, Inter na leitura, tinta sobre papel, fio fino, raio zero */
@page{{size:A4 portrait;margin:0}}
*{{box-sizing:border-box}}
html,body{{margin:0;background:#fff;color:#1f1f1f}}
body{{font:400 9.6pt/1.5 "Inter Variable",Inter,sans-serif}}
.pg{{width:210mm;height:297mm;padding:14mm 16mm 11mm 16mm;display:flex;flex-direction:column}}
.topo{{display:flex;justify-content:space-between;align-items:baseline;border-bottom:.7pt solid #111;padding-bottom:3mm;
 font:400 7.5pt/1 "Space Mono",monospace;color:#555}}
.topo b{{font-weight:700;font-size:9pt;color:#111}}
h1{{margin:6mm 0 1.5mm;font:700 24pt/1.1 "Space Mono",monospace;letter-spacing:-.01em}}
.sub{{margin:0 0 5mm;font:400 8pt/1.5 "Space Mono",monospace;color:#555}}
.lead{{margin:0 0 5mm;font-size:10.5pt;line-height:1.5;max-width:165mm}}
h2{{margin:0 0 2mm;font:700 8pt/1.3 "Space Mono",monospace;color:#111}}
h2 span{{font-weight:400;color:#555}}
.duas{{display:grid;grid-template-columns:104mm 1fr;column-gap:9mm;margin-bottom:5mm}}
table{{width:100%;border-collapse:collapse;font-size:9pt}}
th{{font:400 7pt/1.3 "Space Mono",monospace;color:#555;text-align:left;padding:0 2mm 1.6mm 0;border-bottom:.7pt solid #111;vertical-align:bottom}}
td{{padding:1.05mm 2mm 1.05mm 0;border-bottom:.4pt solid #cfcbc2;vertical-align:middle}}
.comp td{{padding-top:2.2mm;padding-bottom:2.2mm}}
td.l{{font:700 9.5pt/1 "Space Mono",monospace;width:9mm}}
td.n,th.n{{text-align:right;font-family:"Space Mono",monospace;font-size:9pt;white-space:nowrap}}
th.n{{font-size:7pt}}
td.c,th.c{{text-align:right;padding-right:0;width:11mm}}
td.c i{{display:inline-block;width:3.6mm;height:3.6mm;border:.7pt solid #111;vertical-align:middle}}
sup{{font-size:.7em;line-height:0}}
tfoot td{{border-bottom:0;font:400 7.5pt/1.4 "Space Mono",monospace;color:#555;padding-top:2mm}}
ol{{margin:0;padding:0;list-style:none;counter-reset:i}}
ol li{{counter-increment:i;position:relative;padding:0 0 1.9mm 7mm;line-height:1.42}}
ol li::before{{content:counter(i);position:absolute;left:0;top:.2mm;font:700 8.5pt/1.5 "Space Mono",monospace}}
ol li b{{font-weight:600}}
.campo{{margin-top:1mm;border:.7pt solid #111;padding:2.6mm 3.5mm}}
.campo p{{margin:0}}
.campo .linha{{display:flex;align-items:flex-end;gap:2mm;margin-top:3.2mm;font:400 8pt/1 "Space Mono",monospace}}
.campo .linha u{{flex:1;border-bottom:.7pt solid #111;text-decoration:none;height:4mm}}
.campo .linha u.v{{font:400 9.5pt/4mm "Inter Variable",Inter,sans-serif;color:#111;padding-left:1mm}}
.pe{{margin-top:auto;display:flex;justify-content:space-between;border-top:.7pt solid #111;padding-top:3mm;
 font:400 7pt/1 "Space Mono",monospace;color:#555}}
.pe b{{color:#111;font-weight:700}}
.folha{{width:210mm;height:297mm;overflow:hidden;break-before:page}}
.folha svg{{display:block;width:210mm;height:297mm}}
{DT_CSS}
</style></head><body>
<section class="pg">
<div class="topo"><b>~/petro</b><span>prensa de alavanca {REV} · {PREFIXO} · {DATA}</span></div>
<h1>pedido de corte</h1>
<p class="sub">compensado de 18 mm · meia chapa de {CHAPA[0]} × {CHAPA[1]} mm · {N_PECAS} peças retangulares</p>
<p class="lead">São {N_PECAS} retângulos de compensado de 18 mm, para uma prensa de gravura de bancada. Todos cabem em meia chapa,
e a página seguinte traz o plano de corte em escala 1:10, com a posição de cada um.</p>

<div class="duas">
<div>
<h2>peças de compensado <span>· medidas finais em mm</span></h2>
<table class="comp">
<thead><tr><th>Peça</th><th>Nome</th><th class="n">Qt.</th><th class="n">Compr.</th><th class="n">Larg.</th><th class="c">Conf.</th></tr></thead>
<tbody>{linhas_comp}</tbody>
<tfoot><tr><td colspan="6">{N_PECAS} peças · {f"{AREA:.2f}".replace(".", ",")} m<sup>2</sup> · espessura 18 mm em todas</td></tr></tfoot>
</table>
</div>
<div>
<h2>como cortar</h2>
<ol>
<li><b>Chapa:</b> compensado naval ou multilaminado de 18 mm, plano e sem empeno.</li>
<li><b>Cortes:</b> todos retos e em esquadro. Não há furo, rasgo nem encaixe.</li>
<li><b>Peças iguais:</b> as de mesma letra têm de sair idênticas ({iguais}, por exemplo). Corte cada grupo sem mexer na regulagem da serra.</li>
<li><b>Tolerância:</b> ±1 mm na medida; entre peças de mesma letra, 0,5 mm no máximo.</li>
<li><b>Fibra:</b> mantenha as peças na posição do plano. A fibra da capa corre ao longo dos {CHAPA[0]} mm, no comprimento das peças H e A.</li>
<li><b>Serra:</b> o plano já conta {SERRA} mm de perda entre uma peça e outra.</li>
<li><b>Marcação:</b> escreva a letra a lápis numa face de cada peça.</li>
<li><b>Sobras:</b> entregue junto as sobras da chapa. Elas servem de apoio na hora de furar e na montagem.</li>
</ol>
</div>
</div>

<div class="duas">
<div>
<h2>peças de MDF <span>· se a loja também cortar MDF</span></h2>
<table>
<thead><tr><th>Peça</th><th>Nome</th><th class="n">Qt.</th><th class="n">Compr.</th><th class="n">Larg.</th><th class="n">Esp.</th><th class="c">Conf.</th></tr></thead>
<tbody>{linhas_mdf}</tbody>
<tfoot><tr><td colspan="7">{len(MDF)} peças · plano de corte na página 3</td></tr></tfoot>
</table>
</div>
<div>
<h2>pedido</h2>
<div class="campo">
<div class="linha" style="margin-top:1mm"><span>cliente</span><u class="v">petro cardoso</u></div>
<div class="linha"><span>telefone</span><u></u></div>
<div class="linha"><span>retirada</span><u></u></div>
</div>
</div>
</div>

<div class="pe"><span><b>petro cardoso</b> · projeto de fabricação {PREFIXO}, revisão {REV}</span><span>1 / 3 · planos de corte nas páginas seguintes</span></div>
</section>
<section class="folha">{sheets.f04(outros=False)}</section>
<section class="folha">{sheets.f04_mdf()}</section>
</body></html>"""

html_path = TMP / "pedido-de-corte.html"
html_path.write_text(HTML, encoding="utf-8", newline="\n")
bruto = TMP / "pedido-de-corte.pdf"
with sync_playwright() as pw:
    nav = pw.chromium.launch(channel="msedge")
    pagina = nav.new_page()
    pagina.emulate_media(media="print")
    pagina.goto(html_path.as_uri())
    pagina.evaluate("document.fonts.ready")
    # a folha de pedido tem de caber numa página só
    alt = pagina.evaluate("document.querySelector('.pg').scrollHeight / document.querySelector('.pg').clientHeight")
    assert alt <= 1.0, f"a folha de pedido passa da página ({alt:.3f})"
    pagina.pdf(path=str(bruto), prefer_css_page_size=True, print_background=True)
    nav.close()

doc = fitz.open(str(bruto))
assert doc.page_count == 3, doc.page_count
plano = doc[1].get_text()
assert "PLANO DE CORTE" in plano and f"{PREFIXO}-04" in plano and "OUTROS MATERIAIS" not in plano
# escala 1:10: o contorno da meia chapa tem de medir 160 × 110 mm no papel
MM = 72 / 25.4
chapa = [d["rect"] for d in doc[1].get_drawings()
         if abs(d["rect"].width - CHAPA[0] / 10 * MM) < 0.6 and abs(d["rect"].height - CHAPA[1] / 10 * MM) < 0.6]
assert chapa, "o plano de corte não saiu em 1:10"
mdf = doc[2].get_text()
assert "PLANO DE CORTE DO MDF" in mdf and f"{PREFIXO}-04A" in mdf
# escala 1:5: o retalho de MDF 6 (bandeja e calço lado a lado) tem de medir no papel um quinto do real
r6 = (P[0] + SERRA + q[0], P[1])
assert [d for d in doc[2].get_drawings()
        if abs(d["rect"].width - r6[0] / 5 * MM) < 0.6 and abs(d["rect"].height - r6[1] / 5 * MM) < 0.6], "o plano do MDF não saiu em 1:5"
doc.set_metadata(dict(title=f"Pedido de corte · prensa de alavanca {REV}", author="petro cardoso",
                      subject="Lista e planos de corte: meia chapa de compensado de 18 mm e MDF de 18, 6 e 3 mm", creator="tools/build_pedido_corte.py"))
doc.save(str(SAIDA), garbage=4, deflate=True)
print(SAIDA, SAIDA.stat().st_size, "bytes,", doc.page_count, "páginas; planos de corte em 1:10 e 1:5")
