"""Edição impressa da Prensa de alavanca R3: um PDF A4 para imprimir e encadernar.

    python tools/build_pdf.py        ->  docs/prensa-de-alavanca-r3-projeto.pdf

Reaproveita o conteúdo de tools/build_html.py (mesmos textos, tabelas, pranchas e simulação)
e acrescenta o que só faz sentido no papel:
  - capa com carimbo, sumário com números de página e lista de pranchas, ficha do projeto;
  - margem de encadernação de 25 mm à esquerda em todas as páginas (impressão só na frente);
  - rodapé com numeração; as pranchas ocupam a página inteira, em escala real, sem rodapé;
  - o ciclo de impressão em nove quadros no lugar do vídeo;
  - remissões internas com a página entre colchetes e os endereços das referências por extenso;
  - contracapa com revisões e colofão; marcadores (bookmarks) e metadados no PDF.

Os nove quadros ficam em 3d/video/quadros/quadro-N.webp. Para refazer os oito primeiros:
    blender -b 3d/out/prensa-r3.blend -P 3d/scripts/anim.py --         --frames 18,80,119,174,260,327,404,471 --res 1200x1200 --samples 64         --cam 430,-80,480,-36,26,2300 --outdir build/sb/quadros
e converta para webp de 1000 × 1000. A câmera fixa de --cam mantém a prensa inteira no quadro,
mesmo com a alavanca aberta. O nono quadro (a prova pronta) é a imagem da matriz
(3d/out/matriz_tinta.png) invertida sobre uma folha na proporção do A4.

Os números de página do sumário vêm do próprio PDF: a primeira passada descobre a página de
cada destino pelos links internos, a segunda os escreve. Repete até a paginação estabilizar.
"""
import base64, pathlib, re, sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

import sheets  # noqa: E402

# títulos e escalas das pranchas, colhidos da própria legenda ao desenhar
PRANCHAS = {}
_tb = sheets.tb


def _tb_espia(part, scale, material, qty, num, **kw):
    PRANCHAS[num] = (part, scale)
    return _tb(part, scale, material, qty, num, **kw)


sheets.tb = _tb_espia
import build_html as B  # noqa: E402
import fitz  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

assert sorted(PRANCHAS) == list(range(1, 10)), PRANCHAS
n, NUM, GEO, SIM = B.n, B.NUM, B.GEO, B.SIM
REV, DATA, PREFIXO = GEO["revision"], GEO["date"], sheets.PREFIX
SAIDA = ROOT / "docs" / f"prensa-de-alavanca-{REV.lower()}-projeto.pdf"
TMP = ROOT / "build" / "edicao-impressa"
TMP.mkdir(parents=True, exist_ok=True)


def b64(p, mime):
    return f"data:{mime};base64," + base64.b64encode(pathlib.Path(p).read_bytes()).decode()


def caixa_baixa(t):
    """Título de legenda em caixa baixa, preservando as letras de peça (A, B, K...)."""
    t = re.sub(r"[A-Za-zÀ-ÿ]{2,}", lambda m: m.group(0).lower(), t)
    return re.sub(r"E (?=[a-zà-ÿ]{2,})", "e ", t)       # o "e" conjunção, não a peça E


# ------------------------------------------------------------------ conteúdo novo
A5 = B.PR["casos"]["feltro|A5|55"]
ELO = SIM["elo_mais_fraco"]
HW = B.HW
N_PARAF = sum(HW[k]["qty"] for k in ("W1", "W2", "W3", "W4"))
ACO_MM = 256 + 2 * 59

CAPA = f"""
<section class="ed-capa ed-front" id="capa">
<div class="ed-capa-top"><span class="ed-mark">~/petro</span><span>oficina · gravura · {PREFIXO}</span></div>
<div class="ed-capa-titulo">
<p class="ed-kicker">projeto de fabricação · revisão {REV}</p>
<h1>prensa de<br>alavanca</h1>
<p class="ed-lead">Prensa de bancada para gravura em relevo que imprime uma matriz A5 inteira numa prensada só.</p>
</div>
<figure class="ed-capa-img"><img src="{b64(ROOT / "3d" / "renders" / "render-aberta.webp", "image/webp")}" alt=""></figure>
<div class="ed-nums">
<div><b>20 : 1</b><span>alavanca simples, sem engrenagem nem fuso</span></div>
<div><b>≈ {NUM["P"]} kgf</b><span>no prato, com {NUM["mao"]} kgf na empunhadura</span></div>
<div><b>A5</b><span>matriz inteira numa prensada só, em papel de até A4</span></div>
<div><b>{B.n_pecas} peças</b><span>retângulos de compensado de 18 mm, em meia chapa</span></div>
</div>
<table class="ed-carimbo"><tbody>
<tr><td colspan="2"><small>título</small><b>prensa de alavanca · projeto de fabricação</b></td><td><small>documento nº</small><b>{PREFIXO}</b></td><td><small>revisão</small><b>{REV}</b></td></tr>
<tr><td colspan="2"><small>conteúdo</small><b>9 pranchas A4 · lista de corte · guia de montagem · uso · validação · simulação</b></td><td><small>data</small><b>{DATA}</b></td><td><small>formato</small><b>A4 · <span data-fill="npag">00</span> páginas</b></td></tr>
<tr><td colspan="2"><small>autor</small><b>petro cardoso</b></td><td><small>unidade</small><b>mm</b></td><td><small>projeção</small><b>1º diedro</b></td></tr>
</tbody></table>
</section>"""


def linha_toc(alvo, marca, titulo, meta):
    return (f'<li><a href="#{alvo}"><span class="m">{marca}</span><span class="t">{titulo}</span>'
            f'<span class="l"></span><span class="d">{meta}</span><span class="pg">00</span></a></li>')


SUMARIO = (
    '<section class="chapter ed-front" id="sumario"><div class="chapter-heading"><span class="chapter-marker"></span>'
    '<h2>sumário</h2></div><div class="chapter-body">'
    f'<p class="chapter-meta">revisão {REV} · {DATA}</p><ol class="ed-toc">'
    + linha_toc("ficha", "—", "ficha do projeto", "dados principais")
    + "".join(linha_toc(i, m, t, d) for i, m, t, d in B.TOC)
    + '</ol><h3>pranchas</h3><ol class="ed-toc">'
    + "".join(linha_toc(f"f{k:02d}", f"{PREFIXO}-{k:02d}", caixa_baixa(PRANCHAS[k][0]), f"escala {PRANCHAS[k][1]}")
              for k in sorted(PRANCHAS))
    + '</ol><p class="small">As pranchas ocupam a página inteira e não levam rodapé; '
      'a página delas entra na contagem.</p></div></section>')

FICHA_LINHAS = [
    ("Função", "imprimir uma matriz de gravura em relevo (linóleo ou madeira) de até 210 × 148 mm, em papel de até A4, numa prensada só"),
    ("Princípio", "alavanca simples de 20 para 1: o eixo do prato fica a 40 mm do pivô e as mãos, a 800 mm"),
    ("Força no prato", f'cerca de {NUM["P15"]}, {NUM["P"]} e {NUM["P40"]} kgf com 15, {NUM["mao"]} e 40 kgf na empunhadura'),
    ("Pressão num A5", f'{NUM["p"]} kgf/cm² em média com {NUM["mao"]} kgf nas mãos; com o feltro, de {n(A5["min"] * 100, 0)} % a {n(A5["max"] * 100, 0)} % da média em toda a matriz'),
    ("Matrizes", "de 3 a 23 mm de altura, com três calços de MDF presos sob o prato"),
    ("Tamanho", f'970 × 300 × 380 mm com a alavanca abaixada (450 mm de largura na empunhadura); cerca de {NUM["altura_aberta"]} mm de altura com ela aberta'),
    ("Peso", f'cerca de {NUM["massa"]} kg; não precisa ser presa à bancada'),
    ("Madeira", f'{B.n_pecas} retângulos de compensado de 18 mm, que cabem em meia chapa (1600 × 1100 mm)'),
    ("MDF e feltro", "bandeja de 6 mm, calços de 18, 6 e 3 mm, tiras de registro de 3 mm; feltro de lã de 3 mm"),
    ("Aço", f'uma barra redonda trefilada de 3/4 pol., serrada em três pedaços ({ACO_MM} mm ao todo)'),
    ("Furos", f'{GEO["design"]["furos"]["total"]}, todos feitos com a mesma broca chata de 3/4 pol.'),
    ("Parafusos", f'{N_PARAF} parafusos de madeira, de quatro medidas (lista na P-04)'),
    ("Ferramentas", "furadeira, broca chata de 3/4 pol., serra de arco, lima e chave de fenda"),
    ("Peça mais exigida", f'{B.nome_frase(ELO["nome"])}, com {n(ELO["U500"] * 100, 0)} % do limite de cálculo a 500 kgf no prato e {n(ELO["U800"] * 100, 0)} % a 800 kgf'),
    ("Revisão", f'{REV}, de {DATA}; o documento é completo e não depende de versões anteriores'),
]
FICHA = (
    '<section class="chapter ed-front" id="ficha"><div class="chapter-heading"><span class="chapter-marker"></span>'
    '<h2>ficha do projeto</h2></div><div class="chapter-body">'
    '<p class="chapter-meta">dados principais</p>'
    '<div class="table"><table class="ed-ficha"><tbody>'
    + "".join(f"<tr><td>{a}</td><td>{b}</td></tr>" for a, b in FICHA_LINHAS)
    + "</tbody></table></div></div></section>")

QUADROS = [
    ("1", "Alavanca no encosto; matriz entintada na bandeja"),
    ("2", "Papel sobre a matriz"),
    ("3", "Feltro por cima"),
    ("4", "Bandeja até o batente"),
    ("5", "Alavanca abaixada, um aperto"),
    ("6", "Alavanca de volta ao encosto"),
    ("7", "Bandeja para fora, feltro retirado"),
    ("8", "Papel levantado por um canto e virado"),
    ("", "A estampa pronta"),
]
STORYBOARD = (
    '<figure class="ed-sb"><h3>Os oito passos em quadros</h3><div class="ed-sb-grid">'
    + "".join(
        f'<div><img src="{b64(ROOT / "3d" / "video" / "quadros" / f"quadro-{i}.webp", "image/webp")}" alt="">'
        f'<p>{f"<b>{k}</b>" if k else ""}{t}</p></div>' for i, (k, t) in enumerate(QUADROS, 1))
    + "</div><figcaption>Quadros do modelo 3D, com a câmera parada. As ferragens estão simplificadas e as mãos não aparecem.</figcaption></figure>")

FIM = f"""
<section class="ed-fim ed-front" id="fim">
<div class="ed-fim-corpo">
<p class="ed-colofao">Composto em Space Mono e Inter. As pranchas, o modelo 3D e a simulação foram gerados a partir das mesmas medidas. As imagens foram feitas no Blender.</p>
<p class="ed-colofao">Revisão {REV} · {DATA}</p>
<p class="ed-fim-marca"><span class="ed-mark">petro cardoso</span><span>~/petro · pitrol.dev · © {DATA[:4]}</span></p>
</div>
</section>"""

# ------------------------------------------------------------------------ estilo
CSS = r"""
/* ===== edição impressa ===== */
@page{size:A4 portrait;margin:18mm 15mm 21mm 25mm;
 @bottom-left{content:"prensa de alavanca · projeto de fabricação";font:400 7pt "Space Mono",monospace;color:#555;vertical-align:top;padding-top:4mm}
 @bottom-right{content:counter(page);font:700 8pt "Space Mono",monospace;color:#111;vertical-align:top;padding-top:3.7mm;text-align:right}}
@page folha{size:A4 portrait;margin:0;@bottom-left{content:none}@bottom-right{content:none}}
@page capa{size:A4 portrait;margin:0;@bottom-left{content:none}@bottom-right{content:none}}
html,body{background:#fff}
body{font-size:10pt;line-height:1.55}
header,.hero,footer,nav.toc{display:none!important}
main,.shell{max-width:none;padding:0;margin:0}
.chapter{margin:0;padding:0;border:0;break-before:page}
.chapter-heading{display:grid;grid-template-columns:22mm minmax(0,1fr);column-gap:0;align-items:baseline;border-top:.7pt solid #111;padding-top:5mm;break-after:avoid}
.chapter-marker,.chapter-marker:empty{display:block;font:700 9pt/1.4 var(--mono);color:#111}
.chapter-heading h2{margin:0;font:700 19pt/1.15 var(--mono)}
.chapter-body{padding-left:22mm;margin-top:1.5mm}
.chapter-meta{margin:0 0 7mm;font:400 7.5pt/1.5 var(--mono);color:#555}
h3{margin:7mm 0 2.5mm;font:700 10pt/1.4 var(--mono)}
p,ul,ol{max-width:none}
p{orphans:3;widows:3}
li{break-inside:avoid}
a{color:inherit;text-decoration:none;border:0}
a[data-pg]{white-space:nowrap}
a[data-pg]::after{content:" [p. " attr(data-pg) "]";font:400 7pt/1 var(--mono);color:#555;white-space:nowrap}
.ed-url{display:block;font:400 7pt/1.45 var(--mono);color:#555;overflow-wrap:anywhere}
figcaption,.small{font-size:8pt}
table{font-size:9pt}th{font-size:7.5pt}th,td{padding:1.7mm 3mm 1.7mm 0}td:first-child,td.num{font-size:8.5pt}
.table{overflow:visible;margin:3mm 0 5mm}
.call{break-inside:avoid}
/* a prancha sai do recuo do capítulo: tem de ocupar a página inteira, a 100 % */
.folha{margin:0 0 0 -22mm}
/* renders em duas páginas, sempre com a prensa inteira: conjunto e prensa aberta; corte e explodida */
.renders{display:block;margin:5mm 0 0 -22mm}
.render,.renders .wide{margin:0 0 5mm;break-inside:avoid}
.render:nth-child(2){display:grid;grid-template-columns:1fr 1fr;gap:5mm;align-items:end}
.render:nth-child(2) figcaption{margin:0;padding:0}
.render:nth-child(3){break-before:page}
.render img{display:block;width:100%;height:auto;max-width:none;max-height:none;border:0}
.ed-junto,.table{break-inside:avoid}
/* quadros do ciclo */
.ed-sb{margin:0 0 0 -22mm;break-before:page;break-inside:avoid}
.ed-sb h3{margin:0 0 4mm}
.ed-sb-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:4mm 3.5mm}
.ed-sb-grid img{display:block;width:100%;height:auto}
.ed-sb-grid p{margin:1.6mm 0 0;font:400 8pt/1.4 var(--sans);color:#111}
.ed-sb-grid b{font:700 8pt/1.4 var(--mono);margin-right:1.8mm}
/* guia de montagem: cartões na largura inteira da página; a lista do passo fica ao lado da imagem 3D */
.guia-leg{margin:4mm 0;padding:2.5mm 0;gap:1.5mm 7mm;font-size:7.5pt;color:#3a3a3a}
.guia-cab{margin:8mm 0 0 -22mm;break-inside:avoid;break-after:avoid}
.guia-ini{break-inside:avoid}
.guia-etapa{margin:0 0 1.5mm;padding-top:3mm;border-top:.7pt solid #111}
.guia-etapa span{font-size:7.5pt;color:#555}
.guia-etapa+p{margin:0 0 5mm}
.passo{display:grid;grid-template-columns:122mm minmax(0,1fr);column-gap:5mm;margin:0 0 7mm -22mm;break-inside:avoid}
.passo-h{grid-column:1 / -1;gap:3mm;padding-top:2.5mm;border-top:.35pt solid #111}
.passo-n{padding:0;font-size:17pt}.passo-h h4{font-size:10.5pt}.passo-e{font-size:7pt;color:#555}
.passo-img{grid-column:1;margin-top:2mm;border:.35pt solid #999}
.passo-img.esq{grid-column:1 / -1;background:#fff}
.passo-t{display:contents}
.passo-t>div{grid-column:1 / -1;margin-top:2.5mm}
.passo-u{grid-column:2;grid-row:2;align-self:start;margin-top:2mm;padding:0 0 0 3mm;border-left:.35pt solid #999;font-size:7pt;line-height:1.45;color:#3a3a3a}
.passo-u::before{margin-bottom:1.5mm;color:#555}
.passo-u li{grid-template-columns:minmax(6.5mm,max-content) 6mm minmax(0,1fr);column-gap:.8mm;margin:0 0 1mm}
.passo.so-esq .passo-u{grid-column:1 / -1;grid-row:auto;display:flex;flex-wrap:wrap;gap:0 6mm;margin-top:2.5mm;padding:0;border:0}
.passo.so-esq .passo-u::before{margin:0}
.passo.so-esq .passo-u li{display:flex;gap:1.5mm;margin:0}
.passo.so-esq .passo-img{grid-column:1 / -1}
/* o passo 01 tem três figuras e não cabe numa página: pode quebrar entre elas */
#g01{display:block;break-inside:auto}#g01 .passo-img,#g01 .passo-h{break-inside:avoid}#g01 .passo-h{break-after:avoid}
.passo-a{padding-left:7mm;font-size:9.5pt;line-height:1.45}.passo-a li+li{margin-top:.9mm}.passo-a li::marker{font-size:8pt}
.passo-p,.passo-c{margin-top:1.8mm;font-size:8.5pt;line-height:1.45}
.passo-p{color:#3a3a3a}.passo-c{padding-left:3mm;border-left:.9mm solid #aaa}
/* capa e contracapa */
.ed-capa,.ed-fim{page:capa;box-sizing:border-box;width:210mm;height:297mm;padding:18mm 15mm 15mm 25mm;display:flex;flex-direction:column;overflow:hidden}
.ed-capa{break-after:page}.ed-fim{break-before:page;justify-content:flex-end}
.ed-capa-top,.ed-fim-marca{display:flex;justify-content:space-between;align-items:baseline;font:400 7.5pt/1.4 var(--mono);color:#555}
.ed-capa-top{border-bottom:.7pt solid #111;padding-bottom:3mm}
.ed-mark{font:700 10pt/1.4 var(--mono);color:#111}
.ed-capa-titulo{margin-top:13mm}
.ed-kicker{margin:0 0 5mm;font:400 9pt/1.4 var(--mono);color:#555}
.ed-capa h1{margin:0;font:400 50pt/1.02 var(--mono);-webkit-text-stroke:.018em currentColor}
.ed-lead{margin:6mm 0 0;max-width:122mm;font:400 12.5pt/1.5 var(--sans)}
.ed-capa-img{margin:auto 0;padding:2mm 0}
.ed-capa-img img{display:block;width:100%;height:auto}
.ed-nums{display:grid;grid-template-columns:repeat(4,1fr);column-gap:4mm;border-top:.7pt solid #111;margin:0 0 7mm}
.ed-nums div{padding-top:3mm}
.ed-nums b{display:block;font:700 14pt/1.25 var(--mono);white-space:nowrap}
.ed-nums span{display:block;margin-top:1mm;font:400 8pt/1.4 var(--sans);color:#3a3a3a}
.ed-carimbo{width:100%;border-collapse:collapse;table-layout:fixed;border:.9pt solid #111;font-size:8pt}
.ed-carimbo td,.ed-carimbo td:first-child{border:.35pt solid #111;padding:1.1mm 2mm 1.7mm;vertical-align:top;white-space:normal;font:inherit}
.ed-carimbo small{display:block;font:400 5.5pt/1.5 var(--mono);text-transform:uppercase;letter-spacing:.05em;color:#555}
.ed-carimbo b{display:block;font:700 8pt/1.35 var(--mono);color:#111}
.ed-fim-corpo h3{margin-top:0}
.ed-colofao{margin:8mm 0 0;max-width:120mm;font:400 8pt/1.55 var(--sans);color:#3a3a3a}
.ed-fim-marca{margin:10mm 0 0;border-top:.7pt solid #111;padding-top:3mm}
/* sumário */
.ed-toc{list-style:none;margin:0 0 0 -22mm;padding:0}
.ed-toc li{margin:0;break-inside:avoid}
.ed-toc a{display:flex;align-items:baseline;gap:2mm;padding:1.55mm 0}
.ed-toc .m{flex:none;width:20mm;font:400 7.5pt/1.4 var(--mono);color:#555}
.ed-toc .t{font:700 9.5pt/1.4 var(--mono)}
.ed-toc .l{flex:1;min-width:6mm;border-bottom:.9pt dotted #999;transform:translateY(-1.1mm)}
.ed-toc .d{font:400 7.5pt/1.4 var(--mono);color:#555}
.ed-toc .pg{flex:none;width:8mm;text-align:right;font:700 9.5pt/1.4 var(--mono)}
/* ficha */
.ed-ficha td{vertical-align:top;white-space:normal}
.ed-ficha td:first-child{width:31mm;padding-right:3mm;white-space:nowrap}
""".replace("__REV__", REV)

# ---------------------------------------------------------------- montagem do HTML
html = B.HTML


def troca(a, b, cnt=1):
    global html
    assert html.count(a) == cnt, (a[:70], html.count(a))
    html = html.replace(a, b)


troca("\n</style></head>", CSS + "\n</style></head>")
troca("<main>", "<main>" + CAPA + SUMARIO + FICHA)
troca("</main>", FIM + "</main>")
# vídeo fora: o ciclo vira nove quadros no fim da P-10; a tabela "Em números" sai, porque a ficha já a traz
html, k = re.subn(r"<h3>Uma impressão, do começo ao fim</h3>.*?</figure>", "", html, count=1, flags=re.S)
assert k == 1
troca("<h3>Vistas</h3>", "")
html, k = re.subn(r'<h3>Em números</h3>\s*<div class="table">.*?</table></div>', "", html, count=1, flags=re.S)
assert k == 1
i = html.index('id="p10"')
j = html.index("</div></section>", i)          # fim da P-10: os quadros ficam numa página só deles
html = html[:j] + STORYBOARD + html[j:]
troca("Escolha a força nas mãos, a matriz, o forro e a rigidez do compensado, e as figuras acompanham a escolha. "
      "As tabelas do fim trazem os mesmos resultados em números.",
      "As figuras mostram o caso de referência: 25 kgf nas mãos, matriz A5, feltro de 3 mm e o compensado menos rígido. "
      "As tabelas do fim trazem os outros casos.")
troca(" Passe o cursor sobre o mapa para ler a pressão em cada ponto.", "")
troca("para a força escolhida", "para 25 kgf nas mãos", 2)
ED_HTML = TMP / "edicao-impressa.html"
ED_HTML.write_text(html, encoding="utf-8", newline="\n")

PREP = """(m)=>{
  document.documentElement.dataset.theme='light';
  if(!document.body.dataset.ed){
    document.body.dataset.ed='1';
    for(const li of document.querySelectorAll('#fontes li')){
      for(const a of li.querySelectorAll('a[href^="http"]')){
        const s=document.createElement('span');s.className='ed-url';s.textContent=a.getAttribute('href');li.appendChild(s)}}
    // título, legenda, mapa de pressão e indicadores ficam na mesma página
    const leg=document.getElementById('sim-leg-p'),j=document.createElement('div');j.className='ed-junto';
    const h=leg.previousElementSibling;h.before(j);
    for(const e of [h,leg,document.getElementById('sim-mapa'),document.getElementById('sim-kpi')])j.appendChild(e);
  }
  for(const a of document.querySelectorAll('main a[href^="#"]')){
    const id=a.getAttribute('href').slice(1),p=String(m.pg[id]??'00');
    if(a.closest('.ed-toc')){a.querySelector('.pg').textContent=p;continue}
    if(a.closest('.ed-front'))continue;
    a.dataset.pg=p;
  }
  for(const e of document.querySelectorAll('[data-fill]'))if(m.fill[e.dataset.fill]!==undefined)e.textContent=m.fill[e.dataset.fill];
}"""


def lista_paginas(ps):
    """[9, 10, 11, 14, 16, 17] -> '9 a 11, 14, 16 e 17'."""
    grupos, ps = [], sorted(ps)
    i = 0
    while i < len(ps):
        j = i
        while j + 1 < len(ps) and ps[j + 1] == ps[j] + 1:
            j += 1
        if j - i >= 2:
            grupos.append(f"{ps[i]} a {ps[j]}")
        else:
            grupos += [str(p) for p in ps[i:j + 1]]
        i = j + 1
    return grupos[0] if len(grupos) == 1 else ", ".join(grupos[:-1]) + " e " + grupos[-1]


def paginas_dos_destinos(pdf):
    d = fitz.open(str(pdf))
    pg = {}
    for page in d:
        for lk in page.get_links():
            nome = lk.get("nameddest")
            if nome and lk.get("page", -1) >= 0:
                pg[nome] = lk["page"] + 1
    return pg, d.page_count


with sync_playwright() as p:
    br = p.chromium.launch(channel="msedge")
    pagina = br.new_page(viewport={"width": 1100, "height": 900})
    erros = []
    pagina.on("console", lambda m: erros.append(m.text) if m.type == "error" else None)
    pagina.on("pageerror", lambda e: erros.append(str(e)))
    pagina.emulate_media(media="print")
    pagina.goto(ED_HTML.as_uri())
    pagina.wait_for_selector("#esf[data-pronto='1']", timeout=20000)
    pagina.evaluate("document.fonts.ready")
    mapa, bruto = {"pg": {}, "fill": {}}, TMP / "bruto.pdf"
    for passada in range(1, 6):
        pagina.evaluate(PREP, mapa)
        pagina.pdf(path=str(bruto), prefer_css_page_size=True, print_background=True)
        pg, npag = paginas_dos_destinos(bruto)
        novo = {"pg": pg, "fill": {"npag": str(npag),
                                   "pranchas": lista_paginas([pg[f"f{k:02d}"] for k in sorted(PRANCHAS)])}}
        print(f"passada {passada}: {npag} páginas")
        if novo == mapa:
            break
        mapa = novo
    else:
        raise SystemExit("a paginação não estabilizou")
    br.close()
if erros:
    raise SystemExit(f"erros no navegador: {erros}")

# ------------------------------------------------------ marcadores e metadados
PG = mapa["pg"]
doc = fitz.open(str(bruto))
toc = [[1, "capa", 1], [1, "sumário", 2], [1, "ficha do projeto", PG["ficha"]]]
itens = [(PG[i], 1, (f"{m} " if m != "—" else "") + t) for i, m, t, _ in B.TOC]
itens += [(PG[f"f{k:02d}"], 2, f"{PREFIXO}-{k:02d} {caixa_baixa(PRANCHAS[k][0])}") for k in sorted(PRANCHAS)]
toc += [[nv, t, pgn] for pgn, nv, t in sorted(itens, key=lambda x: (x[0], x[1]))]
doc.set_toc(toc)
doc.set_metadata({"title": "Prensa de alavanca · projeto de fabricação", "author": "petro cardoso",
                  "subject": "Prensa de bancada para gravura em relevo: pranchas, lista de corte, guia de montagem ilustrado, uso, validação e simulação",
                  "keywords": "prensa, gravura, linóleo, xilogravura, alavanca, compensado", "creator": "tools/build_pdf.py",
                  "producer": "Chromium + PyMuPDF"})
# as pranchas têm de sair a 100 %: quadro de 178 mm de largura, a 25 mm da borda esquerda
for k in sorted(PRANCHAS):
    pagina_k = doc[PG[f"f{k:02d}"] - 1]
    larguras = [(r.x0 / 72 * 25.4, r.width / 72 * 25.4) for r in (d["rect"] for d in pagina_k.get_drawings())]
    if not any(abs(x0 - 25) < 0.6 and abs(w - 178) < 0.6 for x0, w in larguras):
        raise SystemExit(f"a prancha {k:02d} não está em escala real na página {PG[f'f{k:02d}']}")
if any(abs(pg_.rect.width - 595.3) > 1 or abs(pg_.rect.height - 841.9) > 1 for pg_ in doc):
    raise SystemExit("há página fora do formato A4")


# ------------------------------------------------------ alinhamento das páginas
def mm(v):
    return v / 72 * 25.4


def caixa_do_conteudo(pg_):
    """Retângulo (mm) que envolve tudo o que é impresso na página: texto, traços e imagens."""
    rs = [fitz.Rect(b[:4]) for b in pg_.get_text("blocks") if b[4].strip()]
    rs += [fitz.Rect(im["bbox"]) for im in pg_.get_image_info()]
    for d in pg_.get_drawings():
        r = d["rect"]
        branco = d.get("fill") in ((1.0, 1.0, 1.0), None) and d.get("color") in ((1.0, 1.0, 1.0), None)
        if not branco and r.width < 600 and r.height < 850:
            rs.append(r)
    rs = [r & pg_.rect for r in rs if not (r & pg_.rect).is_empty]
    return (mm(min(r.x0 for r in rs)), mm(min(r.y0 for r in rs)), mm(max(r.x1 for r in rs)), mm(max(r.y1 for r in rs)))


FOLHAS_PG = {PG[f"f{k:02d}"] for k in sorted(PRANCHAS)}
CAPAS_PG = {1, doc.page_count}
TOL = 0.5
desalinhadas, rodapes = [], set()
for i, pg_ in enumerate(doc, 1):
    blocos = [(mm(b[0]), mm(b[1]), mm(b[2]), mm(b[3]), b[4].strip()) for b in pg_.get_text("blocks") if b[4].strip()]
    if i in FOLHAS_PG:        # quadro da prancha: 25 mm à esquerda e 7 mm nos outros lados; todo o texto dentro dele
        quadro = any(abs(mm(r.x0) - 25) < TOL and abs(mm(r.y0) - 7) < TOL and abs(mm(r.x1) - 203) < TOL
                     and abs(mm(r.y1) - 290) < TOL for r in (d["rect"] for d in pg_.get_drawings()))
        ok = quadro and all(b[0] > 25 - TOL and b[1] > 7 - TOL and b[2] < 203 + TOL and b[3] < 290 + TOL for b in blocos)
        caixa = "quadro" if quadro else "sem quadro"
    else:
        x0, y0, x1, y1 = caixa = caixa_do_conteudo(pg_)
        if i in CAPAS_PG:     # capa e contracapa: 25 mm à esquerda, 15 mm à direita e embaixo, 18 mm em cima
            ok = abs(x0 - 25) < TOL and x1 < 195 + TOL and y0 > 18 - TOL and y1 < 282 + TOL
        else:                 # texto: mancha de 170 x 258 mm e rodapé sempre no mesmo lugar, com o número certo
            rod = [b for b in blocos if b[1] > 276]
            corpo = [b for b in blocos if b[1] <= 276]
            ok = (x0 > 25 - TOL and x1 < 195 + TOL and y0 > 18 - TOL and len(rod) == 1
                  and abs(rod[0][0] - 25) < TOL and abs(rod[0][2] - 195) < TOL and rod[0][4].split()[0] == str(i)
                  and all(b[3] < 276 + TOL for b in corpo))
            if ok:
                rodapes.add(round(rod[0][1], 1))
    if not ok:
        desalinhadas.append((i, caixa if isinstance(caixa, str) else [round(v, 1) for v in caixa]))
if desalinhadas or len(rodapes) != 1:
    raise SystemExit(f"páginas desalinhadas: {desalinhadas}; alturas de rodapé: {sorted(rodapes)}")
print(f"alinhamento: {doc.page_count} páginas conferidas (margem de encadernação de 25 mm em todas; "
      f"{len(FOLHAS_PG)} pranchas com o quadro no lugar; rodapé a {rodapes.pop()} mm do topo)")
doc.save(str(SAIDA), garbage=3, deflate=True)
print(SAIDA, SAIDA.stat().st_size, "bytes,", doc.page_count, "páginas")
print("pranchas nas páginas", mapa["fill"]["pranchas"])
