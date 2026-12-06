"""Corpo da seção "simulação de esforços" (sem <section> e sem <h2>).

Uso (no montador da página):
    from esforcos_html import esforcos_html
    corpo = esforcos_html(SIM)          # SIM = json de analise/simulacao.json
e, uma vez na página, antes de assets/simulacao.js:
    <script type="application/json" id="sim-data">{json de SIM}</script>

O texto e as tabelas são fixos (valem impressos); as figuras são contêineres
vazios que assets/simulacao.js preenche.
"""
from html import escape

GRUPOS = ["aço", "juntas", "braço", "torre", "berço", "empunhadura", "tombamento"]
FORRO = {"feltro": "feltro 3 mm", "manta": "manta 2 mm", "sem": "sem forro"}
MAT = {"A5": "A5 210 × 148", "A6": "A6 148 × 105", "100x70": "100 × 70"}


def n(v, d=1):
    s = f"{v:.{d}f}"
    if float(s) == 0:
        s = s.lstrip("-")
    return s.replace(".", ",")


def pc(v):
    return n(100 * v, 0) + " %"


def nome_frase(nome):
    """'eixo K: flexão' -> 'eixo K (flexão)', para usar o nome da verificação dentro de uma frase."""
    a, _, b = nome.partition(": ")
    return f"{a} ({b})" if b else a


def estado(u):
    if u > 1.0:
        return "excede", "ex"
    if u >= 0.75:
        return "atenção", "at"
    return "ok", "ok"


def esforcos_html(SIM: dict) -> str:
    A, P, U = SIM["alavanca"], SIM["pressao"], SIM["uso"]
    C = P["casos"]
    ref = P["referencia"]
    fA5 = C["feltro|A5|55"]
    mA5 = C["manta|A5|55"]
    sA5 = C["sem|A5|55"]
    S25 = ref["S"]
    pm25 = ref["media_A5_kgfcm2"]
    ver = SIM["verificacoes"]
    fraco = max(ver, key=lambda x: x["U800"])
    tomb = U["F_tombamento_kgf"]
    curso25 = U["pilha_min"]["500"]["curso_mao"] * S25 / 500.0   # o curso é proporcional à força no prato
    pil = U["pilha_min"]
    faixa = SIM["parametros"]["faixa_necessaria_kgf"]
    corte = (A["relacao_ideal"] - A["relacao_efetiva"]) / A["relacao_ideal"]

    def btn(grupo, v, t, on=False):
        return f'<button type="button" data-g="{grupo}" data-v="{v}" aria-pressed="{str(on).lower()}">{t}</button>'

    # ------------------------------------------------------- tabelas fixas --
    t1 = "".join(
        f'<tr><td>{r["F"]} kgf</td><td class="num">{n(r["S"], 0)}</td><td class="num">{n(r["S_ideal"], 0)}</td>'
        f'<td class="num">{n(r["p_kgfcm2"], 2)}</td><td class="num">{n(r["p_MPa"], 3)}</td></tr>'
        for r in A["tabela"])
    linhas2 = []
    for fo in ("feltro", "manta", "sem"):
        for m in ("A5", "A6", "100x70"):
            a, b = C[f"{fo}|{m}|55"], C[f"{fo}|{m}|150"]
            linhas2.append(
                f'<tr><td>{FORRO[fo]} · {MAT[m]}</td>'
                f'<td class="num">{n(a["min"], 2)} · {n(b["min"], 2)}</td>'
                f'<td class="num">{n(a["max"], 2)} · {n(b["max"], 2)}</td>'
                f'<td class="num">{pc(a["f80"])} · {pc(b["f80"])}</td></tr>')
    t2 = "".join(linhas2)
    linhas3 = []
    for g in GRUPOS:
        for x in ver:
            if x["grupo"] != g:
                continue
            e, cl = estado(x["U800"])
            nota = f' <span class="sim-nota">({escape(x["nota"])})</span>' if x.get("nota") else ""
            linhas3.append(f'<tr><td>{escape(x["nome"])}{nota}</td><td class="num">{pc(x["U500"])}</td>'
                           f'<td class="num">{pc(x["U800"])}</td><td class="sim-st sim-st-{cl}">{e}</td></tr>')
    t3 = "".join(linhas3)
    hip = "".join(f"<li>{escape(h)}</li>" for h in SIM["hipoteses"])

    return f"""<p>A força das mãos desce pelos braços até o eixo K, passa ao prato, atravessa o forro e chega à matriz. A reação volta pelo berço, pelas longarinas e pelas torres até o pivô. Esta seção mostra quanto cada parte desse caminho é exigida. Escolha a força nas mãos, a matriz, o forro e a rigidez do compensado, e as figuras acompanham a escolha. As tabelas do fim trazem os mesmos resultados em números.</p>
<p>As contas seguem o Eurocódigo 5 (EC5), a norma europeia de estruturas de madeira, que traz fórmulas diretas para as ligações com pinos e para a rigidez delas; o modelo dessas ligações leva o nome de Johansen. MEF é o método dos elementos finitos. A resistência da madeira entra reduzida por dois coeficientes: k_mod, de 0,9, pela duração da carga e pela umidade, e γ_M, de 1,3, pela variação do material. A rigidez do compensado ao cisalhamento rolante varia de chapa para chapa, e por isso tudo foi calculado com dois valores, 55 e 150 MPa, chamados aqui de compensado menos rígido e mais rígido. Além do feltro de 3 mm, as contas consideram uma manta de 2 mm, que é um forro mais fino e mais duro, e a prensa sem forro.</p>
<p id="sim-aviso" class="sim-erro" hidden>Este navegador não conseguiu desenhar as figuras. As tabelas, mais abaixo, trazem os mesmos resultados.</p>
<div class="sim-ctl" role="group" aria-label="parâmetros da simulação">
<label class="sim-f" for="sim-F"><span>força nas mãos</span><input type="range" id="sim-F" min="5" max="40" step="1" value="25"><output id="sim-Fo" for="sim-F">25 kgf</output></label>
<div class="sim-opc"><span id="sim-l-mat">matriz</span><div class="seg" role="group" aria-labelledby="sim-l-mat">{btn("mat", "A5", "A5", True)}{btn("mat", "A6", "A6")}{btn("mat", "100x70", "100 × 70")}</div></div>
<div class="sim-opc"><span id="sim-l-forro">forro</span><div class="seg" role="group" aria-labelledby="sim-l-forro">{btn("forro", "feltro", "feltro 3 mm", True)}{btn("forro", "manta", "manta 2 mm")}{btn("forro", "sem", "sem forro")}</div></div>
<div class="sim-opc"><span id="sim-l-G">compensado</span><div class="seg" role="group" aria-labelledby="sim-l-G">{btn("G", "55", "menos rígido", True)}{btn("G", "150", "mais rígido")}</div></div>
</div>

<h3>forças na alavanca</h3>
<figure class="sim-fig" id="sim-dcl"><svg id="sim-dcl-svg" role="img" aria-label="Forças que agem na alavanca"></svg>
<figcaption>A alavanca vista de lado, com a empunhadura à direita. As setas não estão em escala. O eixo K fica a {n(40, 0)} mm do pivô e as mãos, a {n(800, 0)} mm. Em cinza, a torre, o prato pendurado no eixo K e o berço.</figcaption></figure>
<p class="sim-txt" id="sim-dcl-txt" aria-live="polite">Com 25 kgf nas mãos, o prato aperta a matriz com {n(S25, 0)} kgf.</p>

<h3>pressão sobre a matriz</h3>
<div class="sim-leg" id="sim-leg-p" aria-hidden="true"></div>
<figure class="sim-fig" id="sim-mapa"><div class="sim-plot"><svg id="sim-mapa-svg" role="img" aria-label="Mapa de pressão sobre a matriz"></svg></div>
<figcaption>O prato visto de cima (240 × 180 mm), com a frente à direita. Cada quadrinho tem cerca de 5 mm, e quanto mais escuro, maior a pressão; a legenda dá os valores para a força escolhida. O traço vertical marca o eixo K. Passe o cursor sobre o mapa para ler a pressão em cada ponto.</figcaption></figure>
<dl class="sim-kpi" id="sim-kpi" aria-live="polite"></dl>
<figure class="sim-fig" id="sim-faixa"><svg id="sim-faixa-svg" role="img" aria-label="Força total no prato comparada à faixa estimada"></svg>
<figcaption>Força total no prato, já com o atrito nos pinos e o peso da alavanca e do prato, comparada à faixa de {n(faixa[0], 0)} a {n(faixa[1], 0)} kgf estimada para imprimir uma matriz A5. A faixa vem de relatos e de prensas vendidas prontas, e não foi medida em ensaio.</figcaption></figure>

<h3>quanto cada peça é exigida</h3>
<figure class="sim-fig" id="sim-util"><svg id="sim-util-svg" role="img" aria-label="Quanto cada peça é exigida"></svg>
<figcaption>Cada barra mostra o esforço na peça como porcentagem do limite de cálculo, para a força escolhida. Abaixo de 75 %, a peça está folgada (ok). De 75 % a 100 %, está perto do limite e merece atenção no primeiro teste. Acima de 100 %, passa do limite (excede). Estas verificações desprezam o atrito nos pinos, a favor da segurança: com 25 kgf nas mãos, consideram {n((25 + A["Fw"]) * A["relacao_ideal"], 0)} kgf no prato, e não {n(S25, 0)}.</figcaption></figure>

<h3>resultados</h3>
<ul>
<li><strong>Força:</strong> pela geometria, a alavanca multiplica a força por {n(A["relacao_ideal"], 0)}. O atrito nos dois pinos (coeficiente {n(A["mu"], 1)}) tira {pc(corte)} e deixa {n(A["relacao_efetiva"], 1)}. O peso da alavanca e do prato acrescenta {n(A["prato_mao_zero"], 0)} kgf. Com {25} kgf nas mãos, o prato aperta com {n(S25, 0)} kgf, ou {n(pm25, 2)} kgf/cm² em média numa matriz A5.</li>
<li><strong>Pressão:</strong> com o feltro de 3 mm, a pressão sobre a matriz A5 fica entre {n(fA5["min"], 2)} e {n(fA5["max"], 2)} vez a média, e {pc(fA5["f90"])} da área recebe pelo menos 90 % dela. Com a manta de 2 mm, a mínima cai para {n(mA5["min"], 2)}. Sem forro, nada compensa as irregularidades: a mínima cai para {n(sA5["min"], 2)}, e só {pc(sA5["f80"])} da área chega a 80 % da média.</li>
<li><strong>Dois modelos:</strong> a pressão foi calculada de duas maneiras, com vigas e com placas. A maior diferença entre elas na pressão mínima é de {n(P["divergencia_max_min"], 3)} vez a média, e só os casos sem forro passam de 0,05. Em cada caso foi adotado o resultado mais desfavorável.</li>
<li><strong>Peça mais exigida:</strong> {escape(nome_frase(fraco["nome"]))}, com {pc(fraco["U500"])} em {500} kgf e {pc(fraco["U800"])} em {800} kgf no prato, na hipótese menos favorável para o apoio do eixo na madeira. Nenhuma verificação passa de 100 % em 800 kgf. Em seguida vêm as tensões no braço e na torre, junto aos furos do pivô.</li>
<li><strong>Curso:</strong> a empunhadura desce cerca de {n(curso25, 0)} mm entre o primeiro toque e os 25 kgf. Cerca de {pc(U["curso_partes_por_kgf"]["pivo_pino_L"] / U["curso_por_kgf"])} desse curso vem do pino L, que é apoiado de um lado só e se inclina no furo da torre, de 18 mm de espessura; {pc(U["feltro_por_kgf"] / U["curso_por_kgf"])} vem do feltro. Por causa desse curso, a pilha precisa de pelo menos {n(pil["500"]["pilha_min"], 1)} mm para a prensa chegar a 500 kgf, e de {n(pil["800"]["pilha_min"], 1)} mm para 800 kgf, antes de os braços encostarem nas longarinas. <span class="atn">A pilha útil vai de {n(U["janela_pilha"][0], 0)} a {n(U["janela_pilha"][1], 0)} mm.</span></li>
<li><strong>Tombamento:</strong> a prensa pesa {n(U["massa_total"], 0)} kg e tem o centro de massa a {n(U["x_cg"], 0)} mm da ponta de trás. Ela só tomba para a frente com {n(tomb, 0)} kgf nas mãos. Para tirar a alavanca do encosto bastam {n(U["F_encosto_kgf"], 1)} kgf.</li>
</ul>

<h3>força nas mãos e pressão</h3>
<div class="table"><table><thead><tr><th scope="col">Nas mãos</th><th class="num" scope="col">No prato, kgf</th><th class="num" scope="col">Sem atrito</th><th class="num" scope="col">A5, kgf/cm²</th><th class="num" scope="col">A5, MPa</th></tr></thead><tbody>{t1}</tbody></table></div>
<p class="small">Força vertical nas mãos, com a alavanca na horizontal. A coluna “no prato” já inclui o atrito nos pinos e o peso da alavanca e do prato; “sem atrito” é o máximo teórico. Com a alavanca inclinada entre −7,86° e +10°, a relação não muda se a força for vertical; se for perpendicular à alavanca, sobe até {n(max(t["rel_perpendicular"] for t in A["theta"]), 2)}.</p>

<h3>uniformidade por forro e matriz</h3>
<div class="table"><table><thead><tr><th scope="col">Forro · matriz</th><th class="num" scope="col">Mínima ÷ média</th><th class="num" scope="col">Máxima ÷ média</th><th class="num" scope="col">Área ≥ 80 %</th></tr></thead><tbody>{t2}</tbody></table></div>
<p class="small">Em cada célula, o primeiro valor é o do compensado menos rígido (módulo de cisalhamento rolante de 55 MPa) e o segundo, o do mais rígido (150 MPa). Os valores são relativos à média e não dependem da força.</p>

<h3>verificações em 500 e 800 kgf no prato</h3>
<div class="table"><table class="wrap"><thead><tr><th scope="col">Verificação</th><th class="num" scope="col">500 kgf</th><th class="num" scope="col">800 kgf</th><th scope="col">Estado</th></tr></thead><tbody>{t3}</tbody></table></div>
<p class="small">Cada valor é o esforço na peça como porcentagem do limite de cálculo. O estado se refere a 800 kgf, a maior força para a qual a prensa foi dimensionada.</p>

<h3>como as contas foram feitas</h3>
<p class="small">Esta lista serve a quem quiser conferir ou refazer os cálculos. E e G são os módulos de elasticidade e de cisalhamento do material.</p>
<ul class="small">{hip}</ul>"""
