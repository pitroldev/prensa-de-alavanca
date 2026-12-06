"""Gera spec/prensa-r3-geometria.json, a fonte única da geometria da Prensa de alavanca R3.

Tudo em mm. Sistema do conjunto: X cresce para a frente (lado da empunhadura, onde fica
quem opera), a partir da ponta de trás das longarinas; Y cresce para a direita de quem
opera, a partir da face externa da torre esquerda; Z cresce para cima a partir da bancada.
As caixas das peças móveis estão na posição de prensagem (alavanca horizontal, theta = 0).
"""
import json, math, pathlib

T = 18.0                      # espessura do compensado
PIV = (140.0, 242.0)          # eixo do pivô (X, Z)
E = 40.0                      # distância pivô -> eixo do prato
LH = 800.0                    # distância pivô -> empunhadura
D_ACO = 19.05                 # barra redonda 3/4"
D_FURO = 19.0
ARM_H = 90.0
RUN_TOP, RUN_END = 100.0, 840.0

# batente inferior: aresta de baixo do braço encosta na quina da frente da longarina
def f(a): return (ARM_H / 2) / math.cos(a) + (RUN_END - PIV[0]) * math.tan(a) - (PIV[1] - RUN_TOP)
lo, hi = 0.0, 0.5
for _ in range(60):
    m = (lo + hi) / 2
    lo, hi = (m, hi) if f(m) < 0 else (lo, m)
th_min = -math.degrees(lo)
# encosto: quina (60, 367) toca a aresta de cima do braço
qx, qz = 60.0 - PIV[0], 367.0 - PIV[1]
th_open = math.degrees(math.atan2(-qx, qz) + math.acos((ARM_H / 2) / math.hypot(qx, qz)))

def box(X, Y, Z): return dict(X=list(X), Y=list(Y), Z=list(Z))

bx = [0] + [63 + 36 * i for i in range(7)] + [391, 582, 822]
spec = dict(
    _doc=__doc__.strip(),
    revision="R3", drawing_prefix="PA-R3", date="2026-12-06",
    units="mm", plywood_thickness=T,
    concept=dict(
        resumo="Alavanca simples de 20:1 sobre um prato que cobre a matriz A5 inteira. Todas as peças de madeira são retângulos de compensado de 18 mm; não há encaixes nem cortes curvos.",
        matriz_maxima=dict(nome="A5", X=210, Y=148),
        papel_maximo=dict(nome="A4", X=297, Y=210),
        relacao_alavanca=LH / E,
        forca_nominal=dict(mao_kgf=25, prato_kgf=500),
        forca_limite=dict(mao_kgf=40, prato_kgf=800),
    ),
    lever=dict(
        _doc="Braços H, travessa I e empunhadura J giram juntos em torno do eixo do pivô (paralelo a Y). theta > 0 levanta a empunhadura. O prato (F, G, eixo K) fica pendurado no eixo K e não gira: translada com o centro de K, que descreve um arco de raio 40 em torno do pivô.",
        pivot_axis=dict(X=PIV[0], Z=PIV[1], axis="Y"),
        rod_radius=E, handle_radius=LH,
        theta_press_deg=0.0,
        theta_min_deg=round(th_min, 2),
        theta_open_deg=round(th_open, 2),
        _doc_stops="theta_min: a aresta de baixo dos braços encosta no topo das longarinas (X = 840). theta_open: a aresta de cima dos braços encosta na quina (X 60, Z 367) do encosto E, com a alavanca 15° além da vertical; ela fica aberta sozinha.",
        platen_offset=dict(_doc="deslocamento do grupo do prato em função de theta: dX = 40 (cos theta - 1), dZ = 40 sen theta",
                           at_theta_min=dict(dX=round(E * (math.cos(math.radians(th_min)) - 1), 2), dZ=round(E * math.sin(math.radians(th_min)), 2)),
                           at_theta_open=dict(dX=round(E * (math.cos(math.radians(th_open)) - 1), 2), dZ=round(E * math.sin(math.radians(th_open)), 2))),
    ),
    stack=dict(
        _doc="Vão entre o tampo C (Z 118) e a face do prato G (Z 154) com a alavanca horizontal: 36 mm. De baixo para cima, a pilha é bandeja 6 + matriz + papel + feltro 3 + calços; os calços ficam presos sob a face G do prato. A prensa trabalha com pilhas de 33 a 43 mm (alavanca entre theta_min e +10°, descontado o curso que a própria prensa consome ao deformar sob carga).",
        gap_at_theta0=36.0, window=[33.0, 43.0],
        examples=[
            dict(matriz="linóleo solto 3 mm", altura=3.2, calcos=[18, 6], pilha=36.5),
            dict(matriz="linóleo ou MDF de 9 mm", altura=9.0, calcos=[18], pilha=36.3),
            dict(matriz="madeira de 18 mm", altura=18.0, calcos=[6, 3], pilha=36.3),
            dict(matriz="bloco de 20 a 21 mm", altura=20.5, calcos=[6], pilha=35.8),
            dict(matriz="altura tipográfica 23,3 mm", altura=23.3, calcos=[3], pilha=35.6),
        ],
    ),
    parts=dict(
        A=dict(name="Longarina", qty=2, material="compensado 18", size=[840, 100, 18], group="frame",
               boxes=[box((0, 840), (18, 36), (0, 100)), box((0, 840), (264, 282), (0, 100))],
               note="De pé. Apoia na bancada, guia nada: só liga as travessas, recebe as torres e impede a prensa de tombar para a frente."),
        B=dict(name="Travessa do berço", qty=11, material="compensado 18", size=[228, 100, 18], group="frame",
               boxes=[box((x, x + 18), (36, 264), (0, 100)) for x in bx],
               x_faces=[[x, x + 18] for x in bx],
               note="De pé, entre as longarinas. As sete travessas de X 63 a X 297 ficam sob o prato e levam a força às longarinas; as demais sustentam a mesa de entrada e fecham o quadro."),
        C=dict(name="Tampo do berço", qty=1, material="compensado 18", size=[600, 264, 18], group="frame",
               box=box((0, 600), (18, 282), (100, 118)),
               note="Colado sobre as longarinas e travessas. De X 60 a X 300 fica sob o prato; de X 300 a X 600 é a mesa de entrada da bandeja."),
        D=dict(name="Torre", qty=2, material="compensado 18", size=[260, 380, 18], group="frame",
               boxes=[box((0, 260), (0, 18), (0, 380)), box((0, 260), (282, 300), (0, 380))],
               holes=[dict(id="D1", d=D_FURO, axis="Y", through=True, X=140, Z=242, fn="pivô (pino L)", em="as duas torres"),
                      dict(id="D2", d=D_FURO, axis="Y", through=True, X=180, Z=242, fn="passagem do eixo K na montagem", em="só a torre direita (Y 282 a 300)")],
               note="Colada e parafusada por fora da longarina (Z 0 a 100) e da borda do tampo (Z 100 a 118)."),
        E=dict(name="Encosto da alavanca", qty=2, material="compensado 18", size=[264, 36, 18], group="frame",
               boxes=[box((24, 42), (18, 282), (331, 367)), box((42, 60), (18, 282), (331, 367))],
               note="Duas tiras coladas (seção 36 × 36) entre as torres. Trava as torres uma na outra e segura a alavanca aberta."),
        O=dict(name="Batente da bandeja", qty=1, material="compensado 18", size=[264, 18, 18], group="frame",
               box=box((0, 18), (18, 282), (118, 136)), note="Colado sobre o tampo, na borda de trás, entre as torres."),
        F=dict(name="Lâmina do prato", qty=10, material="compensado 18", size=[240, 110, 18], group="platen",
               boxes=[box((60, 300), (60 + 18 * i, 78 + 18 * i), (172, 282)) for i in range(10)],
               holes=[dict(id="F1", d=D_FURO, axis="Y", through=True, X=180, Z=242, fn="eixo K", local="a 120 das pontas e a 70 da aresta de baixo")],
               note="De pé, coladas face com face. O eixo K alinha as dez durante a colagem."),
        G=dict(name="Face do prato", qty=1, material="compensado 18", size=[240, 180, 18], group="platen",
               box=box((60, 300), (60, 240), (154, 172)), note="Colada sob o bloco de lâminas. É a face que encosta no feltro."),
        H=dict(name="Braço (camada)", qty=4, material="compensado 18", size=[880, 90, 18], group="lever",
               boxes=[box((90, 970), y, (197, 287)) for y in ((23, 41), (41, 59), (241, 259), (259, 277))],
               holes=[dict(id="H1", d=D_FURO, axis="Y", through=True, X=140, Z=242, fn="pivô (pino L)", local="a 50 da ponta de trás, a meia altura"),
                      dict(id="H2", d=D_FURO, axis="Y", through=True, X=180, Z=242, fn="eixo K", local="a 90 da ponta de trás, a meia altura")],
               note="Cada braço são duas camadas coladas (36 × 90). Fure as quatro camadas juntas."),
        I=dict(name="Travessa da alavanca", qty=1, material="compensado 18", size=[182, 90, 18], group="lever",
               box=box((581, 599), (59, 241), (197, 287)), note="Entre os braços, a 450 do pivô. Mantém os braços paralelos."),
        J=dict(name="Empunhadura (camada)", qty=2, material="compensado 18", size=[450, 45, 18], group="lever",
               boxes=[box((917.5, 962.5), (-75, 375), (287, 305)), box((917.5, 962.5), (-75, 375), (305, 323))],
               note="Duas tiras deitadas e coladas (seção 45 × 36), parafusadas sobre a ponta dos braços, com o centro a 800 do pivô. Sobram 98 mm de cada lado para as mãos. Quebre as arestas com lixa. Não há peças roliças de madeira no projeto."),
        P=dict(name="Bandeja", qty=1, material="MDF 6", size=[330, 260, 6], group="tray",
               box=box((18, 348), (20, 280), (118, 124)),
               travel_X=252.0, note="Desliza sobre o tampo. Encostada no batente O, a matriz fica centrada sob o prato; puxada 252 mm, fica toda na mesa de entrada."),
        Q=dict(name="Calços", qty=3, material="MDF 18, MDF 6 e MDF 3", size=[240, 180, "18 / 6 / 3"], group="platen",
               box_exemplo=box((60, 300), (60, 240), (136, 154)),
               note="Chapas do tamanho da face do prato, presas SOB a face G com fita dupla-face fina (ou soltas sobre o feltro). Sobem e descem com o prato e acertam a altura da pilha (ver stack). A bandeja fica sempre sobre o tampo. box_exemplo é o calço de 18 sozinho, com a alavanca horizontal."),
        S=dict(name="Tira de registro", qty=4, material="MDF 3", group="tray",
               strips=[dict(fn="matriz, fundo", box=box((62, 75), (63, 224), (124, 127))),
                       dict(fn="matriz, lado", box=box((75, 200), (63, 76), (124, 127))),
                       dict(fn="papel, fundo", box=box((18, 31.5), (20, 280), (124, 127))),
                       dict(fn="papel, lado", box=box((31.5, 200), (20, 45), (124, 127)))],
               note="Tiras coladas na bandeja. As da matriz põem um bloco A5 em X 75 a 285, Y 76 a 224; as do papel põem uma folha A4 em X 31,5 a 328,5, Y 45 a 255. Para linóleo solto de 3 mm, use papelão de 2 mm nas tiras da matriz."),
        R=dict(name="Feltro de prensa", qty=1, material="feltro de lã 3 mm", size=[240, 180, 3], group="tray",
               note="Vai sobre o papel. É ele que iguala a pressão."),
    ),
    hardware=dict(
        K=dict(name="Eixo do prato: barra redonda de aço trefilado Ø3/4\" (19,05) × 256", qty=1, group="platen",
               cyl=dict(axis="Y", X=180, Z=242, d=D_ACO, Y=[22, 278]), note="Atravessa braço, prato e braço. Fica preso entre as torres."),
        L=dict(name="Pino do pivô: barra redonda de aço trefilado Ø3/4\" (19,05) × 59", qty=2, group="frame",
               cyls=[dict(axis="Y", X=140, Z=242, d=D_ACO, Y=[0, 59]), dict(axis="Y", X=140, Z=242, d=D_ACO, Y=[241, 300])],
               note="Entra por fora da torre. Por dentro, o prato não deixa o pino sair; por fora, a trava N."),
        M=dict(name="Arruela lisa 3/4\" (Ø20 × Ø37 × 2,5)", qty=4, group="frame",
               cyls=[dict(axis="Y", X=140, Z=242, d=37.0, bore=20.0, Y=y) for y in ([18, 20.5], [20.5, 23], [277, 279.5], [279.5, 282])],
               note="Duas em cada pino, entre a torre e o braço. Mantêm a alavanca centrada entre as torres; se o espaço ficar justo, uma de cada lado basta."),
        N=dict(name="Trava: arruela larga Ø40 (furo 5 a 6,5) + parafuso W3", qty=2, group="frame",
               discs=[dict(axis="Y", X=140, Z=222, d=40.0, Y=[-2.5, 0], cobre="pino L esquerdo"),
                      dict(axis="Y", X=160, Z=242, d=40.0, Y=[300, 302.5], cobre="pino L direito e furo D2")]),
        W1=dict(name="Parafuso para madeira, cabeça chata, 4,5 × 50", qty=32,
                uso=dict(longarina_em_travessa=16, tampo_em_travessa=12, torre_em_encosto=4),
                positions=dict(
                    longarina_em_travessa=dict(axis="Y", from_Y=[18, 282], at_X=[288, 400, 591, 831], at_Z=[30, 70]),
                    tampo_em_travessa=dict(axis="Z", from_Z=118, at_X=[9, 72, 180, 288, 400, 591], at_Y=[80, 220], cabeça="escareada 1 mm abaixo da face"),
                    torre_em_encosto=dict(axis="Y", from_Y=[0, 300], at_X=[33, 51], at_Z=[349]))),
        W2=dict(name="Parafuso para madeira, cabeça chata, 5 × 70", qty=36,
                uso=dict(torre_longarina_travessa=28, braço_em_travessa_I=4, empunhadura_em_braço=4),
                positions=dict(
                    torre_longarina_travessa=dict(axis="Y", from_Y=[0, 300], at_X=[9, 72, 108, 144, 180, 216, 252], at_Z=[30, 70]),
                    braço_em_travessa_I=dict(axis="Y", from_Y=[23, 277], at_X=[590], at_Z=[220, 264]),
                    empunhadura_em_braço=dict(axis="Z", from_Z=323, at_XY=[[931, 32], [949, 50], [949, 250], [931, 268]], note="um parafuso no meio de cada camada do braço"))),
        W3=dict(name="Parafuso para madeira, cabeça panela, 4,5 × 16", qty=2, uso=dict(travas_N=2), note="Curto de propósito: não pode atravessar os 18 mm da torre."),
        W4=dict(name="Parafuso para madeira, cabeça chata, 4 × 30", qty=40,
                uso=dict(laminas_do_prato=27, camadas_dos_bracos=12, sobra=1),
                note="Servem de grampo durante a colagem: três por lâmina do prato, seis por braço. Longe dos furos."),
        cola=dict(name="Cola de madeira PVA (de preferência resistente à água)", qty="250 g"),
    ),
    cut_plan=dict(
        _doc="Meia chapa de compensado de 18 mm (1600 × 1100), serra de 3 mm. u ao longo de 1600, v ao longo de 1100. Cada item: peça, u0, v0, comprimento em u, largura em v.",
        sheet=[1600, 1100], kerf=3,
        items=(
            [["H", 0, 93 * i, 880, 90] for i in range(4)]
            + [["C", 883, 0, 600, 264], ["I", 883, 267, 182, 90],
               ["J", 1068, 267, 450, 45], ["J", 1068, 315, 450, 45]]
            + [["A", 0, 375, 840, 100], ["A", 0, 478, 840, 100]]
            + [["B", 843 + 231 * i, 375 + 103 * j, 228, 100] for j in range(2) for i in range(3)]
            + [["F", 243 * i, 581, 240, 110] for i in range(6)] + [["F", 243 * i, 694, 240, 110] for i in range(4)]
            + [["B", 972, 694, 228, 100], ["B", 1203, 694, 228, 100]]
            + [["D", 0, 807, 380, 260], ["D", 383, 807, 380, 260], ["G", 766, 807, 240, 180],
               ["B", 1009, 807, 228, 100], ["B", 1009, 910, 228, 100], ["B", 1240, 807, 228, 100],
               ["E", 1240, 910, 264, 36], ["E", 1240, 949, 264, 36], ["O", 1240, 988, 264, 18]]),
        mdf=dict(_doc="MDF, à parte: bandeja P (330 × 260 × 6); calços Q de 240 × 180 em 18, 6 e 3 mm; tiras S (3 mm)."),
    ),
    design=dict(
        _doc="Hipóteses de cálculo. A força necessária para imprimir relevo em A5 não é tabelada por nenhum fabricante; a faixa adotada (300 a 1000 kgf, 1 a 3 kgf/cm²) foi inferida de relatos e de prensas comerciais.",
        forca_necessaria_A5_kgf=[300, 1000],
        atrito_pinos=0.2,
        compensado=dict(E_plano=6000.0, G_plano=500.0, G_rolante=[55.0, 150.0], E_espessura=500.0, rho_k=400.0,
                        f_flexao_k=25.0, f_compressao_k=20.0, f_cisalhamento_plano_k=3.5, f_cisalhamento_rolante_k=1.0),
        furos=dict(_doc="Todos os 21 furos do projeto (D1 × 2, D2, H1 × 4, H2 × 4, F1 × 10) são feitos com a mesma broca chata de 3/4 pol. (19 mm). A barra de 3/4 pol. entra justa nas lâminas do prato e gira nos braços e nas torres.", broca="chata 3/4 pol.", total=21),
        aco=dict(nome="SAE 1020 trefilado", fy=350.0, E=210000.0),
        feltro=dict(k_feltro_3mm=0.33, k_manta_2mm=1.0, k_sem_forro=7.0, unidade="MPa/mm"),
        massas_kg=dict(prato=3.9, alavanca=4.1, conjunto=18.5),
    ),
)
out = pathlib.Path(__file__).resolve().parents[1] / "spec" / "prensa-r3-geometria.json"
out.write_text(json.dumps(spec, ensure_ascii=False, indent=1), encoding="utf-8")
print(out, "theta_min", spec["lever"]["theta_min_deg"], "theta_open", spec["lever"]["theta_open_deg"], spec["lever"]["platen_offset"])
# conferências
items = spec["cut_plan"]["items"]
from collections import Counter
print(Counter(i[0] for i in items))
for a in items:
    assert a[1] + a[3] <= 1600 and a[2] + a[4] <= 1100, a
    for b in items:
        if a is b: continue
        if a[1] < b[1] + b[3] and b[1] < a[1] + a[3] and a[2] < b[2] + b[4] and b[2] < a[2] + a[4]:
            raise SystemExit(f"sobreposição {a} {b}")
print("plano de corte sem sobreposição")
