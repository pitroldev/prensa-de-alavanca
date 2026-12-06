"""Monta o HTML final das pranchas da Prensa de alavanca R3."""
import base64, json, math, pathlib, re, subprocess, sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import sheets  # noqa: E402
from preview import DT_CSS  # noqa: E402
from esforcos_html import esforcos_html  # noqa: E402
from guia_html import guia_html, GUIA_CSS, LEGENDA  # noqa: E402

fonts = (ROOT / "assets" / "fonts.css").read_text(encoding="utf-8")
GEO = json.loads((ROOT / "spec" / "prensa-r3-geometria.json").read_text(encoding="utf-8"))
VAL = json.loads((ROOT / "3d" / "out" / "validacao.json").read_text(encoding="utf-8"))
S = dict(sheets.build_all())
SIM = json.loads((ROOT / "analise" / "simulacao.json").read_text(encoding="utf-8"))
SIM_CSS = (ROOT / "assets" / "simulacao.css").read_text(encoding="utf-8")
SIM_JS = (ROOT / "assets" / "simulacao.js").read_text(encoding="utf-8")


def n(v, d=1):
    s = f"{v:.{d}f}"
    if float(s) == 0:
        s = s.lstrip("-")
    return s.replace(".", ",")


# ---------------------------------------------------- números citados no texto
TAB = {r["F"]: r for r in SIM["alavanca"]["tabela"]}
AL, US, PR, RES = SIM["alavanca"], SIM["uso"], SIM["pressao"], VAL["resumo"]
FOLGA, MASSA = RES["folgas_mm"], RES["massas_kg"]
if RES["n_interferencias"] != 0:
    raise SystemExit(f'a validação 3D acusa {RES["n_interferencias"]} interferência(s): corrija antes de montar o HTML')
if tuple(US["janela_pilha"]) != tuple(GEO["stack"]["window"]):
    raise SystemExit("analise/simulacao.json está desatualizado em relação à spec (rode tools/simulacao.py)")


def dez(v):
    return int(round(v / 10.0) * 10)


def nome_frase(nome):
    """'eixo K: flexão' -> 'eixo K (flexão)', para usar o nome da verificação dentro de uma frase."""
    a, _, b = nome.partition(": ")
    return f"{a} ({b})" if b else a


NUM = dict(
    mao=25, P=dez(TAB[25]["S"]), p=n(TAB[25]["p_kgfcm2"], 1), P15=dez(TAB[15]["S"]), P40=dez(TAB[40]["S"]),
    rel=n(AL["prato_por_kgf"], 0), Fw=n(AL["prato_mao_zero"], 0),
    altura_aberta=n(FOLGA["altura_total_alavanca_aberta"], 0),
    massa=n(MASSA["total_sem_pilha"], 0), massa_prato=n(MASSA["platen"] - MASSA.get("calcos_no_prato", 0.0), 1),
)
VIDEO_S = round(float(subprocess.run(
    ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
     str(ROOT / "3d" / "video" / "prensa-r3-ciclo-de-impressao.mp4")],
    capture_output=True, text=True, check=True).stdout))

GUIA, N_PASSOS = guia_html(GEO, GEO["lever"]["theta_min_deg"], GEO["lever"]["theta_open_deg"])

TOC = [
    ("leitura", "—", "como ler", "vocabulário e pranchas"),
    ("p01", "01", "visão geral", "o que é e como funciona"),
    ("p02", "02", "decisões de projeto", "escolhas e motivos"),
    ("p03", "03", "conjunto e cortes do cabeçote", "folhas 01 a 03"),
    ("p04", "04", "lista de corte e compras", "folha 04"),
    ("p05", "05", "berço e torres", "folhas 05 e 06"),
    ("p06", "06", "prato", "folha 07"),
    ("p07", "07", "alavanca e aço", "folha 08"),
    ("p08", "08", "bandeja, registro e calços", "folha 09"),
    ("p09", "09", "guia de montagem", f"{N_PASSOS} passos ilustrados"),
    ("p10", "10", "uma impressão", "8 passos"),
    ("p11", "11", "primeiro teste e ajuste", "4 passos"),
    ("p3d", "—", "imagens do modelo 3D", "Blender"),
    ("val", "—", "validação", "geometria, força e uso"),
    ("esf", "—", "simulação de esforços", "pressão, aço e madeira"),
    ("fontes", "—", "referências", "fontes"),
]
toc = "".join(
    f'<li><a class="toc-link" href="#{i}"><span class="toc-row"><span class="toc-mark" aria-hidden="true">{m}</span>'
    f'<span class="toc-title">{t}</span><span class="toc-leader" aria-hidden="true"></span><span class="toc-meta">{d}</span></span></a></li>'
    for i, m, t, d in TOC)


def validacao_html():
    """Validação geométrica (modelo 3D no Blender) e de uso (números da simulação)."""
    th = RES["theta_graus"]
    a5 = PR["casos"]["feltro|A5|55"]
    manta = PR["casos"]["manta|A5|55"]
    nu = PR["casos"]["sem|A5|55"] if "sem|A5|55" in PR["casos"] else None
    elo = SIM["elo_mais_fraco"]
    c500 = US["pilha_min"]["500"]
    linhas = [
        ("Do braço ao prato, de cada lado", n(FOLGA["braco_prato_Y"], 1)),
        ("Do braço à torre (espaço das arruelas M)", n(FOLGA["braco_torre_Y"], 1)),
        ("Do topo do prato ao encosto E, no ponto mais apertado", n(FOLGA["prato_topo_encosto_E_min_varredura"], 1)),
        ("Do prato ao batente O, no ponto mais apertado", n(FOLGA["prato_batente_O_min"], 1)),
        ("Da ponta do eixo K à torre", n(FOLGA["eixo_K_ponta_torre"], 1)),
        ("Da pilha ao prato, com a alavanca aberta", n(FOLGA["altura_livre_prato_aberto_sobre_pilha"], 1)),
        ("Da mão à bancada, com a alavanca na posição mais baixa", n(FOLGA["mao_bancada_theta_min_estimada"], 0)),
        ("Altura total com a alavanca aberta", n(FOLGA["altura_total_alavanca_aberta"], 0)),
    ]
    folgas = "".join(f'<tr><td>{a}</td><td class="num">{b}</td></tr>' for a, b in linhas)
    sem = (f' <span class="atn">Sem forro, a menor pressão cai para {n(nu["min"] * 100, 0)} % da média.</span>'
           if nu else "")
    return f"""<section class="sheet" id="val"><div class="panel"><b>Validação</b><span>geometria · força · uso</span></div><h2>Validação</h2>
<p>Esta seção reúne o que foi conferido antes da construção. No modelo 3D, nenhuma peça esbarra em outra, nem na montagem nem no movimento da alavanca. Pelas contas, a prensa põe cerca de {NUM["P"]} kgf sobre um A5 com {NUM["mao"]} kgf nas mãos e, com o feltro, a menor pressão sobre a matriz é de {n(a5["min"] * 100, 0)} % da média. Nenhuma peça passa do limite de cálculo com 40 kgf nas mãos. Continua em aberto a força de que cada matriz precisa: a faixa de 300 a 1000 kgf é uma estimativa (<a href="#p02">P-02</a>), e a <a href="#p11">P-11</a> ensina a medi-la.</p>
<h3>Geometria e movimento</h3>
<p>No Blender, conferiu-se se o volume de alguma peça invade o de outra, com a alavanca parada e ao longo de todo o movimento, de {n(th["theta_min_medido"], 1).replace("-", "−")}° a {n(th["theta_open_medido"], 0)}°. Isso não acontece em nenhuma posição. Embaixo, os braços param no topo das longarinas; em cima, no encosto E. Com a pilha do exemplo das pranchas (matriz de madeira de 18 mm, {n(th["pilha_padrao_mm"], 1)} mm ao todo), o prato encosta com a alavanca a {n(th["theta_contato_pilha_padrao"], 1)}° da horizontal.</p>
<div class="table"><table class="wrap"><thead><tr><th scope="col">Folga medida no modelo</th><th class="num" scope="col">mm</th></tr></thead><tbody>{folgas}</tbody></table></div>
<p class="small">Medidas nominais, sem a deformação das peças. As torres cobrem as pontas do eixo K, que só fica de frente para o furo D2 com a alavanca na horizontal; nessa posição, a trava N o segura.</p>
<h3>Força e pressão num A5</h3>
<ul>
<li><strong>Força:</strong> pela geometria, a alavanca multiplica a força por 20. O atrito nos pinos reduz esse número para {n(AL["relacao_efetiva"], 1)}, e o peso da alavanca e do prato acrescenta {NUM["Fw"]} kgf. Com 15, 25 e 40 kgf nas mãos, o prato aperta com {NUM["P15"]}, {NUM["P"]} e {NUM["P40"]} kgf.</li>
<li><strong>Uniformidade:</strong> com o feltro de 3 mm, a pressão sobre um A5 vai de {n(a5["min"] * 100, 0)} % a {n(a5["max"] * 100, 0)} % da média. Com um forro mais fino e mais duro, de 2 mm, vai de {n(manta["min"] * 100, 0)} % a {n(manta["max"] * 100, 0)} %.{sem}</li>
</ul>
<h3>Uso</h3>
<ul>
<li><strong>Tombamento:</strong> a prensa pesa cerca de {NUM["massa"]} kg, e as longarinas se apoiam na bancada até 100 mm antes da empunhadura. Ela só tomba para a frente com cerca de {n(US["F_tombamento_kgf"], 0)} kgf nas mãos e <span class="ok">não precisa ser presa à bancada</span>. Se a bancada for lisa, ponha um tapete antiderrapante sob as longarinas, para a prensa não escorregar.</li>
<li><strong>Curso:</strong> entre o primeiro toque e os {NUM["mao"]} kgf, a empunhadura desce cerca de {n(c500["curso_mao"] * TAB[25]["S"] / 500.0, 0)} mm, porque o feltro cede e os pinos se acomodam nos furos. Por causa desse curso a pilha precisa ter pelo menos {n(c500["pilha_min"], 0)} mm; com menos, os braços encostam nas longarinas antes de completar o aperto.</li>
<li><strong>Alavanca aberta:</strong> apoiada no encosto, ela volta com menos de 1 kgf. Solta no meio do caminho, cai e fecha o prato, como avisa a <a href="#p10">P-10</a>.</li>
<li><strong>Peça mais exigida:</strong> {nome_frase(elo["nome"])}, com {n(elo["U500"] * 100, 0)} % do limite de cálculo a 500 kgf e {n(elo["U800"] * 100, 0)} % a 800 kgf (<a href="#esf">Simulação</a>).</li>
</ul>
<p class="small">As contas consideram as peças com as medidas nominais e as forças aplicadas devagar. Elas indicam ordens de grandeza e pontos de atenção, e não dispensam o primeiro teste da <a href="#p11">P-11</a>.</p>
</section>"""

CSS = r"""
/* Identidade ~/petro (pitrol.dev, DESIGN.md): tinta sobre papel, Space Mono na estrutura,
   Inter na leitura, hairline de 1px, raio zero, sem sombra e sem cor de destaque. */
:root{--bg:hsl(40 20% 96%);--fg:hsl(0 0% 12%);--muted:hsl(0 0% 40%);--line:hsl(40 10% 84%);--shade:hsl(40 15% 91%);--sim:hsl(40 18% 94%);--white:hsl(40 20% 96%);
 --muted-a:hsl(0 0% 40% / .6);--dot:hsl(0 0% 40% / .5);
 --st-blue:hsl(217 72% 48%);--st-green:hsl(142 60% 38%);--st-amber:hsl(35 80% 46%);--st-red:hsl(0 68% 48%);
 --mono:"Space Mono",ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;--sans:"Inter Variable",Inter,ui-sans-serif,system-ui,sans-serif;--gutter:2.75rem;color-scheme:light}
:root[data-theme=dark]{--bg:hsl(30 7% 7%);--fg:hsl(40 12% 83%);--muted:hsl(35 6% 56%);--line:hsl(30 6% 17%);--shade:hsl(30 6% 12%);--sim:hsl(30 6% 10%);--white:hsl(30 7% 7%);
 --muted-a:hsl(35 6% 56% / .6);--dot:hsl(35 6% 56% / .5);
 --st-blue:hsl(213 80% 62%);--st-green:hsl(142 60% 52%);--st-amber:hsl(40 88% 62%);--st-red:hsl(0 72% 62%);color-scheme:dark}
@media(min-width:640px){:root{--gutter:4.5rem}}
*{box-sizing:border-box}html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--fg);font:400 1.0625rem/1.7 var(--sans);font-feature-settings:"rlig" 1,"calt" 1}
::selection{background:var(--fg);color:var(--bg)}
.shell,main{width:100%;max-width:48rem;margin:0 auto;padding:0 1.5rem}
header{border-bottom:1px solid var(--line)}
header .shell{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:.75rem;min-height:3.5rem;padding-block:.5rem}
.mark{display:inline-flex;align-items:center;min-height:2.25rem;font:700 .875rem/1 var(--mono);color:var(--fg);text-decoration:none;transition:color .2s}.mark:hover{color:var(--muted)}
.util{display:flex;flex-wrap:wrap;align-items:center;gap:.375rem}@media(min-width:640px){.util{gap:.75rem}}
.util a,.util button{display:inline-flex;align-items:center;min-height:2.25rem;padding:0 .5rem;font:400 .75rem/1 var(--mono);color:var(--muted);text-decoration:none;transition:color .2s}
.util a:hover,.util button:hover{color:var(--fg)}.sep{color:var(--line)}
:focus-visible{outline:1px solid var(--fg);outline-offset:3px}
a{color:inherit;text-decoration:underline;text-decoration-thickness:1px;text-underline-offset:.22em;text-decoration-color:var(--muted-a);transition:text-decoration-color .2s ease-out}a:hover{text-decoration-color:var(--fg)}
button{font-family:var(--mono);color:inherit;background:none;border:0;border-radius:0;padding:0;cursor:pointer}
.hero{padding:4rem 0 3.5rem}@media(min-width:640px){.hero{padding:6rem 0 4rem}}
.kicker{margin:0 0 1rem;font:400 .8125rem/1.5 var(--mono);color:var(--muted)}
h1{margin:0;font:400 clamp(2.25rem,1.6rem + 3.2vw,3.5rem)/1.08 var(--mono);letter-spacing:0;-webkit-text-stroke:.018em currentColor;text-wrap:balance}
h1::selection{-webkit-text-stroke-color:var(--bg)}
.sig{margin:.75rem 0 0;font:400 1rem/1.5 var(--mono);color:var(--muted)}@media(min-width:640px){.sig{font-size:1.125rem}}
.lead{margin:2rem 0 0;max-width:36rem;font:400 1.1875rem/1.62 var(--sans);text-wrap:pretty}@media(max-width:639px){.lead{font-size:1.0625rem;line-height:1.6}}
.acao{margin:1.25rem 0 0}.acao button{min-height:2.25rem;font-size:.75rem;color:var(--muted);transition:color .2s}.acao button:hover{color:var(--fg)}
.toc{border-top:1px solid var(--line);padding-top:3rem}.toc ol{list-style:none;margin:0;padding:0;max-width:none}.toc li+li{margin:0}
.toc-link{display:block;padding-block:.5rem;color:var(--fg);text-decoration:none;outline:none}
.toc-link:focus-visible{outline:1px solid var(--fg);outline-offset:3px}
.toc-row{display:flex;align-items:flex-end;gap:.625rem}
.toc-mark{flex:none;width:calc(var(--gutter) - .625rem);font:400 .8125rem/1.5 var(--mono);color:var(--muted);font-variant-numeric:tabular-nums}
.toc-title{min-width:0;font:700 .9375rem/1.5 var(--mono);letter-spacing:0;white-space:nowrap}
.toc-leader{position:relative;flex:1 1 1.5rem;min-width:1.5rem;height:2px;margin-bottom:.42rem;background-image:repeating-linear-gradient(90deg,var(--dot) 0 2px,transparent 2px 7px)}
.toc-leader::after{content:"";position:absolute;inset:0;background:var(--fg);transform:scaleX(0);transform-origin:left center;transition:transform 560ms cubic-bezier(.16,1,.3,1)}
.toc-link:hover .toc-leader::after,.toc-link:focus-visible .toc-leader::after{transform:scaleX(1)}
.toc-meta{flex:none;font:400 .8125rem/1.5 var(--mono);color:var(--muted);white-space:nowrap;font-variant-numeric:tabular-nums;transition:color .2s ease-out}
.toc-link:hover .toc-meta,.toc-link:focus-visible .toc-meta{color:var(--fg)}
@media(max-width:639px){.toc-row{flex-wrap:wrap;row-gap:.125rem}.toc-title{flex:1 1 calc(100% - var(--gutter));white-space:normal}.toc-leader{margin-left:0}}
.chapter{margin-top:4rem;padding-top:3rem;border-top:1px solid var(--line);scroll-margin-top:2rem}
.chapter-heading{display:grid;grid-template-columns:var(--gutter) minmax(0,1fr);align-items:baseline}
.chapter-marker{font:400 .8125rem/1.5 var(--mono);color:var(--muted);font-variant-numeric:tabular-nums}
h2{margin:0;font:700 1.375rem/1.25 var(--mono);letter-spacing:0;text-wrap:balance}
.chapter-body{padding-left:var(--gutter);margin-top:.75rem}
.chapter-meta{margin:0 0 1.5rem;font:400 .75rem/1.6 var(--mono);color:var(--muted)}
h3{margin:2.5rem 0 .5rem;font:700 .9375rem/1.5 var(--mono);letter-spacing:0}
p,ul,ol{margin:1rem 0;max-width:38rem;text-wrap:pretty}ul,ol{padding-left:1.25rem}li+li{margin-top:.5rem}strong,b{font-weight:700}
.small{font:400 .9375rem/1.55 var(--sans);color:var(--muted)}
figure{margin:1.75rem 0}figcaption{margin:.5rem 0 0;font:400 .75rem/1.6 var(--mono);color:var(--muted)}
.folha svg{display:block;border:1px solid var(--line)}
.render img{display:block;width:100%;height:auto;border:1px solid var(--line);background:var(--shade)}
.video video{display:block;width:100%;height:auto;border:1px solid var(--line);background:var(--shade)}.print-only{display:none}
.renders{display:grid;grid-template-columns:1fr 1fr;gap:0 1rem}.renders .wide{grid-column:1 / -1}
.table{overflow-x:auto;margin:1rem 0 1.25rem}
table{width:100%;border-collapse:collapse;font:400 .875rem/1.5 var(--sans)}
th,td{text-align:left;vertical-align:top;border-bottom:1px solid var(--line);padding:.5rem .75rem .5rem 0}
th{vertical-align:bottom;font:400 .75rem/1.5 var(--mono);color:var(--muted)}
td:first-child{font:400 .8125rem/1.6 var(--mono);white-space:nowrap}
td.num,th.num{text-align:right;font-variant-numeric:tabular-nums}td.num{font:400 .8125rem/1.6 var(--mono);white-space:nowrap}th:last-child,td:last-child{padding-right:0}
table.wrap td:first-child{white-space:normal;font:inherit}
.call,.warn{max-width:38rem;margin:1.5rem 0;padding:.125rem 0 .125rem 1rem;border-left:.25rem solid var(--line)}
.lt{display:inline-block;vertical-align:middle}.lt svg{display:block;width:64px;height:10px}
.ok,.atn{font-weight:700}
footer{margin-top:6rem;border-top:1px solid var(--line)}
footer .shell{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:.75rem;padding-block:2rem;font:400 .75rem/1.6 var(--mono);color:var(--muted)}
footer p{margin:0}footer a{color:inherit;text-decoration:none;transition:color .2s}footer a:hover{color:var(--fg)}footer .links{display:flex;gap:1rem}
@media(prefers-reduced-motion:reduce){*,*::before,*::after{transition-duration:.01ms!important;animation-duration:.01ms!important}}
@media(max-width:639px){.folha{overflow-x:auto}.folha svg{min-width:600px}.renders{grid-template-columns:1fr}table{font-size:.8125rem}th,td{padding:.4rem .45rem .4rem 0}th,td.num,td:first-child{font-size:.75rem}td:first-child{white-space:normal}
 .chapter-body>.table,.chapter-body>figure,.chapter-body>.renders{margin-left:calc(-1 * var(--gutter))}}
@page{size:A4 portrait;margin:12mm}
@page folha{size:A4 portrait;margin:0}
@media print{
 :root[data-theme]{--bg:#fff;--fg:#111;--muted:#3a3a3a;--line:#aaa;--shade:#f1f1f1;--sim:#fff;--white:#fff;--muted-a:#777;--dot:#999;
  --st-blue:hsl(217 72% 48%);--st-green:hsl(142 60% 38%);--st-amber:hsl(35 80% 46%);--st-red:hsl(0 68% 48%);color-scheme:light}
 *{-webkit-print-color-adjust:exact;print-color-adjust:exact}
 body{font-size:10pt}main,.shell{max-width:none;padding:0}header .util,.acao,.toc,button{display:none}header{border:0}.hero{padding:.65rem 0}
 .chapter{margin:0;padding:0;border:0;break-before:page}
 .chapter-heading{break-after:avoid;grid-template-columns:auto minmax(0,1fr);column-gap:.6rem}.chapter-marker:empty{display:none}.chapter-body{padding-left:0}h2,h3{break-after:avoid}thead{display:table-header-group}tr,.call,.warn,.render{break-inside:avoid}
 p,ul,ol{max-width:none}
 .folha{page:folha;break-before:page;break-after:page;margin:0;width:210mm;height:297mm;overflow:hidden}
 .folha svg{width:210mm;height:297mm;border:0}
 .folha figcaption{display:none}
 .video video{display:none}.print-only{display:block;max-height:95mm;width:auto;max-width:100%;margin:0 auto}
 .renders{display:block}.render{margin:0 0 4mm}.render img{max-height:95mm;width:auto;max-width:100%}
 figcaption,.small,.chapter-meta{font-size:8pt}table{font-size:9pt}.table{overflow:visible}th{font-size:8pt}footer{margin-top:2rem}
}
""" + GUIA_CSS + DT_CSS + SIM_CSS


def line_sample(cls):
    return (f'<span class="lt"><svg viewBox="0 0 20 3.2" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">'
            f'<rect width="20" height="3.2" fill="#fff"/><line class="dt-{cls}" x1="1" y1="1.6" x2="19" y2="1.6"/></svg></span>')


def folha(key):
    return f'<figure class="folha" id="{key}">{S[key]}<figcaption>{sheets.CAPTIONS[key]}</figcaption></figure>'


def img(name, alt, cap):
    p = ROOT / "3d" / "renders" / f"{name}.webp"
    if not p.exists():
        raise SystemExit(f"falta o render {p} (rode 3d/scripts/build_and_render.py e to_webp.py)")
    b64 = base64.b64encode(p.read_bytes()).decode()
    return (f'<figure class="render"><img src="data:image/webp;base64,{b64}" alt="{alt}" width="1800" height="1100">'
            f"<figcaption>{cap}</figcaption></figure>")


def dim(size):
    return " × ".join(n(v, 1).replace(",0", "") if isinstance(v, (int, float)) else str(v) for v in size)


# ------------------------------------------------------------- tabelas da spec
PARTS, HW = GEO["parts"], GEO["hardware"]
FOLHA_DA_PECA = dict(A="05", B="05", C="05", O="05", D="06", E="06", F="07", G="07", H="08", I="08", J="08",
                     K="08", L="08", M="08", N="08", P="09", Q="09", S="09", R="09")
ORDEM = ["A", "B", "C", "O", "D", "E", "F", "G", "H", "I", "J"]
corte_rows = "".join(
    f'<tr><td>{k}</td><td>{PARTS[k]["name"]}</td><td class="num">{PARTS[k]["qty"]}</td>'
    f'<td class="num">{dim(PARTS[k]["size"][:2])}</td><td class="num">{FOLHA_DA_PECA[k]}</td></tr>' for k in ORDEM)
n_pecas = sum(PARTS[k]["qty"] for k in ORDEM)
area_m2 = sum(PARTS[k]["qty"] * PARTS[k]["size"][0] * PARTS[k]["size"][1] for k in ORDEM) / 1e6
mdf_rows = "".join(f"<tr><td>{a}</td><td>{b}</td><td class=\"num\">{c}</td><td class=\"num\">{d}</td></tr>" for a, b, c, d in [
    ("P", "Bandeja, MDF de 6 mm", 1, "330 × 260"),
    ("Q", "Calço, MDF de 18 mm", 1, "240 × 180"),
    ("Q", "Calço, MDF de 6 mm", 1, "240 × 180"),
    ("Q", "Calço, MDF de 3 mm", 1, "240 × 180"),
    ("S", "Tiras de registro, MDF de 3 mm", 4, "na folha 09"),
])
ferragens = [
    ("K", "Barra redonda de aço trefilado de 3/4 pol. (19,05 mm), com 400 mm ou mais; dela se serra um pedaço de 256 mm", 1, "eixo do prato"),
    ("L", "Da mesma barra, dois pedaços de 59 mm", 2, "pinos do pivô"),
    ("M", "Arruela lisa de 3/4 pol. (furo de 20 mm, cerca de 37 mm por fora e 2,5 mm de espessura)", 4, "até duas em cada pino, entre a torre e o braço"),
    ("N", "Arruela larga de 40 mm (furo de 5 a 6,5 mm, menor que a cabeça do parafuso W3)", 2, "travas dos pinos e do eixo"),
    ("W1", HW["W1"]["name"], HW["W1"]["qty"], "longarinas nas travessas, tampo e encosto"),
    ("W2", HW["W2"]["name"], HW["W2"]["qty"], "torres, travessa da alavanca, empunhadura"),
    ("W3", HW["W3"]["name"], HW["W3"]["qty"], "travas N"),
    ("W4", HW["W4"]["name"], HW["W4"]["qty"], "seguram as lâminas do prato e as camadas dos braços durante a colagem"),
    ("—", "Cola de madeira PVA, de preferência resistente à água", "250 g", "todas as juntas coladas"),
    ("R", "Feltro de lã de 3 mm, 240 × 180", 1, "forro: vai sobre o papel"),
]
ferr_rows = "".join(f'<tr><td>{a}</td><td>{b}</td><td class="num">{c}</td><td>{d}</td></tr>' for a, b, c, d in ferragens)
pilha_rows = "".join(
    f'<tr><td>{e["matriz"]}</td><td class="num">{n(e["altura"], 1)}</td><td class="num">{" + ".join(str(c) for c in e["calcos"])}</td>'
    f'<td class="num">{n(e["pilha"], 1)}</td></tr>' for e in GEO["stack"]["examples"])
LV = GEO["lever"]
th_min, th_open = LV["theta_min_deg"], LV["theta_open_deg"]
off_open = LV["platen_offset"]["at_theta_open"]

renders_html = '<div class="renders">' + "".join([
    img("render-conjunto", "Prensa montada em vista três quartos, com a alavanca abaixada sobre a pilha",
        "Conjunto montado, com a alavanca abaixada sobre a matriz A5.").replace('class="render"', 'class="render wide"', 1),
    img("render-aberta", "Prensa com a alavanca aberta, apoiada no encosto, e a bandeja puxada para a frente do prato",
        "Alavanca aberta, apoiada no encosto E. A bandeja fica à frente do prato para receber a matriz, o papel e o feltro."),
    img("render-mecanismo", "Prensa inteira em corte ao longo do braço esquerdo: pivô, eixo do prato, prato de lâminas e berço",
        "Prensa em corte, com a torre esquerda só em contorno: o pino L do pivô, o eixo K a 40 mm dele, o prato de lâminas pendurado no eixo e as travessas de pé sob o prato."),
    img("render-explodida", "Vista explodida da prensa com as peças afastadas por conjunto",
        "Vista explodida: berço, torres, prato, alavanca e bandeja.").replace('class="render"', 'class="render wide"', 1),
]) + "</div>"

VID = ROOT / "3d" / "video" / "prensa-r3-ciclo-de-impressao.mp4"
POSTER = ROOT / "3d" / "video" / "prensa-r3-ciclo-de-impressao-capa.webp"
if not (VID.exists() and POSTER.exists()):
    raise SystemExit("falta o vídeo em 3d/video (rode 3d/scripts/anim.py e video.py)")
v64 = base64.b64encode(VID.read_bytes()).decode()
p64 = base64.b64encode(POSTER.read_bytes()).decode()
video_html = (
    '<h3>Uma impressão, do começo ao fim</h3>'
    '<p>A animação mostra os oito passos da <a href="#p10">P-10</a>. A alavanca começa aberta, apoiada no encosto. A bandeja entra até o batente '
    'com a matriz entintada, o papel e o feltro. A alavanca desce, aperta uma vez e volta ao encosto. Por fim a bandeja sai e o papel é levantado.</p>'
    f'<figure class="video"><video controls muted playsinline preload="metadata" poster="data:image/webp;base64,{p64}" '
    f'src="data:video/mp4;base64,{v64}" aria-label="Animação de um ciclo de impressão na prensa"></video>'
    f'<img class="print-only" src="data:image/webp;base64,{p64}" alt="Quadro da animação de um ciclo de impressão">'
    f'<figcaption>Animação de {VIDEO_S} s, sem som; impressa, a página mostra só um quadro. As ferragens estão simplificadas e as mãos não aparecem.</figcaption></figure>')

# números citados nas decisões de projeto (P-02)
A5F, A5S = PR["casos"]["feltro|A5|55"], PR["casos"]["sem|A5|55"]
VER = {v["id"]: v for v in SIM["verificacoes"]}
PLY = GEO["design"]["compensado"]
C500 = US["pilha_min"]["500"]
CURSO25 = C500["curso_mao"] * TAB[25]["S"] / 500.0     # curso da empunhadura até 25 kgf nas mãos
N_PARAF = sum(HW[k]["qty"] for k in ("W1", "W2", "W3", "W4"))


def pct(v):
    return n(v * 100, 0)


BODY = f"""
<header><div class="shell"><a class="mark" href="https://pitrol.dev/pt/">~/petro</a><nav class="util" aria-label="pitrol.dev"><a href="https://pitrol.dev/pt/blog">/blog</a><span class="sep" aria-hidden="true">|</span><a href="https://pitrol.dev/pt/projects">/projetos</a><span class="sep" aria-hidden="true">|</span><a href="https://pitrol.dev/pt/about">/sobre</a><span class="sep" aria-hidden="true">|</span><button type="button" id="theme" aria-label="alternar tema">[light]</button></nav></div></header>
<main><div class="hero"><p class="kicker">oficina · gravura</p><h1>prensa de alavanca</h1><p class="sig">projeto de fabricação · revisão {GEO["revision"]}</p><p class="lead">Prensa de bancada para gravura em relevo. Imprime uma matriz A5 inteira numa prensada só: a alavanca multiplica por vinte a força das mãos, e {NUM["mao"]} kgf na empunhadura chegam ao prato como cerca de {NUM["P"]} kgf. É feita de retângulos de compensado de 18 mm, uma barra de aço e parafusos, sem encaixes, cortes curvos ou peças torneadas.</p><p class="acao"><button type="button" id="print">[imprimir / salvar pdf]</button></p></div>
<nav class="toc" aria-label="Sumário"><ol>{toc}</ol></nav>

<section class="sheet" id="leitura"><div class="panel"><b>Leitura</b><span>conteúdo · vocabulário · pranchas</span></div><h2>Como ler</h2>
<p>Este documento reúne o que é preciso para construir e usar a prensa. A P-01 apresenta a prensa e a P-02 explica as escolhas do projeto. A P-03 mostra o conjunto, e a P-04 traz a lista de corte e de compras. Da P-05 à P-08 vêm os desenhos de cada parte, e a P-09 é o guia de montagem, com uma figura para cada passo. A P-10 e a P-11 tratam do uso e do primeiro teste. As seções finais trazem as conferências e os cálculos. Quem só quer construir pode ir da lista de compras da <a href="#p04">P-04</a> direto para o guia da <a href="#p09">P-09</a>.</p>
<p>Os capítulos vão de P-01 a P-11 e os desenhos, de folha 01 a folha 09, com os códigos {sheets.PREFIX}-01 a {sheets.PREFIX}-09. As duas numerações são independentes, e cada capítulo indica as folhas que usa. {GEO["revision"]} é a revisão atual do projeto. Este documento é completo e não depende de versões anteriores.</p>
<h3>Vocabulário</h3>
<div class="table"><table class="wrap"><thead><tr><th scope="col">Termo</th><th scope="col">Significado neste projeto</th></tr></thead><tbody>
<tr><td>Matriz</td><td>a placa gravada (linóleo, madeira ou MDF) que recebe a tinta</td></tr>
<tr><td>Estampa</td><td>a folha já impressa</td></tr>
<tr><td>Prensada</td><td>um aperto da prensa</td></tr>
<tr><td>Prato</td><td>o bloco que desce e aperta o papel contra a matriz</td></tr>
<tr><td>Berço</td><td>a base da prensa, sobre a qual a matriz fica apoiada</td></tr>
<tr><td>Longarinas</td><td>as duas peças compridas das laterais do berço</td></tr>
<tr><td>Torres</td><td>as duas chapas verticais que seguram o pivô da alavanca</td></tr>
<tr><td>Pivô</td><td>o ponto em torno do qual a alavanca gira, formado pelos dois pinos L, um em cada torre</td></tr>
<tr><td>Eixo K</td><td>a barra de aço que atravessa o prato e os dois braços; por ela a alavanca empurra o prato</td></tr>
<tr><td>Cabeçote</td><td>a parte de trás da prensa, onde ficam as torres, o pivô e o prato</td></tr>
<tr><td>Bandeja</td><td>a chapa fina que leva a matriz, o papel e o feltro para baixo do prato</td></tr>
<tr><td>Registro</td><td>os encostos que põem a matriz e o papel sempre no mesmo lugar</td></tr>
<tr><td>Pilha</td><td>tudo o que fica entre o berço e o prato na hora do aperto: bandeja, matriz, papel, feltro e calços</td></tr>
<tr><td>Calço</td><td>chapa que completa a altura da pilha</td></tr>
<tr><td>Forro</td><td>o material macio entre o prato e o papel; aqui, um feltro de lã</td></tr>
</tbody></table></div>
<div class="table"><table class="wrap"><thead><tr><th scope="col">Termo técnico</th><th scope="col">Significado</th></tr></thead><tbody>
<tr><td>De pé</td><td>apoiada na aresta, com as faces na vertical (também se diz de cutelo); é a posição das lâminas do prato e das travessas do berço</td></tr>
<tr><td>Linóleo solto</td><td>placa de linóleo sem base de madeira, com cerca de 3 mm</td></tr>
<tr><td>Altura tipográfica</td><td>23,3 mm, a altura dos tipos e clichês de tipografia</td></tr>
<tr><td>Broca chata</td><td>broca de madeira em forma de pá, para furos largos</td></tr>
<tr><td>Barra trefilada</td><td>barra de aço de superfície lisa e medida precisa</td></tr>
<tr><td>Escarear</td><td>alargar a boca de um furo para a cabeça do parafuso ficar embutida</td></tr>
<tr><td>kgf</td><td>quilograma-força: a força que o peso de 1 kg exerce</td></tr>
<tr><td>Limite de cálculo</td><td>a resistência do material já reduzida pelos coeficientes de segurança; os resultados das contas aparecem como porcentagem desse limite</td></tr>
</tbody></table></div>
<h3>Pranchas</h3>
<p>As pranchas são nove folhas A4 em pé. Cada uma tem quadro e legenda, com título, escala, número do desenho, material, quantidade e tolerância geral. As vistas seguem o <strong>1º diedro</strong>, usado no Brasil: a vista de cima fica <em>abaixo</em> da vista principal, e a vista da esquerda, <em>à direita</em> dela. Cada desenho está na escala indicada na legenda, e a régua de 50 mm no canto permite conferir se a folha foi impressa sem redução. Mesmo assim, fabrique pelas cotas e nunca medindo o desenho. Todas as medidas estão em milímetros.</p>
<p>Três eixos localizam as peças no conjunto. X corre de trás para a frente; a frente é o lado da empunhadura, onde fica quem opera. Y corre da esquerda para a direita de quem opera, e Z, da bancada para cima. A origem fica na ponta de trás das longarinas, na face de fora da torre esquerda. As peças são identificadas por letras maiúsculas (os balões da folha 01), os furos por D1, D2, H1, H2 e F1, e os parafusos por W1 a W4.</p>
<div class="table"><table><thead><tr><th scope="col">Linha</th><th scope="col">Uso nas pranchas</th></tr></thead><tbody>
<tr><td>{line_sample("k")} contínua larga 0,5</td><td>arestas e contornos visíveis</td></tr>
<tr><td>{line_sample("n")} contínua estreita 0,25</td><td>cotas, linhas auxiliares, chamadas, balões e hachuras</td></tr>
<tr><td>{line_sample("h")} tracejada estreita</td><td>arestas escondidas</td></tr>
<tr><td>{line_sample("c")} traço e ponto estreita</td><td>linhas de centro e eixos de simetria</td></tr>
<tr><td>{line_sample("p")} traço e dois pontos</td><td>peça vizinha, outra posição da alavanca, contorno da matriz e do papel</td></tr>
</tbody></table></div>
<p class="small">A apresentação das pranchas segue as normas brasileiras de desenho técnico: NBR 10068 e NBR 10582 (folha, margens e legenda), NBR 10067 e <a href="https://www.iso.org/standard/11502.html">ISO 5456-2</a> (vistas no 1º diedro), NBR 8403 (linhas), NBR 10126 e <a href="https://www.iso.org/standard/64007.html">ISO 129-1</a> (cotas), NBR 8196 (escalas), NBR 8402 (letras) e NBR 13272 e 13273 (lista de peças). Elas tratam só da apresentação do desenho; a prensa não segue norma de produto.</p>
</section>

<section class="sheet" id="p01"><div class="panel"><b>P-01 / Visão geral</b><span>o que é · como funciona · números</span></div><h2>Visão geral</h2>
<p>Na gravura em relevo, como a linoleogravura e a xilogravura, a tinta fica nas partes altas da matriz e passa para o papel quando os dois são apertados um contra o outro. Sem prensa, o aperto é feito esfregando o verso do papel com uma colher, o que cansa e dificilmente dá uma cor uniforme. Esta prensa faz o mesmo aperto com um movimento da alavanca.</p>
<p>Ela imprime uma matriz de até A5 (210 × 148 mm), em papel de até A4, numa prensada só. Com {NUM["mao"]} kgf na empunhadura, o prato aperta a matriz com cerca de {NUM["P"]} kgf, o que dá {NUM["p"]} kgf/cm² em média sobre um A5.</p>
<h3>Como funciona</h3>
<ul>
<li><strong>Alavanca.</strong> Dois braços de 880 mm giram em pinos de aço presos às torres. O eixo que carrega o prato fica a 40 mm do pivô e as mãos, a 800 mm, de modo que a força das mãos chega ao prato multiplicada por vinte.</li>
<li><strong>Prato.</strong> Bloco de 240 × 180 mm que, pendurado no eixo, desce sobre o papel. É feito de dez lâminas de compensado coladas de pé, para não vergar.</li>
<li><strong>Berço.</strong> É a base. Sob o prato, sete travessas de pé recebem a força e a passam às longarinas, as duas peças compridas das laterais.</li>
<li><strong>Torres.</strong> Duas chapas verticais, coladas por fora das longarinas, seguram o pivô. A força que o prato faz para baixo volta por elas para cima, e a bancada recebe só o peso da prensa e a força das mãos.</li>
<li><strong>Bandeja.</strong> Chapa fina de MDF sobre a qual se arrumam a matriz, o papel e o feltro, na frente do prato. Depois de carregada, ela desliza até um batente, já sob o prato.</li>
</ul>
<h3>Em números</h3>
<div class="table"><table class="wrap"><tbody>
<tr><td>Força no prato</td><td>cerca de {NUM["P15"]}, {NUM["P"]} e {NUM["P40"]} kgf com 15, {NUM["mao"]} e 40 kgf na empunhadura</td></tr>
<tr><td>Matriz e papel</td><td>matriz de até 210 × 148 mm, com 3 a 23 mm de altura; papel de até A4</td></tr>
<tr><td>Tamanho</td><td>970 mm de comprimento, 300 mm de largura (450 mm na empunhadura) e 380 mm de altura com a alavanca abaixada; cerca de {NUM["altura_aberta"]} mm de altura com ela aberta</td></tr>
<tr><td>Peso</td><td>cerca de {NUM["massa"]} kg</td></tr>
<tr><td>Madeira</td><td>{n_pecas} retângulos de compensado de 18 mm, que cabem em meia chapa (1600 × 1100 mm)</td></tr>
<tr><td>Outros materiais</td><td>MDF para a bandeja e os calços, uma barra redonda de aço de 3/4 pol., {N_PARAF} parafusos de madeira, cola e um feltro de lã</td></tr>
<tr><td>Ferramentas</td><td>furadeira, uma broca chata de 3/4 pol., serra de arco, lima e chave de fenda</td></tr>
</tbody></table></div>
<p class="call"><strong>Projeto calculado e ainda não ensaiado.</strong> As contas e a simulação indicam que nenhuma peça chega ao limite com até 40 kgf nas mãos, mas nenhum protótipo foi posto à prova. Faça o primeiro teste da <a href="#p11">P-11</a> antes de apertar com força. Não alongue a empunhadura com um cano e não se pendure nela.</p>
</section>

<section class="sheet" id="p02"><div class="panel"><b>P-02 / Decisões</b><span>escolhas do projeto e seus motivos</span></div><h2>Decisões de projeto</h2>
<p>O projeto partiu de três exigências: imprimir uma matriz A5 inteira numa prensada só, ser fácil de usar e poder ser construído em casa, com ferramentas comuns e sem peças de madeira torneadas ou curvas. Esta seção explica as escolhas feitas para atendê-las e, quando havia alternativa, por que ela foi descartada.</p>
<h3>Força de impressão</h3>
<p>A força necessária para imprimir um A5 não está tabelada, e os fabricantes de prensas não costumam publicar a força no prato. O dado medido mais próximo vem de um <a href="https://briarpress.org/9067">fórum de tipografia</a>: uma prensa escolar de linóleo trabalha com menos de 200 lb (90 kgf) ao todo, cerca de 8 psi (0,56 kgf/cm²) num bloco de 4 × 6 pol. No mesmo relato, a tipografia com tipos de metal pede de 150 a 400 psi (10 a 28 kgf/cm²) sobre a área entintada. A prensa de alavanca <a href="https://www.cowlingandwilcox.com/printmaking/32783-abig-hand-lever-printing-press">Abig A4</a>, vendida pronta, declara 40 kgf de força máxima na mão, sem informar a força no prato. Prensas escolares montadas com macaco de garrafa usam <a href="https://theartofeducation.edu/2022/09/sep-no-printing-press-no-problem-how-to-build-a-bottle-jack-press/">macacos com capacidade de 3 a 6 t</a>.</p>
<p>Esses dados não fecham um valor. O projeto toma a prensa escolar como piso e adota de duas a cinco vezes a pressão dela, de 1 a 3 kgf/cm². Num A5, que tem 311 cm², isso corresponde a uma faixa de <strong>300 a 1000 kgf</strong>, com um forro macio sobre o papel. A faixa é uma estimativa de projeto, sem medição que a confirme. Por esse motivo a prensa foi dimensionada para trabalhar com 500 kgf e suportar 800 kgf, e a <a href="#p11">P-11</a> ensina a medir a força de que cada matriz precisa.</p>
<h3>Alavanca simples</h3>
<div class="table"><table class="wrap"><thead><tr><th scope="col">Mecanismo</th><th scope="col">Força num A5</th><th scope="col">No uso</th><th scope="col">Para construir em casa</th></tr></thead><tbody>
<tr><td><strong>Alavanca simples de 20 para 1 (adotada)</strong></td><td>de {NUM["P15"]} a {NUM["P40"]} kgf, conforme a força das mãos</td><td>um movimento por estampa; a força é sentida na mão</td><td>retângulos de compensado e 21 furos iguais</td></tr>
<tr><td>Fuso central, como nas prensas de encadernação</td><td>900 kgf ou mais (a QuikNip declara 2000 lb)</td><td>lento: várias voltas a cada estampa</td><td>fuso e porca grossos, difíceis de alinhar</td></tr>
<tr><td>Macaco hidráulico de garrafa</td><td>2 t ou mais</td><td>lento: é preciso bombear e depois aliviar; a força não é sentida</td><td>simples, mas a estrutura tem de suportar a força máxima do macaco</td></tr>
<tr><td>Excêntrico ou joelho</td><td>alta só no fim do curso</td><td>rápido, mas muito sensível à altura da matriz</td><td>peças curvas e ajuste fino</td></tr>
<tr><td>Rolete que percorre a matriz</td><td>concentrada numa faixa estreita</td><td>várias passadas a cada estampa</td><td>o rolete precisa ser torneado</td></tr>
</tbody></table></div>
<p>A alavanca simples foi adotada por dar a força necessária num movimento só e por ser construída apenas com retângulos de madeira e furos. Como a força é sentida na mão, ela pode ser dosada e repetida de uma estampa para outra.</p>
<h3>Relação de 20 para 1</h3>
<p>A força de trabalho adotada é de {NUM["mao"]} kgf, um empurrão firme com as duas mãos, que pode ser repetido muitas vezes. O valor é uma referência de projeto e não vem de medição. O teto de uso é de 40 kgf, o mesmo que a Abig declara para a sua prensa. Para {NUM["mao"]} kgf chegarem a {NUM["P"]} kgf, a alavanca tem de multiplicar a força por vinte.</p>
<p>O braço curto mede 40 mm, a menor distância que deixa madeira suficiente entre dois furos de 19 mm num braço de 90 mm de largura: sobram 21 mm entre eles. O braço longo, de 800 mm, é vinte vezes isso.</p>
<p>Uma relação maior daria mais força, mas gastaria mais curso. Com {NUM["mao"]} kgf nas mãos a prensa cede cerca de {n(CURSO25 / AL["relacao_ideal"], 1)} mm, somando o feltro, os pinos e a madeira, e a empunhadura precisa descer vinte vezes isso, cerca de {n(CURSO25, 0)} mm, só para compensar. Entre a horizontal e o ponto em que os braços encostam nas longarinas há {n(800 * math.sin(math.radians(-th_min)), 0)} mm de curso na empunhadura. Com 30 para 1, a compensação tomaria cerca de {n(CURSO25 * 1.5, 0)} mm, e sobraria pouca margem para matrizes de alturas diferentes. Com uma relação menor, {NUM["mao"]} kgf não chegariam a 500 kgf.</p>
<h3>Prato pendurado</h3>
<p>O prato fica pendurado no eixo K, sem ligação rígida com a alavanca, e se assenta sobre a pilha sem regulagem de paralelismo. O eixo descreve um arco de 40 mm de raio em torno do pivô. Com a alavanca na horizontal, esse arco é vertical e o prato desce reto, sem arrastar o papel. Por esse motivo a prensa aperta sempre com a alavanca perto da horizontal, e a altura da pilha é acertada para 36 mm.</p>
<h3>Prato de lâminas de pé</h3>
<p>Uma chapa de compensado deitada cede por cisalhamento entre as folhas de madeira que a formam, e a pressão sobre a matriz sairia desigual. Esse cisalhamento entre folhas, chamado rolante, é o ponto fraco do compensado: o módulo de rigidez fica entre {n(PLY["G_rolante"][0], 0)} e {n(PLY["G_rolante"][1], 0)} MPa, conforme a chapa. Com as lâminas de pé, o mesmo esforço atua no plano das folhas, onde o módulo é de cerca de {n(PLY["G_plano"], 0)} MPa. O bloco de dez lâminas de pé, coladas face a face, com 110 mm de altura, é de {n(PLY["G_plano"] / PLY["G_rolante"][1], 0)} a {n(PLY["G_plano"] / PLY["G_rolante"][0], 0)} vezes mais rígido que um bloco da mesma altura feito de chapas deitadas. Na simulação, com o feltro, a pressão sobre um A5 fica entre {pct(A5F["min"])} % e {pct(A5F["max"])} % da média.</p>
<p>As dez lâminas são iguais e furadas com um gabarito, e o eixo de aço as alinha durante a colagem. O prato mede 240 × 180 mm, cerca de 15 mm a mais que o A5 de cada lado, para a matriz não precisar ficar exatamente centrada.</p>
<h3>Berço e torres</h3>
<p>Como no prato, a madeira do berço trabalha de pé. Debaixo do prato, sete travessas, uma a cada 36 mm, recebem a força e a levam às longarinas. As torres são coladas por fora das longarinas, numa face de 260 × 100 mm, e nelas ficam os pinos do pivô. A força percorre um circuito fechado dentro da prensa, que passa pelo prato, pelo berço, pelas longarinas, pelas torres, pelo pivô e pela alavanca. A bancada recebe só o peso da prensa e a força das mãos.</p>
<p>Cada torre tem uma camada só, de 18 mm. Dobrar as torres pediria mais duas peças de 380 × 260 mm, que não cabem na sobra da meia chapa, e pelas contas uma camada basta: a torre chega a {pct(VER["T_mef"]["U800"])} % do limite de cálculo com 800 kgf no prato. O preço é o curso da empunhadura. O pino do pivô, apoiado numa torre fina e de um lado só, se inclina um pouco no furo e responde por cerca de metade desse curso.</p>
<h3>Retângulos de compensado de 18 mm</h3>
<p>Todos os cortes são retos e em esquadro, e podem ser pedidos na loja onde a chapa é comprada. O projeto não tem encaixes, rasgos, cortes curvos nem peças torneadas. Onde seria preciso madeira mais grossa (nos braços, na empunhadura e no encosto), duas camadas são coladas. As {n_pecas} peças cabem em meia chapa, de 1600 × 1100 mm.</p>
<p>O compensado foi preferido ao MDF nas peças que recebem força porque resiste melhor à flexão e segura melhor os parafusos nas bordas. O MDF ficou nas peças que só trabalham comprimidas, a bandeja e os calços. A espessura de 18 mm é comum nas lojas e, em duas camadas, dá os 36 mm dos braços.</p>
<h3>Um diâmetro de furo e uma barra de aço</h3>
<p>Os 21 furos são feitos com a mesma broca chata de 3/4 pol. (19 mm). O aço é uma barra redonda trefilada de 3/4 pol., que já vem lisa e na medida. Ela é serrada em três pedaços: o eixo do prato e os dois pinos do pivô. O projeto não usa rosca, solda nem usinagem. Os pinos não têm cabeça; uma arruela larga parafusada na torre cobre a ponta de cada um e impede que saiam.</p>
<h3>Cola e parafusos</h3>
<p>As juntas que transmitem força são coladas. Os parafusos apertam as peças enquanto a cola seca, o que dispensa grampos, e continuam ali como segurança. Pelas contas, com 800 kgf no prato a cola entre a torre e a longarina trabalha a {pct(VER["J_cola"]["U800"])} % do limite de cálculo; os parafusos sozinhos, sem cola, trabalhariam a {pct(VER["J_parafusos"]["U800"])} %.</p>
<h3>Bandeja com registro</h3>
<p>Arrumar a matriz, o papel e o feltro debaixo do prato seria incômodo e poria as mãos onde o prato desce. O tampo do berço avança à frente do prato e serve de mesa: a bandeja é carregada ali e depois empurrada até o batente. As tiras de registro coladas na bandeja encostam a matriz e o papel sempre no mesmo lugar, e a estampa sai na mesma posição em todas as folhas.</p>
<h3>Calços sob o prato</h3>
<p>As matrizes têm alturas diferentes, de 3 mm (linóleo solto) a 23 mm (altura tipográfica), e a prensa aperta sempre com a alavanca perto da horizontal. A diferença é compensada com três chapas de MDF, de 18, 6 e 3 mm, combinadas conforme a matriz. Elas ficam presas sob o prato. Sob a bandeja, os calços a levantariam acima do batente, que deixaria de pará-la. Presos ao prato, sobem com ele e não precisam ser arrumados a cada estampa. Um parafuso de regulagem faria o mesmo trabalho, mas pediria rosca e peças de metal sob medida.</p>
<h3>Feltro</h3>
<p>Uma matriz gravada à mão nunca é perfeitamente plana, e o compensado também tem irregularidades. O feltro de lã de 3 mm absorve essas diferenças. Na simulação, a menor pressão sobre um A5 é de {pct(A5F["min"])} % da média com o feltro e cai para {pct(A5S["min"])} % sem forro. Por isso o feltro entra na lista de materiais como parte da prensa.</p>
<h3>Alavanca que fica aberta</h3>
<p>Aberta, a alavanca passa {n(th_open - 90, 0)}° da vertical e se apoia no encosto E. O próprio peso a mantém nessa posição, e as duas mãos ficam livres para trocar o papel. O prato sobe {n(off_open["dZ"], 0)} mm, o que dá passagem à bandeja com a pilha. Menos de 1 kgf basta para trazer a alavanca de volta.</p>
<h3>Prensa solta na bancada</h3>
<p>As longarinas terminam 100 mm antes da empunhadura. Com esse apoio, a prensa só tombaria para a frente com cerca de {n(US["F_tombamento_kgf"], 0)} kgf nas mãos, mais que o dobro do teto de uso. Como não é parafusada à bancada, pode ser guardada e levada de um lugar a outro.</p>
<h3>Limite de uso</h3>
<p>A peça mais exigida é o eixo K, de aço, que trabalha em flexão: {pct(VER["K_flexao"]["U500"])} % do limite de cálculo com 500 kgf no prato e {pct(VER["K_flexao"]["U800"])} % com 800 kgf. Logo depois vêm os braços e as torres, junto aos furos, com {pct(VER["B_mef"]["U800"])} % e {pct(VER["T_mef"]["U800"])} % em 800 kgf. Todas as peças foram dimensionadas para ficar abaixo de 100 % com 800 kgf no prato, o que corresponde ao teto de 40 kgf nas mãos.</p>
</section>

<section class="sheet" id="p03"><div class="panel"><b>P-03 / Conjunto</b><span>folhas 01 a 03</span></div><h2>Conjunto e cortes do cabeçote</h2>
<p>A folha 01 mostra a prensa inteira e traz a lista de peças. As folhas 02 e 03 mostram o cabeçote cortado ao meio, no comprimento e na largura. Nesses cortes se vê o caminho da força: da alavanca para o prato, do prato para o berço e de volta pelas torres.</p>
{folha("f01")}{folha("f02")}{folha("f03")}
</section>

<section class="sheet" id="p04"><div class="panel"><b>P-04 / Cortes e compras</b><span>folha 04 · meia chapa</span></div><h2>Lista de corte e compras</h2>
<div class="table"><table><thead><tr><th scope="col">Peça</th><th scope="col">Nome</th><th class="num" scope="col">Qt.</th><th class="num" scope="col">Comprimento × largura</th><th class="num" scope="col">Folha</th></tr></thead><tbody>{corte_rows}</tbody></table></div>
<p class="small">Peças de compensado de 18 mm, com as medidas finais em mm. São {n_pecas} peças, que somam {n(area_m2, 2)} m². O plano de corte da folha 04 acomoda todas em meia chapa de 1600 × 1100, já contando 3 mm de perda da serra entre uma peça e outra.</p>
<p><strong>Compensado:</strong> naval ou multilaminado de 18 mm, plano e sem empeno. Leve a folha 04 à loja e peça todos os cortes. Mais importante que a medida exata é que as peças de mesmo nome saiam iguais entre si; para isso, as de mesma largura devem ser cortadas sem mexer na regulagem da serra. Mantenha a posição das peças no plano de corte, para que os veios da lâmina de fora corram no comprimento dos braços e das longarinas. Traga também as sobras da chapa: elas servem de apoio na hora de furar, e uma delas, com 240 × 180 mm ou menos, apoia o prato na montagem.</p>
<div class="table"><table><thead><tr><th scope="col">Peça</th><th scope="col">MDF, comprado à parte</th><th class="num" scope="col">Qt.</th><th class="num" scope="col">Medida</th></tr></thead><tbody>{mdf_rows}</tbody></table></div>
<p class="small">As peças de MDF também saem cortadas da loja. Para as tiras de registro, leve a folha 09, que traz a medida de cada uma.</p>
<div class="table"><table class="wrap"><thead><tr><th scope="col">Item</th><th scope="col">Ferragens e materiais</th><th class="num" scope="col">Qt.</th><th scope="col">Uso</th></tr></thead><tbody>{ferr_rows}</tbody></table></div>
<p><strong>Ferramentas:</strong> furadeira, broca chata de 3/4 pol., broca de 3 mm da série longa (100 mm de comprimento) para os furos-guia dos parafusos, escareador, chave de fenda, manual ou parafusadeira, com a ponta do tipo da cabeça dos parafusos (quase sempre Phillips, em cruz), serra de arco e lima para a barra de aço, lixa, esquadro de carpinteiro (o de metal, em L), régua, trena, dois grampos e óculos de proteção. Os grampos são os de marceneiro, em C ou do tipo sargento, com 100 mm de abertura ou mais. Eles prendem as peças na bancada na hora de furar; nas colagens, quase sempre os próprios parafusos seguram as peças enquanto a cola seca. O escareador é uma ponta que vai na furadeira e abre a boca do furo em cone, para a cabeça do parafuso. A broca tem de ser longa porque o furo-guia dos parafusos de 70 mm chega a 60 mm de fundo, e a broca comum de 3 mm não fura mais que 35 mm. De casa vêm ainda lápis, caneta, fita adesiva, um pano, linha de costura, 3 m de corda, papelão, um plástico para forrar a mesa, um peso de alguns quilos e livros ou revistas para uma pilha de 79 mm.</p>
{folha("f04")}
</section>

<section class="sheet" id="p05"><div class="panel"><b>P-05 / Berço e torres</b><span>folhas 05 e 06</span></div><h2>Berço e torres</h2>
<p>O berço é a base da prensa. É formado pelas duas longarinas A, pelas onze travessas B e pelo tampo C. As torres D são coladas por fora das longarinas e ligadas uma à outra, no alto, pelo encosto E. A folha 05 traz as posições das travessas e dos parafusos do tampo, e a folha 06, os furos e os parafusos das torres. A construção está nos passos 03 e 06 a 09 do <a href="#p09">guia de montagem</a>.</p>
<p class="call"><strong>Cola na torre:</strong> a junta entre a torre e a longarina segura a força da prensada. A cola tem de cobrir toda a face de contato, e os parafusos servem para apertá-la enquanto seca.</p>
{folha("f05")}{folha("f06")}
</section>

<section class="sheet" id="p06"><div class="panel"><b>P-06 / Prato</b><span>folha 07</span></div><h2>Prato</h2>
<p>O prato é um bloco de dez lâminas F coladas de pé, com a face G colada por baixo. A folha 07 traz a posição do furo F1 e dos parafusos que seguram as lâminas durante a colagem. A construção está nos passos 05 e 10 a 12 do <a href="#p09">guia de montagem</a>.</p>
<p>O bloco pronto mede 240 × 180 × 128 mm e pesa cerca de {NUM["massa_prato"]} kg. A face G tem de ficar plana e paralela ao eixo. Junto com a distância entre os furos H1 e H2 dos braços, é o que mais pede cuidado no projeto, e colar o bloco sobre uma superfície plana é a maneira mais simples de acertar.</p>
{folha("f07")}
</section>

<section class="sheet" id="p07"><div class="panel"><b>P-07 / Alavanca</b><span>folha 08</span></div><h2>Alavanca e aço</h2>
<p>A alavanca tem dois braços, cada um feito de duas camadas H coladas, ligados pela travessa I e pela empunhadura J. O aço é uma barra só, serrada em três pedaços: o eixo K e os dois pinos L. A folha 08 traz os furos H1 e H2 e os cortes da barra. A construção está nos passos 02, 04 e 13 a 15 do <a href="#p09">guia de montagem</a>.</p>
<p>O eixo e os pinos têm de girar com a mão nos furos dos braços e das torres. Se agarrarem, alargue o furo com uma lixa enrolada num lápis.</p>
<p>A distância entre as faces de dentro dos braços tem de ser 2 mm maior que a largura do prato pronto. Meça o prato antes de fixar a travessa I. Se ela for mais curta que essa conta, peça outra na medida certa; se passar dela em mais de 2 mm, lixe as pontas.</p>
{folha("f08")}
</section>

<section class="sheet" id="p08"><div class="panel"><b>P-08 / Bandeja</b><span>folha 09 · registro e calços</span></div><h2>Bandeja, registro e calços</h2>
<p>A bandeja P leva a matriz, o papel e o feltro para baixo do prato. As tiras S coladas nela fazem o registro: duas servem de encosto para a matriz A5 e outras duas, mais atrás e mais para o lado, para o papel A4. Assim a estampa sai sempre no mesmo lugar da folha. Matrizes menores vão encostadas no mesmo canto; se preferir, cole outras tiras para elas.</p>
<p>A colagem das tiras está no passo 16 do <a href="#p09">guia de montagem</a>. As tiras da matriz ficam sob o prato e têm de ser mais baixas que ela: MDF de 3 mm ou, para linóleo solto, papelão de 2 mm. As tiras do papel ficam fora da área do prato e podem ser mais altas. Para matrizes de 9 mm ou mais, cole retalhos sobre elas até ficarem 1 a 2 mm abaixo da face da matriz, para o papel encostar sem dobrar.</p>
<p>Os calços Q são chapas de MDF do tamanho da face do prato. Prenda sob a face G, com fita dupla-face fina, os que a matriz pedir. Eles sobem e descem com o prato e só precisam ser trocados quando muda a altura da matriz. Quem preferir pode deixá-los soltos sobre o feltro.</p>
<p>Com a alavanca na horizontal, o vão entre o tampo e o prato é de 36 mm. De baixo para cima, a pilha é formada pela bandeja (6 mm), pela matriz, pelo papel, pelo feltro (3 mm) e pelos calços. Escolha os calços de modo que ela some perto de 36 mm:</p>
<div class="table"><table><thead><tr><th scope="col">Matriz</th><th class="num" scope="col">Altura</th><th class="num" scope="col">Calços</th><th class="num" scope="col">Pilha</th></tr></thead><tbody>{pilha_rows}</tbody></table></div>
<p class="small">Medidas em mm. A prensa aceita pilhas de {n(GEO["stack"]["window"][0], 0)} a {n(GEO["stack"]["window"][1], 0)} mm. Com menos, os braços encostam no topo das longarinas antes de apertar; com mais, a alavanca fica alta demais para empurrar. Para apertar com a força máxima, de 40 kgf nas mãos, a pilha precisa ter pelo menos {n(US["pilha_min"]["800"]["pilha_min"], 0)} mm.</p>
{folha("f09")}
</section>

<section class="sheet" id="p09"><div class="panel"><b>P-09 / Guia de montagem</b><span>{N_PASSOS} passos ilustrados · 6 etapas</span></div><h2>Guia de montagem</h2>
<p>O guia leva das peças cortadas à prensa pronta em {N_PASSOS} passos, divididos em seis etapas. Os passos estão na ordem em que devem ser feitos, porque alguns dependem de peças prontas em passos anteriores: os pedaços da barra de aço, por exemplo, alinham as colagens do prato e dos braços. Para começar é preciso ter em mãos as peças, as ferragens e as ferramentas da <a href="#p04">P-04</a>.</p>
<h3>Como ler as figuras</h3>
<p>Cada passo traz uma figura, a lista numerada do que fazer e, ao lado, o que entra nele. As peças do passo aparecem na cor da madeira, afastadas do lugar, e as setas mostram para onde vão. O que já foi montado aparece em cinza. As letras são as mesmas da lista de corte e das pranchas. Os esquemas de linha trazem as medidas, em milímetros.</p>
{LEGENDA}
<h3>Antes de começar</h3>
<ul>
<li><strong>Mesa plana.</strong> Monte sobre uma mesa ou bancada plana. O berço e o prato são colados apoiados nela e saem tão planos quanto ela for.</li>
<li><strong>Cola.</strong> Espalhe uma camada fina de cola de madeira em toda a área de contato, junte as peças e limpe com um pano úmido o que escorrer. Antes de forçar uma junta, espere o tempo de secagem indicado na embalagem.</li>
<li><strong>Parafusos.</strong> Antes de cada parafuso, faça um furo-guia de 3 mm, atravessando a primeira peça e entrando na segunda até perto do comprimento do parafuso. Sem ele o compensado pode rachar, principalmente perto das bordas. Depois alargue a boca do furo com o escareador, para a cabeça ficar rente à madeira. Enquanto o parafuso entra, aperte uma peça contra a outra, com a mão ou com um grampo, para não ficar fresta entre elas.</li>
<li><strong>Furos largos.</strong> Os furos de 3/4 pol. são feitos com a broca chata, sempre com uma sobra de madeira debaixo da peça. Sem esse apoio, a broca lasca a madeira ao sair do outro lado.</li>
<li><strong>Ordem.</strong> As etapas 2 e 3 podem ser feitas ao mesmo tempo, uma enquanto a cola da outra seca; só o último item do passo 12 pede o berço pronto. A etapa 4 vem depois da 3, porque usa o eixo K para alinhar os braços e depende da medida do prato pronto. A etapa 5 pode ser feita a qualquer momento, e a etapa 6 só começa com tudo seco.</li>
</ul>
{GUIA}
</section>

<section class="sheet" id="p10"><div class="panel"><b>P-10 / Uso</b><span>8 passos</span></div><h2>Uma impressão</h2>
<ol>
<li>Abra a alavanca até o encosto; ela fica aberta sozinha. Puxe a bandeja para a frente e encoste a matriz, já entintada, nas tiras de registro.</li>
<li>Deite o papel sobre a matriz, encostado nas tiras dele.</li>
<li>Cubra com o feltro.</li>
<li>Empurre a bandeja até o batente.</li>
<li>Segure um dos braços, traga a alavanca para a frente e desça até o prato encostar. Passe as mãos para a empunhadura e aperte uma vez, com firmeza, por um ou dois segundos.</li>
<li>Leve a alavanca de volta ao encosto.</li>
<li>Puxe a bandeja e tire o feltro.</li>
<li>Levante o papel por um canto.</li>
</ol>
<p class="call"><strong>Segurança:</strong> solta no meio do caminho, a alavanca cai e fecha o prato. Só ponha as mãos sob o prato com a alavanca apoiada no encosto, e não deixe crianças sozinhas com a prensa.</p>
<p><strong>Se a estampa sair fraca:</strong> antes de pôr mais tinta, aperte com mais força. Se sair fraca só no centro ou só de um lado, veja a <a href="#p11">P-11</a>.</p>
</section>

<section class="sheet" id="p11"><div class="panel"><b>P-11 / Primeiro teste</b><span>4 passos · ajuste e medida da força</span></div><h2>Primeiro teste e ajuste</h2>
<ol>
<li><strong>A seco.</strong> Sem matriz, monte uma pilha de 36 mm: a bandeja, um retalho de 3 mm, o feltro e, sob o prato, os calços de 18 e 6 mm. Desça a alavanca; ela deve encostar perto da horizontal. Prenda uma balança de mala no meio da empunhadura e puxe por ela para baixo até marcar 10 kgf. Observe se algo estala, se alguma junta abre ou se alguma peça escorrega. Repita com 20 kgf.</li>
<li><strong>Altura.</strong> Com a matriz e os calços indicados na <a href="#p08">P-08</a>, a alavanca deve apertar entre a horizontal e uns 5° acima dela. Se ficar muito alta, troque um calço por outro mais fino. Se os braços baterem no topo das longarinas sem apertar, troque por um mais grosso.</li>
<li><strong>Primeira estampa.</strong> Imprima com a força de uma mão e depois com as duas, e compare o centro e os cantos. Se a estampa sair clara só no centro, ponha uma folha de papel entre a face G e o feltro, no meio. Se sair clara só de um lado, ponha uma tira de papel desse lado.</li>
<li><strong>Medida da força.</strong> Com a mesma balança, puxe a empunhadura para baixo até a estampa sair boa. Multiplique a leitura por {NUM["rel"]} e some {NUM["Fw"]} kgf, que é quanto o peso da alavanca e do prato já aperta sozinho. O resultado é a força no prato de que a sua matriz, a sua tinta e o seu papel precisam. Anote e compare com a faixa de 300 a 1000 kgf.</li>
</ol>
<p class="call"><strong>A prensa está aprovada</strong> quando saem duas estampas A5 seguidas, iguais do centro aos cantos, sem estalos nem folgas novas. Reaperte os parafusos depois das dez primeiras estampas.</p>
</section>

<section class="sheet" id="p3d"><div class="panel"><b>Modelo 3D</b><span>Blender · mesmas medidas das pranchas</span></div><h2>Imagens do modelo 3D</h2>
<p>O modelo 3D foi gerado a partir das mesmas medidas das pranchas, com os furos no lugar e as ferragens simplificadas. As imagens ajudam a entender o conjunto. Para fabricar, valem as pranchas.</p>
{video_html}
<h3>Vistas</h3>
{renders_html}
</section>

{validacao_html()}

<section class="sheet" id="esf"><div class="panel"><b>Simulação de esforços</b><span>pressão na matriz · aço · madeira</span></div><h2>Simulação de esforços</h2>
{esforcos_html(SIM)}
</section>

<section class="sheet" id="fontes" aria-labelledby="fontes-titulo">
<div class="panel"><b>Referências</b><span>força de impressão · projetos semelhantes</span></div>
<h2 id="fontes-titulo">Referências</h2>
<h3>Força de impressão</h3>
<ul>
<li><a href="https://briarpress.org/9067">Briar Press, “Pressure/Force (in PSI) of a Kelsey?”</a> (fórum, 2008): menos de 200 lb ao todo numa prensa escolar de linóleo, cerca de 8 psi num bloco de 4 × 6 pol.; em tipografia, de 150 a 400 psi sobre a área entintada.</li>
<li><a href="https://www.cowlingandwilcox.com/printmaking/32783-abig-hand-lever-printing-press">Abig, prensa de alavanca A4</a>: força máxima na mão de 40 kg; área de 21 × 30 cm; matrizes de 0 a 30 mm de altura.</li>
<li><a href="https://theartofeducation.edu/2022/09/sep-no-printing-press-no-problem-how-to-build-a-bottle-jack-press/">The Art of Education, prensa com macaco de garrafa</a> (2022): macaco de 3 a 6 t, para uso em sala de aula.</li>
<li><a href="https://www.johnnealbooks.com/product/quiknip-book-press">QuikNip, prensa de encadernação</a>: 2000 lb declaradas.</li>
</ul>
<h3>Outros projetos de prensa de alavanca</h3>
<ul>
<li><a href="https://www.livemaster.ru/topic/3815135-masterclass-15-shagov-po-sozdaniyu-derevyannogo-rychazhnogo-pressa-dlya-linogravyury">Oficina VR, prensa de alavanca de madeira para linogravura</a>: passo a passo em russo, com fotos de 15 etapas.</li>
<li><a href="https://www.atelierleman.com/fabrication-presse-pour-linogravure-pas-chere-v2/">Atelier LEMAN, prensa de linogravura v2</a>: relato de fabricação, com fotos.</li>
<li><a href="https://anais-siiepe.ufpel.edu.br/2024/LA_05045.pdf#page=2">UFPel, prensa manual para o ensino de gravura</a>: protótipo brasileiro, com lista de materiais e relato de testes.</li>
</ul>
<h3>Origem das medidas</h3>
<p>As medidas deste projeto são próprias e não foram tiradas dos projetos acima. Não misture medidas, furos ou ferragens de projetos diferentes. As normas citadas em “Como ler” tratam da apresentação do desenho e não são a origem das medidas.</p>
</section></main><footer><div class="shell"><p>© 2026 petro cardoso</p><p class="links"><span>prensa de alavanca · projeto de fabricação</span><a href="https://pitrol.dev/pt/">pitrol.dev</a></p></div></footer>
<script>
const root=document.documentElement,b=document.getElementById('theme');function set(v){{root.dataset.theme=v;b.setAttribute('aria-pressed',String(v==='light'));b.textContent=v==='dark'?'[light]':'[dark]'}}
set(root.dataset.theme==='light'?'light':'dark');
b.addEventListener('click',()=>{{const t=root.dataset.theme==='dark'?'light':'dark';set(t);try{{localStorage.setItem('theme',t)}}catch{{}}}});
document.getElementById('print').addEventListener('click',()=>window.print());
</script></body></html>"""


def folhas_no_fim(body):
    """Em cada seção, leva as folhas para depois do texto: na impressão o título
    e as notas ficam numa página e cada folha A4 na sua, sem página só com título."""
    def fix(m):
        sec = m.group(0)
        figs = re.findall(r'<figure class="folha".*?</figure>', sec, flags=re.S)
        if not figs:
            return sec
        for f in figs:
            sec = sec.replace(f, "", 1)
        return sec.replace("</section>", "".join(figs) + "</section>")
    return re.sub(r"<section .*?</section>", fix, body, flags=re.S)


def capitulos(body):
    """Seções no formato de capítulo do ~/petro: marcador na calha, título em caixa baixa,
    corpo recuado pela calha e a antiga faixa de identificação como linha de metadados."""
    def fix(m):
        sid, attrs, b, meta, h2a, t = m.groups()
        mk = re.match(r"P-(\d\d)", b)
        num = mk.group(1) if mk else ""
        pre = f"P-{num} · " if mk else ""
        return (f'<section class="chapter" id="{sid}"{attrs}><div class="chapter-heading">'
                f'<span class="chapter-marker" aria-hidden="true">{num}</span><h2{h2a}>{t[:1].lower() + t[1:]}</h2></div>'
                f'<div class="chapter-body"><p class="chapter-meta">{pre}{meta}</p>')
    pat = (r'<section class="sheet" id="([^"]+)"([^>]*)>\s*<div class="panel"><b>([^<]*)</b><span>([^<]*)</span></div>'
           r'\s*<h2([^>]*)>([^<]*)</h2>')
    n_sec = body.count("<section ")
    body, k = re.subn(pat, fix, body)
    assert k == n_sec and 'class="sheet"' not in body and 'class="panel"' not in body, (k, n_sec)
    return body.replace("</section>", "</div></section>")


BODY = capitulos(folhas_no_fim(BODY))

NL = chr(10)
SIM_TXT = json.dumps(SIM, ensure_ascii=False, separators=(",", ":"))
assert "</script" not in SIM_TXT and "</script" not in SIM_JS
BODY = BODY.replace("</body></html>", (
    '<script type="application/json" id="sim-data">' + SIM_TXT + "</script>" + NL
    + "<script>" + NL + SIM_JS + "</script></body></html>"), 1)

FAV = base64.b64encode((ROOT / "assets" / "favicon.svg").read_bytes()).decode("ascii")
# Tema como no blog: escuro por padrão; claro se escolhido ou se o sistema não pede escuro.
TEMA = ("<script>(()=>{try{const t=localStorage.getItem('theme'),r=document.documentElement;"
        "if(t==='light'||(t!=='dark'&&!matchMedia('(prefers-color-scheme: dark)').matches))r.dataset.theme='light'}catch(e){}})()</script>")
HTML = ('<!doctype html><html lang="pt-BR" data-theme="dark"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<meta name="color-scheme" content="dark light">'
        '<title>prensa de alavanca · projeto de fabricação · ~/petro</title>'
        f'<link rel="icon" type="image/svg+xml" href="data:image/svg+xml;base64,{FAV}">' + TEMA
        + "\n<style>\n" + fonts + CSS + "\n</style></head><body>" + BODY)

if __name__ == "__main__":      # tools/build_pdf.py importa este módulo para reaproveitar o conteúdo
    out = ROOT / "docs" / "index.html"
    out.write_text(HTML, encoding="utf-8", newline=chr(10))
    print(out, len(HTML))
