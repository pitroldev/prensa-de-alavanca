"""Análise estrutural e simulação de esforços da Prensa de alavanca R3.

Lê spec/prensa-r3-geometria.json e grava analise/simulacao.json, lido pela
seção interativa (assets/simulacao.js) e pelas tabelas fixas
(tools/esforcos_html.py).

Unidades internas: mm, N, MPa. Na saída, forças em kgf quando dito.
Quase tudo é linear na força: as verificações guardam a utilização por kgf
na mão (u) e o acréscimo equivalente do peso da alavanca (Fw, kgf), de modo
que U(F) = u · (F + Fw). O contato sem tração (forro, eixo × prato) é
homogêneo de grau 1: a pressão normalizada não depende da força.

Rodar:  PYTHONIOENCODING=utf-8 python tools/simulacao.py
"""
import json, math, pathlib, sys

import numpy as np
from scipy.interpolate import RegularGridInterpolator
from scipy.sparse import coo_matrix, csr_matrix
from scipy.sparse.linalg import spsolve

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import fem  # noqa: E402

KGF = fem.KGF
SPEC = json.loads((ROOT / "spec" / "prensa-r3-geometria.json").read_text(encoding="utf-8"))
LEV, PARTS, HW, DES = SPEC["lever"], SPEC["parts"], SPEC["hardware"], SPEC["design"]
PLY, ACO, FELTRO = DES["compensado"], DES["aco"], DES["feltro"]

# ------------------------------------------------------------- geometria ---
PIV = (LEV["pivot_axis"]["X"], LEV["pivot_axis"]["Z"])
A_K = LEV["rod_radius"]                       # 40
A_H = LEV["handle_radius"]                    # 800
RATIO = A_H / A_K                             # 20
D_PINO = HW["K"]["cyl"]["d"]                  # 19,05
R_PINO = D_PINO / 2
MU = DES["atrito_pinos"]
T = SPEC["plywood_thickness"]                 # 18
Y_C = 150.0                                   # plano de simetria (Y)
X_C = HW["K"]["cyl"]["X"]                     # 180 = centro do prato e da matriz em X
J_BOX = PARTS["J"]["boxes"]                   # empunhadura: duas tiras deitadas sobre a ponta dos braços
X_MAO = 0.5 * (J_BOX[0]["X"][0] + J_BOX[0]["X"][1])    # 940
J_B = J_BOX[0]["X"][1] - J_BOX[0]["X"][0]               # 45 (X)
J_H = J_BOX[-1]["Z"][1] - J_BOX[0]["Z"][0]              # 36 (Z)
J_Y = J_BOX[0]["Y"]
PRATO_X = PARTS["G"]["box"]["X"]              # 60–300
PRATO_Y = PARTS["G"]["box"]["Y"]              # 60–240
LAM_Z = PARTS["F"]["boxes"][0]["Z"]           # 172–282
G_Z = PARTS["G"]["box"]["Z"]                  # 154–172
H_LAM = LAM_Z[1] - LAM_Z[0]                   # 110
H_G = G_Z[1] - G_Z[0]                         # 18
BRACOS_Y = [(b["Y"][0], b["Y"][1]) for b in PARTS["H"]["boxes"]]
BRACO_Y = [(BRACOS_Y[0][0], BRACOS_Y[1][1]), (BRACOS_Y[2][0], BRACOS_Y[3][1])]    # 23–59, 241–277
T_BRACO = BRACO_Y[0][1] - BRACO_Y[0][0]       # 36
H_BRACO = PARTS["H"]["size"][1]               # 90
L_Y = HW["L"]["cyls"][0]["Y"]                 # 0–59
TORRE_Y = PARTS["D"]["boxes"][0]["Y"]         # 0–18
TRAV = [b for b in PARTS["B"]["x_faces"] if b[0] >= PRATO_X[0] and b[1] <= PRATO_X[1]]   # 7 travessas sob o prato
LONG_Y = [b["Y"] for b in PARTS["A"]["boxes"]]
Y_APOIO = 0.5 * (LONG_Y[0][0] + LONG_Y[0][1]) - Y_C    # −123
H_TRAV = PARTS["B"]["size"][1]                # 100
TAMPO_Z = PARTS["C"]["box"]["Z"]
MATRIZES = {"A5": (210.0, 148.0), "A6": (148.0, 105.0), "100x70": (100.0, 70.0)}
FORROS = {"feltro": ("feltro de 3 mm", FELTRO["k_feltro_3mm"]),
          "manta": ("manta de 2 mm", FELTRO["k_manta_2mm"]),
          "sem": ("sem forro", FELTRO["k_sem_forro"])}
G_ROL = [float(g) for g in PLY["G_rolante"]]  # 55, 150
E_PL, G_PL, E_ESP = PLY["E_plano"], PLY["G_plano"], PLY["E_espessura"]
KAPPA = 5 / 6
NU_PL = 0.08                                  # Poisson no plano do compensado (adotado)

# resistências (características) e coeficientes do EC5
K_MOD, GAMMA_M = 0.9, 1.3
FD = K_MOD / GAMMA_M                          # 0,692: de característico para cálculo
F_T = PLY["f_flexao_k"]                       # tração/flexão no plano (25)
F_C = PLY["f_compressao_k"]                   # compressão (20)
F_V = PLY["f_cisalhamento_plano_k"]           # 3,5
F_R = PLY["f_cisalhamento_rolante_k"]         # 1,0
FY = ACO["fy"]
GAMMA_M0 = 1.0
RHO_K = PLY["rho_k"]
RHO_M = 460.0                                 # densidade média adotada (ρk/0,87)
F_U_PINO = 420.0
F_M_EMPUNHADURA = 30.0                        # madeira do bastão roliço (adotado)

# rigidez de embutimento (EC5 7.1: K_ser = ρm^1,5·d/23 por plano de corte). Numa ligação
# madeira–madeira o deslizamento é a soma do embutimento das duas peças; cada peça
# entra com 2·K_ser, espalhado na sua espessura como módulo de fundação (N/mm por mm).
K_SER = RHO_M ** 1.5 * D_PINO / 23.0


def k_emb(t):
    return 2 * K_SER / t


T_PRATO_LADO = (PRATO_Y[1] - PRATO_Y[0]) / 2    # 90: cada lado do prato conta como uma peça
K_F = k_emb(T_BRACO)                            # referência (braço de 36)


def r4(x):
    return float(f"{x:.4g}")


# ---------------------------------------------------------------- massas ---
def massas():
    """Massas e centros de massa. Usa design.massas_kg e, se 3d/out/validacao.json
    já for da R3 e tiver massas, prefere esses valores."""
    m_spec = dict(DES["massas_kg"])
    fonte = "da lista de massas do projeto"
    vp = ROOT / "3d" / "out" / "validacao.json"
    v3 = None
    try:
        v = json.loads(vp.read_text(encoding="utf-8"))
        if str(v.get("meta", {}).get("revisao", "")).upper() == "R3" and "centro_de_massa" in v:
            g3, c3 = v["massas"]["por_grupo_kg"], v["centro_de_massa"]
            v3 = dict(alavanca=(g3["lever"], c3["alavanca_so"]["X_theta0"], c3["alavanca_so"]["Z_theta0"]),
                      prato=(g3["platen"], c3["prato_so"]["X_theta0"], c3["prato_so"]["Z_theta0"]),
                      total=(g3["total_sem_pilha"], c3["alavanca_horizontal_sem_pilha"]["X"], c3["alavanca_horizontal_sem_pilha"]["Z"]))
            m_spec.update(alavanca=v3["alavanca"][0], prato=v3["prato"][0], conjunto=v3["total"][0])
            fonte = "do modelo 3D (com a bandeja e o calço de 18 mm, sem a pilha)"
    except Exception:
        v3 = None
    rho = 560e-9                                       # kg/mm³, só para os centros
    def caixa(b):
        return (b["X"][1] - b["X"][0]) * (b["Y"][1] - b["Y"][0]) * (b["Z"][1] - b["Z"][0]), \
            np.array([sum(b["X"]) / 2, sum(b["Y"]) / 2, sum(b["Z"]) / 2])
    grupos = {"alavanca": [], "prato": [], "quadro": []}
    for k, p in PARTS.items():
        bxs = p.get("boxes") or ([p["box"]] if "box" in p else [])
        g = {"lever": "alavanca", "platen": "prato", "frame": "quadro"}.get(p.get("group"))
        if g is None and k == "P":
            g = "quadro"
        if g is None:
            continue
        dens = 750e-9 if "MDF" in p.get("material", "") else rho
        for b in bxs:
            v, c = caixa(b)
            grupos[g].append((v * dens, c))
    aco = 7850e-9
    k = HW["K"]["cyl"]
    grupos["prato"].append((math.pi * R_PINO ** 2 * (k["Y"][1] - k["Y"][0]) * aco, np.array([k["X"], 150, k["Z"]])))
    for c in HW["L"]["cyls"]:
        grupos["quadro"].append((math.pi * R_PINO ** 2 * (c["Y"][1] - c["Y"][0]) * aco, np.array([c["X"], sum(c["Y"]) / 2, c["Z"]])))
    out = {}
    for g, it in grupos.items():
        m = sum(a for a, _ in it)
        cg = sum(a * c for a, c in it) / m
        out[g] = dict(m_geom=m, cg=cg)
    out["alavanca"]["m"] = m_spec["alavanca"]
    out["prato"]["m"] = m_spec["prato"]
    out["quadro"]["m"] = m_spec["conjunto"] - m_spec["alavanca"] - m_spec["prato"]
    M = sum(out[g]["m"] for g in grupos)
    cg = sum(out[g]["m"] * out[g]["cg"] for g in grupos) / M
    if v3:
        for g in ("alavanca", "prato"):
            out[g]["cg"] = np.array([v3[g][1], 150.0, v3[g][2]])
        cg = np.array([v3["total"][1], 150.0, v3["total"][2]])
    return dict(grupos=out, total=M, cg=cg, fonte=fonte)


MASSAS = massas()
W_L = MASSAS["grupos"]["alavanca"]["m"] * KGF                  # N
X_L = MASSAS["grupos"]["alavanca"]["cg"][0] - PIV[0]            # braço do peso da alavanca (θ = 0)
W_P = MASSAS["grupos"]["prato"]["m"] * KGF
F_W = W_L * X_L / A_H / KGF                                     # kgf equivalentes na mão
MR = MU * R_PINO


# ------------------------------------------------------- 1. estática -------
def estatica():
    """Força no eixo K, no pivô e no prato. Positivo: K empurra o prato para baixo."""
    den = A_K + 2 * MR
    a_atr = (A_H + MR) / den                         # kgf no K por kgf na mão, com atrito
    b_atr = W_L * (X_L + MR) / den / KGF             # kgf no K com a mão parada (peso da alavanca)
    a0, b0 = RATIO, W_L * X_L / A_K / KGF
    wp = W_P / KGF
    tab = []
    for F in (10, 15, 20, 25, 30, 40):
        S = a_atr * F + b_atr + wp
        S0 = a0 * F + b0 + wp
        pm = S * KGF / (210 * 148)
        tab.append(dict(F=F, S=r4(S), S_ideal=r4(S0), p_kgfcm2=r4(S / (21.0 * 14.8)), p_MPa=r4(pm)))
    th = []
    for t in (LEV["theta_min_deg"], -5.0, 0.0, 5.0, 10.0):
        c = math.cos(math.radians(t))
        th.append(dict(theta=t, pilha=r4(SPEC["stack"]["gap_at_theta0"] + A_K * math.sin(math.radians(t))),
                       rel_vertical=r4(a_atr), rel_perpendicular=r4(a_atr / c),
                       desliza_mm_por_mm=r4(math.tan(math.radians(t))),
                       dX=r4(A_K * (c - 1))))
    # pivô (no braço, para baixo) por kgf na mão, com atrito
    piv_a, piv_b = a_atr - 1, b_atr - W_L / KGF
    return dict(relacao_ideal=RATIO, relacao_efetiva=r4(a_atr), mu=MU, r_pino=R_PINO,
                K_por_kgf=r4(a_atr), K_mao_zero=r4(b_atr), pivo_por_kgf=r4(piv_a), pivo_mao_zero=r4(piv_b),
                prato_por_kgf=r4(a_atr), prato_mao_zero=r4(b_atr + wp),
                ideal=dict(K_por_kgf=a0, K_mao_zero=r4(b0), pivo_por_kgf=a0 - 1, prato_mao_zero=r4(b0 + wp)),
                peso_alavanca_kgf=r4(W_L / KGF), x_cg_alavanca=r4(X_L), peso_prato_kgf=r4(wp), Fw=r4(F_W),
                momento_atrito_prato_por_N=r4(MR),
                tabela=tab, theta=th)


EST = estatica()


# ----------------------------------------------------------- eixo e pinos ---
def pino_K(P, fk=1.0):
    chao = [(a, b, k_emb(T_BRACO) * fk) for a, b in BRACO_Y]
    corpo = dict(trechos=[(PRATO_Y[0], PRATO_Y[1], k_emb(T_PRATO_LADO) * fk)], P=P, unilateral=True)
    return fem.pino(D_PINO, HW["K"]["cyl"]["Y"][0], HW["K"]["cyl"]["Y"][1], chao, [corpo], E=ACO["E"], h=1.0, detalhes=True)


def pino_L(P, fk=1.0):
    chao = [(TORRE_Y[0], TORRE_Y[1], k_emb(TORRE_Y[1] - TORRE_Y[0]) * fk)]
    corpo = dict(trechos=[BRACO_Y[0] + (k_emb(T_BRACO) * fk,)], P=P)
    return fem.pino(D_PINO, L_Y[0], L_Y[1], chao, [corpo], E=ACO["E"], h=0.5, detalhes=True)


def aco():
    """Flexão e corte do eixo K e dos pinos L, por kgf (equivalente) na mão."""
    W = math.pi * D_PINO ** 3 / 32
    A = math.pi * R_PINO ** 2
    out = {}
    PK = RATIO * KGF                       # N no eixo K por kgf na mão (sem atrito, a favor da segurança)
    PL = (RATIO - 1) * KGF / 2             # N em cada pino L
    for nome, fn, P, V in (("K", pino_K, PK, PK / 2), ("L", pino_L, PL, PL)):
        s = {}
        det = None
        for fk in (0.5, 1.0, 2.0):
            ym, M, smax, d = fn(P, fk)
            s[fk] = smax
            if fk == 1.0:
                det, Mn, yn = d, M, ym
        tau = 4 / 3 * V / A
        r = dict(sigma=r4(s[1.0]), faixa=[r4(min(s.values())), r4(max(s.values()))],
                 u_flexao=r4(max(s.values()) / (FY / GAMMA_M0)), tau=r4(tau),
                 u_corte=r4(tau / (FY / math.sqrt(3) / GAMMA_M0)),
                 y=[r4(v) for v in yn[::12]], M=[r4(v) for v in Mn[::12]])
        if nome == "K":
            q = det["qb"][0]
            r["q_prato"] = dict(y=[float(v) for v in det["y"]], q=[r4(v / PK) for v in q])
            r["desloc_por_N"] = r4((det["wb"][0] - 0.0) / PK)
        else:
            # momento que o pino passa à torre (em torno de X), por N no pino
            yc = 0.5 * (TORRE_Y[0] + TORRE_Y[1])
            r["M_torre_por_N"] = r4(abs((det["qc"] * (det["y"] - yc)).sum()) / PL)
            r["desloc_por_N"] = r4(det["wb"][0] / PL)
        out[nome] = r
    return out


AC = aco()


# ------------------------------------------------- 2. pressão na matriz -----
def secoes(g_rol):
    """EI e GA das seções (N·mm², N). Prato: lâminas (110) + face G (18)."""
    b = PRATO_X[1] - PRATO_X[0]           # 240, largura em X para a seção Y
    by = PRATO_Y[1] - PRATO_Y[0]          # 180, largura em Y para a seção X
    # seção Y (flexão ao longo de Y): lâminas com E_espessura, G com E_plano
    z1, z2 = H_G + H_LAM / 2, H_G / 2
    EA1, EA2 = E_ESP * H_LAM, E_PL * H_G
    zn = (EA1 * z1 + EA2 * z2) / (EA1 + EA2)
    Dy = E_ESP * (H_LAM ** 3 / 12 + H_LAM * (z1 - zn) ** 2) + E_PL * (H_G ** 3 / 12 + H_G * (z2 - zn) ** 2)
    D66 = g_rol * (H_LAM ** 3 / 12 + H_LAM * (z1 - zn) ** 2) + G_PL * (H_G ** 3 / 12 + H_G * (z2 - zn) ** 2)
    Ay = KAPPA * g_rol * (H_LAM + H_G)
    # seção X (flexão ao longo de X): lâminas e G com E_plano
    H = H_LAM + H_G
    Dx = E_PL * H ** 3 / 12
    Ax = KAPPA * (G_PL * H_LAM + g_rol * H_G)
    # furo do eixo K (Ø19, a 88 mm da face de baixo) reduz a seção X perto de x = 0
    zf = G_Z[0]
    zfuro = PIV[1] - zf                   # 88
    dI = (D_PINO ** 3 / 12 + D_PINO * (zfuro - H / 2) ** 2) * E_PL
    # berço: 7 travessas de pé (18 × 100, E_plano) + tampo 18 (largura 240)
    nt = len(TRAV)
    At, zt = nt * T * H_TRAV, H_TRAV / 2
    Ac, zc = b * T, H_TRAV + T / 2
    znb = (At * zt + Ac * zc) / (At + Ac)
    EIb = E_PL * (nt * T * H_TRAV ** 3 / 12 + At * (zt - znb) ** 2 + b * T ** 3 / 12 + Ac * (zc - znb) ** 2)
    GAb = KAPPA * (G_PL * At + g_rol * Ac)
    return dict(Dy=Dy, Dx=Dx, D66=D66, Ay=Ay, Ax=Ax, b=b, by=by, dI_furo=dI,
                EIy=Dy * b, GAy=Ay * b, EIx=Dx * by, GAx=Ax * by,
                EIb=EIb, GAb=GAb, Dby=EIb / b, Aby=GAb / b,
                Dbx=E_PL * T ** 3 / 12, Abx=KAPPA * g_rol * T, Db66=G_PL * T ** 3 / 12)


def carga_K_y():
    """Distribuição (fração por nó, Y absoluto, passo 1 mm) da força do eixo K no prato."""
    q = AC["K"]["q_prato"]
    y = np.array(q["y"])
    v = np.array(q["q"])
    m = (y >= PRATO_Y[0]) & (y <= PRATO_Y[1])
    return y[m] - Y_C, v[m] / v[m].sum()


def celulas(mx, my, passo=5.0):
    nx, ny = max(1, round(mx / passo)), max(1, round(my / passo))
    cx = -mx / 2 + (np.arange(nx) + 0.5) * mx / nx
    cy = -my / 2 + (np.arange(ny) + 0.5) * my / ny
    return cx, cy


def resumo_campo(G):
    """G: (ny, nx) normalizada pela média da área da matriz."""
    G = G / G.mean()
    cant = [G[0, 0], G[0, -1], G[-1, 0], G[-1, -1]]
    return dict(min=r4(G.min()), max=r4(G.max()), f80=r4((G >= 0.8).mean()), f90=r4((G >= 0.9).mean()),
                f50=r4((G >= 0.5).mean()), canto=r4(min(cant)), contato=r4((G > 1e-6).mean())), G


def modelo_vigas(mat, k, g_rol):
    """Duas seções de Timoshenko acopladas pelo forro: p(x, y) = p̄·f(x)·g(y)."""
    mx, my = MATRIZES[mat]
    S = secoes(g_rol)
    P = 1.0
    # seção Y: prato (Y ±90) sobre o forro sobre o berço (apoiado em ±123)
    ys = np.arange(-132.0, 132.0 + 1e-9, 1.0)
    yq, fq = carga_K_y()
    q = np.zeros(len(ys))
    idx = np.searchsorted(ys, yq)
    q[idx] = fq * P
    hy = (PRATO_Y[1] - PRATO_Y[0]) / 2
    topo = (lambda y: S["EIy"], lambda y: S["GAy"], -hy, hy)
    base = (lambda y: S["EIb"], lambda y: S["GAb"], ys[0], ys[-1])
    py, wty, wby = fem.vigas_acopladas(ys, topo, base, k * mx, (-my / 2, my / 2), q, apoios=(Y_APOIO, -Y_APOIO))
    # seção X: prato sobre o forro, berço rígido nesta direção (travessas a cada 36 mm)
    xs = np.arange(-120.0, 120.0 + 1e-9, 1.0)
    furo = lambda x: S["EIx"] - (S["dI_furo"] if abs(x) < R_PINO else 0.0)
    gax = lambda x: S["GAx"] * ((H_LAM + H_G - D_PINO) / (H_LAM + H_G) if abs(x) < R_PINO else 1.0)
    qx = np.where(np.abs(xs) <= 5.0, 1.0, 0.0)
    qx *= P / qx.sum()
    px, _, _ = fem.vigas_acopladas(xs, (furo, gax, xs[0], xs[-1]), None, k * my, (-mx / 2, mx / 2), qx,
                                   momento=MR * P)
    cx, cy = celulas(mx, my)
    fx = np.interp(cx, xs, px)
    gy = np.interp(cy, ys, py)
    G = np.outer(gy, fx)
    return G, dict(wy=r4(np.nanmax(wty)), wb=r4(np.nanmax(wby)))


def modelo_placa(mat, k, g_rol, h=3.0):
    """Placa de Mindlin ortotrópica (prato) sobre o forro sem tração, sobre o berço
    (outra placa, ortotrópica, apoiada nas longarinas), com o eixo K como viga
    ligada ao prato e aos braços por molas de embutimento. w positivo para baixo.
    Devolve a pressão nas células (normalizada), w dos braços por N e o campo."""
    mx, my = MATRIZES[mat]
    S = secoes(g_rol)
    Lx, Ly0 = 120.0, 132.0
    nx, ny = int(round(2 * Lx / h)), int(round(2 * Ly0 / h))
    xs = np.linspace(-Lx, Lx, nx + 1)
    ys = np.linspace(-Ly0, Ly0, ny + 1)
    nn = (nx + 1) * (ny + 1)
    X, Y = np.meshgrid(xs, ys, indexing="ij")
    X, Y = X.ravel(), Y.ravel()
    hy = (PRATO_Y[1] - PRATO_Y[0]) / 2
    ecy = (ys[:-1] + ys[1:]) / 2
    em_T = np.broadcast_to(np.abs(ecy)[None, :] < hy, (nx, ny)).copy()
    DbT = np.array([[S["Dx"], NU_PL * math.sqrt(S["Dx"] * S["Dy"]), 0], [NU_PL * math.sqrt(S["Dx"] * S["Dy"]), S["Dy"], 0], [0, 0, S["D66"]]])
    DsT = np.diag([S["Ax"], S["Ay"]])
    DbB = np.array([[S["Dbx"], NU_PL * S["Dbx"], 0], [NU_PL * S["Dbx"], S["Dby"], 0], [0, 0, S["Db66"]]])
    DsB = np.diag([S["Abx"], S["Aby"]])
    KT = fem.mindlin_K(nx, ny, h, DbT, DsT, em_T)
    KB = fem.mindlin_K(nx, ny, h, DbB, DsB)
    # eixo K: viga de Euler-Bernoulli nos nós y da grade, |y| <= 128
    jk = np.where(np.abs(ys) <= 128.0 + 1e-9)[0]
    nk = len(jk)
    EIk = ACO["E"] * math.pi * D_PINO ** 4 / 64
    L = h
    ke = EIk / L ** 3 * np.array([[12, 6 * L, -12, 6 * L], [6 * L, 4 * L * L, -6 * L, 2 * L * L],
                                  [-12, -6 * L, 12, -6 * L], [6 * L, 2 * L * L, -6 * L, 4 * L * L]])
    oK = 6 * nn
    oA = oK + 2 * nk
    nd = oA + 1
    r, c, v = [], [], []
    for e in range(nk - 1):
        g = [oK + 2 * e, oK + 2 * e + 1, oK + 2 * e + 2, oK + 2 * e + 3]
        for a in range(4):
            for b in range(4):
                r.append(g[a]); c.append(g[b]); v.append(ke[a, b])
    KTc, KBc = KT.tocoo(), KB.tocoo()
    Kbase = (csr_matrix((nd, nd))
             + coo_matrix((KTc.data, (KTc.row, KTc.col)), shape=(nd, nd)).tocsr()
             + coo_matrix((KBc.data, (KBc.row + 3 * nn, KBc.col + 3 * nn)), shape=(nd, nd)).tocsr()
             + coo_matrix((v, (r, c)), shape=(nd, nd)).tocsr())
    ykn = ys[jk]
    tribk = np.full(nk, h)
    tribk[0] = tribk[-1] = h / 2

    def tr(y, a, b):
        lo = np.maximum(y - h / 2, a)
        hi = np.minimum(y + h / 2, b)
        return np.clip(hi - lo, 0, None)
    # molas K–braços (bilaterais)
    kb = k_emb(T_BRACO) * sum(tr(ykn, a - Y_C, b - Y_C) for a, b in BRACO_Y)
    # molas K–prato (sem tração), na linha x = 0
    i0 = nx // 2
    kp = k_emb(T_PRATO_LADO) * tr(ykn, -hy, hy)
    nodeT = i0 * (ny + 1) + jk                                     # nó do prato sob cada nó do K
    # forro: área tributária dentro da matriz
    wx = np.clip(np.minimum(X + h / 2, mx / 2) - np.maximum(X - h / 2, -mx / 2), 0, None)
    wy = np.clip(np.minimum(Y + h / 2, my / 2) - np.maximum(Y - h / 2, -my / 2), 0, None)
    Af = wx * wy
    # gdl presos: prato fora do bloco; berço nas longarinas (w); K e braço livres
    fora = np.abs(Y) > hy + 1e-9
    fix = list(np.concatenate([3 * np.where(fora)[0] + d for d in range(3)]))
    fix += list(3 * nn + 3 * np.where(np.isclose(np.abs(Y), -Y_APOIO))[0])
    fix = np.array(sorted(fix))
    free = np.setdiff1d(np.arange(nd), fix)
    P = 1.0
    f = np.zeros(nd)
    f[oA] = P
    # momento do atrito no eixo K, repartido na linha x = 0 do prato (beta_x)
    lin = i0 * (ny + 1) + np.where(np.abs(ys) <= hy + 1e-9)[0]
    f[3 * lin + 1] += MR * P / len(lin)
    at_f = Af > 0
    at_k = kp > 0
    for _ in range(60):
        rr, cc, vv = [], [], []
        def mola(i, j, k):
            rr.extend([i, j, i, j]); cc.extend([i, j, j, i]); vv.extend([k, k, -k, -k])
        for n_, kk in zip(range(nk), kb):
            if kk > 0:
                mola(oA, oK + 2 * n_, kk)
        for n_, (kk, nt) in enumerate(zip(kp, nodeT)):
            if kk > 0 and at_k[n_]:
                mola(oK + 2 * n_, 3 * nt, kk)
        kf = k * Af * at_f
        nz = np.where(kf > 0)[0]
        rr = np.concatenate([rr, 3 * nz, 3 * nn + 3 * nz, 3 * nz, 3 * nn + 3 * nz]).astype(int)
        cc = np.concatenate([cc, 3 * nz, 3 * nn + 3 * nz, 3 * nn + 3 * nz, 3 * nz]).astype(int)
        vv = np.concatenate([vv, kf[nz], kf[nz], -kf[nz], -kf[nz]])
        Km = (Kbase + coo_matrix((vv, (rr, cc)), shape=(nd, nd)).tocsr()).tocsc()
        u = np.zeros(nd)
        u[free] = spsolve(Km[free][:, free], f[free])
        wT, wB = u[0:3 * nn:3], u[3 * nn:6 * nn:3]
        wK = u[oK:oA:2]
        gap = wT - wB
        nf_ = (Af > 0) & (gap > 0)
        nk_ = (kp > 0) & (wK - wT[nodeT] > 0)
        if (nf_ == at_f).all() and (nk_ == at_k).all():
            break
        at_f, at_k = nf_, nk_
    p = (k * gap * at_f).reshape(nx + 1, ny + 1)              # MPa por N
    cx, cy = celulas(mx, my)
    it = RegularGridInterpolator((xs, ys), p)
    CY, CX = np.meshgrid(cy, cx, indexing="ij")
    G = it(np.column_stack([CX.ravel(), CY.ravel()])).reshape(len(cy), len(cx))
    # parcela da força em cada travessa (faixa de 36 mm centrada nela)
    Pn = (k * gap * at_f * Af)
    trav = []
    for a, b in TRAV:
        xc = 0.5 * (a + b) - X_C
        m = (X > xc - 18 - 1e-9) & (X < xc + 18 - 1e-9)
        trav.append(Pn[m].sum() / Pn.sum())
    return G, dict(wA=u[oA], wT_max=float(wT[~fora].max()), wB_max=float(wB.max()),
                   kq=[r4(x) for x in ((kp * at_k * (wK - wT[nodeT]))[np.abs(ykn) <= hy] / P)],
                   trav=trav, ky=[float(y) for y in ykn[np.abs(ykn) <= hy]])


def pressao():
    casos, comp = {}, []
    extra = {}
    for fo, (nome, k) in FORROS.items():
        for g in G_ROL:
            for mat in MATRIZES:
                Gb, _ = modelo_vigas(mat, k, g)
                Gp, info = modelo_placa(mat, k, g)
                sb, Gb = resumo_campo(Gb)
                sp, Gp = resumo_campo(Gp)
                pess = "placa" if sp["min"] <= sb["min"] else "vigas"
                Gx = Gp if pess == "placa" else Gb
                s = sp if pess == "placa" else sb
                key = f"{fo}|{mat}|{int(g)}"
                mx, my = MATRIZES[mat]
                casos[key] = dict(forro=fo, matriz=mat, G=int(g), mx=mx, my=my, nx=Gx.shape[1], ny=Gx.shape[0],
                                  modelo=pess, vigas=sb, placa=sp, **s,
                                  v=[int(round(100 * x)) for x in Gx[::-1].ravel()])   # linha 0 = maior Y
                comp.append(abs(sp["min"] - sb["min"]))
                if mat == "A5":
                    extra[key] = info
    return casos, extra, max(comp)


# ------------------------------------------------------- 4. madeira --------
def johansen(fh1, fh2, t1, t2, d, My):
    """EC5 (8.6), corte simples, sem efeito de corda. Devolve (F_v,Rk em N, modo)."""
    b = fh2 / fh1
    r = t2 / t1
    m = {
        "a": fh1 * t1 * d,
        "b": fh2 * t2 * d,
        "c": fh1 * t1 * d / (1 + b) * (math.sqrt(b + 2 * b * b * (1 + r + r * r) + b ** 3 * r * r) - b * (1 + r)),
        "d": 1.05 * fh1 * t1 * d / (2 + b) * (math.sqrt(2 * b * (1 + b) + 4 * b * (2 + b) * My / (fh1 * d * t1 ** 2)) - b),
        "e": 1.05 * fh1 * t2 * d / (1 + 2 * b) * (math.sqrt(2 * b * b * (1 + b) + 4 * b * (1 + 2 * b) * My / (fh1 * d * t2 ** 2)) - b),
        "f": 1.15 * math.sqrt(2 * b / (1 + b)) * math.sqrt(2 * My * fh1 * d),
    }
    k = min(m, key=m.get)
    return m[k], k, {a: r4(v) for a, v in m.items()}


def juntas():
    d = D_PINO
    fh = 0.11 * (1 - 0.01 * d) * RHO_K
    My = 0.3 * F_U_PINO * d ** 2.6
    t_t = TORRE_Y[1] - TORRE_Y[0]
    out = {}
    F, mo, mm = johansen(fh, fh, t_t, T_BRACO, d, My)
    dem = (RATIO - 1) * KGF / 2                       # N por pino L, por kgf na mão
    out["torre_braco"] = dict(Rk=r4(F), Rd=r4(F * FD), modo=mo, modos=mm, t1=t_t, t2=T_BRACO, fh=r4(fh), My=r4(My),
                              u=r4(dem / (F * FD)))
    t_p = (PRATO_Y[1] - PRATO_Y[0]) / 2
    F, mo, mm = johansen(fh, fh, T_BRACO, t_p, d, My)
    dem = RATIO * KGF / 2                             # N por lado do eixo K
    out["braco_prato"] = dict(Rk=r4(F), Rd=r4(F * FD), modo=mo, modos=mm, t1=T_BRACO, t2=t_p, u=r4(dem / (F * FD)))
    # junta torre–longarina: força por torre
    Pt = (RATIO - 1) * KGF / 2
    A_cola = 260.0 * (TAMPO_Z[1])                    # X 0–260, Z 0–118
    tau = Pt / A_cola
    out["cola_torre"] = dict(A=A_cola, tau_por_kgf=r4(tau), f=F_R, u=r4(tau / (F_R * FD)))
    # parafusos 5 × 70 sozinhos (14 por torre), corte simples torre 18 | longarina 18
    ds = 1.1 * 3.3                                    # diâmetro efetivo (1,1 × alma da rosca)
    fhs = 0.11 * RHO_K * ds ** -0.3                   # EC5 (8.21), compensado
    Mys = 0.3 * F_U_PINO * ds ** 2.6
    Fs, mos, _ = johansen(fhs, fhs, T, T, ds, Mys)
    out["parafusos_torre"] = dict(n=14, d_ef=r4(ds), fh=r4(fhs), Rk_um=r4(Fs), modo=mos,
                                  Rd=r4(14 * Fs * FD), u=r4(Pt / (14 * Fs * FD)))
    return out


def tensoes_uso(sn):
    """Utilização característica por nó (σx, σz, τ) no compensado."""
    sx, sz, t = sn[:, 0], sn[:, 1], sn[:, 2]
    ux = np.where(sx >= 0, sx / F_T, -sx / F_C)
    uz = np.where(sz >= 0, sz / F_T, -sz / F_C)
    uv = np.abs(t) / F_V
    U = np.maximum(np.maximum(ux, uz), uv)
    modo = np.argmax(np.stack([ux, uz, uv]), 0)
    return U, modo


def regioes(P, U, modo, furos):
    """Maior utilização (característica, por kgf) em cada região. Em volta de cada
    furo, até d/2 da parede, a tensão é de esmagamento do pino (verificada pelo
    embutimento, Johansen): fica registrada como 'parede' e não entra no corpo."""
    livre = np.ones(len(P), bool)
    out = {}
    nomes = ("normal em x", "normal em z", "cisalhamento")
    for nome, (x, z, r) in furos.items():
        m = np.hypot(P[:, 0] - x, P[:, 1] - z) <= 2 * r
        livre &= ~m
        if m.any():
            i = np.where(m)[0][np.argmax(U[m])]
            out[nome + " (parede)"] = dict(U=r4(U[i]), x=r4(P[i, 0]), z=r4(P[i, 1]), modo=nomes[modo[i]])
    i = np.where(livre)[0][np.argmax(U[livre])]
    out["corpo"] = dict(U=r4(U[i]), x=r4(P[i, 0]), z=r4(P[i, 1]), modo=nomes[modo[i]])
    return out


def braco():
    """Braço (duas camadas, 36 × 90 × 880) em estado plano. Cargas por braço e por kgf na mão."""
    W, H, t = 880.0, float(H_BRACO), float(T_BRACO)
    x0 = PARTS["H"]["boxes"][0]["X"][0]
    z0 = PARTS["H"]["boxes"][0]["Z"][0]
    fur = {h["id"]: (h["X"] - x0, h["Z"] - z0, h["d"] / 2) for h in PARTS["H"]["holes"]}
    P, Tr, bordas = fem.malha(W, H, list(fur.values()), h=1.5, s0=0.5)
    b = dict(zip(fur, bordas))
    D = fem.orto_D(E_PL, E_PL, G_PL, NU_PL)
    xm0, xm1 = J_BOX[0]["X"][0] - x0, J_BOX[0]["X"][1] - x0       # 827,5–872,5: a empunhadura apoia na aresta de cima
    topo = np.where((np.abs(P[:, 1] - H) < 1e-9) & (P[:, 0] >= xm0 - 1e-9) & (P[:, 0] <= xm1 + 1e-9))[0]
    xs_t = P[topo, 0]
    o = np.argsort(xs_t)
    wt_ = np.zeros(len(topo))
    xo = xs_t[o]
    seg = np.diff(xo)
    wt_[o[:-1]] += seg / 2
    wt_[o[1:]] += seg / 2
    dx = xs_t - (X_MAO - x0)
    wt_ = wt_ * (1 - (wt_ @ dx) / (wt_ @ dx ** 2) * dx)          # resultante exatamente em X 940
    Fm = np.column_stack([np.zeros(len(topo)), -KGF / 2 * wt_ / wt_.sum()])
    cargas = [fem.mancal(P, b["H1"], fur["H1"][:2], (0.0, -(RATIO - 1) * KGF / 2)),
              fem.mancal(P, b["H2"], fur["H2"][:2], (0.0, RATIO * KGF / 2)),
              (topo, Fm)]
    i0 = int(np.argmin(np.hypot(P[:, 0], P[:, 1] - H / 2)))
    i1 = int(np.argmin(np.hypot(P[:, 0] - W, P[:, 1] - H / 2)))
    u, s, reac = fem.peca_plana(P, Tr, D, t, cargas, fixos=[(i0, 0), (i0, 1), (i1, 1)])
    hand_x = X_MAO - x0
    assert np.abs(reac[[2 * i0, 2 * i0 + 1, 2 * i1 + 1]]).max() < 1e-6 * KGF, "cargas desequilibradas"
    sn = fem.nodal(P, Tr, s)
    U, modo = tensoes_uso(sn)
    reg = regioes(P, U, modo, fur)
    # ligamento entre H1 (pino desce) e H2 (eixo sobe): cisalhamento na seção do meio
    xm = 0.5 * (fur["H1"][0] + fur["H2"][0])
    ml = np.abs(P[:, 0] - xm) < 0.8
    tau_lig = float(np.abs(sn[ml, 2]).max())
    # flecha da alavanca na mão: anel a 2 raios de cada furo, sem o corpo rígido
    def anel(k):
        cx, cz, r = fur[k]
        m = np.abs(np.hypot(P[:, 0] - cx, P[:, 1] - cz) - 2 * r) < 1.0
        return u[m, 1].mean()
    w1, w2 = anel("H1"), anel("H2")
    m3 = np.abs(P[:, 0] - hand_x) < 1.0
    w3 = u[m3, 1].mean()
    flecha = -(w3 - (w1 + (w2 - w1) * (hand_x - fur["H1"][0]) / (fur["H2"][0] - fur["H1"][0])))
    # rasgamento entre furo e aresta (cisalhamento em dois planos até a aresta)
    rasg = {}
    for k, sent in (("H1", -1), ("H2", 1)):
        cx, cz, r = fur[k]
        e = (cz if sent < 0 else H - cz)
        Frk = 2 * t * (e - r) * F_V
        dem = {"H1": (RATIO - 1) / 2, "H2": RATIO / 2}[k] * KGF
        rasg[k] = dict(e=r4(e), Rk=r4(Frk), u=r4(dem / (Frk * FD)))
    Umax = reg["corpo"]["U"]
    return dict(W=W, H=H, t=t, furos={k: [r4(x) for x in v] for k, v in fur.items()},
                regioes=reg, Umax=r4(Umax), u=r4(Umax / FD), flecha_mao_por_kgf=r4(flecha),
                tau_ligamento=r4(tau_lig), u_ligamento=r4(tau_lig / (F_V * FD)),
                rasgamento=rasg, n_nos=len(P))


def torre():
    """Torre (18 × 260 × 380) no plano: pino puxa D1 para cima; a junta com a
    longarina e o tampo (Z 0–118) segura por molas de cisalhamento da cola."""
    W, H, t = 260.0, 380.0, T
    fur = {h["id"]: (h["X"] - 0.0, h["Z"], h["d"] / 2) for h in PARTS["D"]["holes"]}
    P, Tr, bordas = fem.malha(W, H, list(fur.values()), h=2.0, s0=0.5)
    b = dict(zip(fur, bordas))
    D = fem.orto_D(E_PL, E_PL, G_PL, NU_PL)
    Pt = (RATIO - 1) * KGF / 2
    A = fem.area_nos(P, Tr)
    junta = np.where(P[:, 1] <= TAMPO_Z[1] + 1e-9)[0]
    kj = min(G_ROL) / T                         # N/mm³: rolamento nas duas meias espessuras
    kk = kj * A[junta]
    cargas = [fem.mancal(P, b["D1"], fur["D1"][:2], (0.0, Pt))]
    u, s, reac = fem.peca_plana(P, Tr, D, t, cargas, molas=[(junta, kk, kk)])
    sn = fem.nodal(P, Tr, s)
    U, modo = tensoes_uso(sn)
    reg = regioes(P, U, modo, fur)
    cx, cz, r = fur["D1"]
    m = np.abs(np.hypot(P[:, 0] - cx, P[:, 1] - cz) - 2 * r) < 1.5
    sobe = u[m, 1].mean() / Pt
    Umax = reg["corpo"]["U"]
    # esmagamento médio na parede do furo D1 contra f_h (EC5)
    fh = 0.11 * (1 - 0.01 * D_PINO) * RHO_K
    emb = Pt / (D_PINO * T)
    return dict(regioes=reg, Umax=r4(Umax), u=r4(Umax / FD), desloc_por_N=r4(sobe), k_junta=r4(kj),
                embutimento_por_kgf=r4(emb), u_embutimento=r4(emb / (fh * FD)))


def torre_fora_do_plano(g_rol=min(G_ROL), h=2.0):
    """Flexão da torre para fora do plano: o pino L em corte simples (5 mm de
    arruelas) passa à torre um momento em torno de X. Placa de Mindlin 260 × 380,
    engastada na junta (Z 0–118) e presa em Y no encosto E. Por N no pino."""
    W, H = 260.0, 380.0
    nx, ny = int(W / h), int(H / h)
    D = E_PL * T ** 3 / 12
    Db = np.array([[D, NU_PL * D, 0], [NU_PL * D, D, 0], [0, 0, G_PL * T ** 3 / 12]])
    Ds = np.diag([KAPPA * g_rol * T] * 2)
    K = fem.mindlin_K(nx, ny, h, Db, Ds)
    xs, zs = np.linspace(0, W, nx + 1), np.linspace(0, H, ny + 1)
    X, Z = np.meshgrid(xs, zs, indexing="ij")
    X, Z = X.ravel(), Z.ravel()
    nn = len(X)
    fix = list(np.concatenate([3 * np.where(Z <= TAMPO_Z[1] + 1e-9)[0] + d for d in range(3)]))
    eb = PARTS["E"]["boxes"]
    me = (X >= eb[0]["X"][0] - 1e-9) & (X <= eb[1]["X"][1] + 1e-9) & (Z >= eb[0]["Z"][0] - 1e-9) & (Z <= eb[0]["Z"][1] + 1e-9)
    fix += list(3 * np.where(me)[0])
    fix = np.unique(fix)
    free = np.setdiff1d(np.arange(3 * nn), fix)
    cx, cz = PIV
    disco = np.hypot(X - cx, Z - cz) <= R_PINO + 1e-9
    f = np.zeros(3 * nn)
    M = 1.0                                          # N·mm
    f[3 * np.where(disco)[0] + 2] = M / disco.sum()
    u = np.zeros(3 * nn)
    u[free] = spsolve(K[free][:, free].tocsc(), f[free])
    m = fem.mindlin_momentos(nx, ny, h, Db, u)
    ecx, ecz = np.meshgrid((xs[:-1] + xs[1:]) / 2, (zs[:-1] + zs[1:]) / 2, indexing="ij")
    fora = np.hypot(ecx - cx, ecz - cz) > R_PINO + h
    mx, my, mxy = m[..., 0], m[..., 1], m[..., 2]
    m1 = 0.5 * (mx + my) + np.sqrt(0.25 * (mx - my) ** 2 + mxy ** 2)
    m2 = 0.5 * (mx + my) - np.sqrt(0.25 * (mx - my) ** 2 + mxy ** 2)
    mp = np.maximum(np.abs(m1), np.abs(m2))
    sig = 6 * mp[fora].max() / T ** 2               # MPa por N·mm
    # comparação: inclusão rígida numa placa infinita, m ≈ M/(π a)
    sig_incl = 6 / (math.pi * R_PINO) / T ** 2
    return dict(sigma_por_Nmm=r4(sig), sigma_inclusao_por_Nmm=r4(sig_incl))


def berco(trav_frac):
    """Travessas de pé (18 × 100), vão de 246 (centros das longarinas): flexão,
    cisalhamento e a ligação das pontas (2 parafusos 5 × 70 em cada ponta)."""
    frac = max(trav_frac)
    L = 2 * abs(Y_APOIO)
    q_larg = 148.0                                    # carga espalhada na largura da matriz A5
    P = RATIO * KGF * frac                           # N na travessa mais carregada, por kgf na mão
    M = P / 2 * (L / 2) - P / 2 * (q_larg / 4)
    W = T * H_TRAV ** 2 / 6
    sig = M / W
    tau = 1.5 * (P / 2) / (T * H_TRAV)
    ds = 1.1 * 3.3
    fh = 0.5 * 0.11 * RHO_K * ds ** -0.3              # topo do compensado: metade (adotado)
    Fs, mo, _ = johansen(fh, fh, 2 * T, 34.0, ds, 0.3 * F_U_PINO * ds ** 2.6)
    return dict(frac_max=r4(frac), sigma_por_kgf=r4(sig), u_flexao=r4(sig / (F_T * FD)),
                tau_por_kgf=r4(tau), u_cisalhamento=r4(tau / (F_V * FD)),
                topo=dict(Rk_parafuso=r4(Fs), modo=mo, u=r4((P / 2) / (2 * Fs * FD))))


def empunhadura():
    """Barra de compensado 45 (X) × 36 (Z), duas tiras deitadas e coladas, apoiada no
    topo dos braços; mãos nas pontas (balanços) ou no meio. Flexão com E_plano e
    f_flexao; cisalhamento na linha de cola entre as tiras contra o rolante.
    Ao levantar a alavanca, os 4 parafusos 5 × 70 só seguram o peso próprio."""
    W = J_B * J_H ** 2 / 6
    A = J_B * J_H
    sob = BRACO_Y[0][0] - J_Y[0]                      # 98 para cada lado
    M_pontas = KGF / 2 * sob / 2                     # mãos espalhadas no balanço
    L = (BRACO_Y[1][0] + BRACO_Y[1][1]) / 2 - (BRACO_Y[0][0] + BRACO_Y[0][1]) / 2
    M_meio = KGF * L / 4
    V = KGF / 2
    tau = 1.5 * V / A
    fm, fr = F_T * FD, F_R * FD
    # arrancamento: EC5 (8.40), f_ax = 0,52 d^-0,5 l^-0,1 ρk^0,8, metade no topo do compensado (adotado)
    d, lef = 5.0, 70.0 - T_BRACO
    fax = 0.52 * d ** -0.5 * lef ** -0.1 * RHO_K ** 0.8
    Rax = 0.5 * fax * d * lef
    g = MASSAS["grupos"]
    F_lev = (g["alavanca"]["m"] * X_L + g["prato"]["m"] * A_K) / A_H     # kgf para levantar a partir de θ = 0
    U_arr = F_lev * KGF / (4 * Rax * FD)
    return dict(secao=[J_B, J_H], sobra=sob, vao=L, sigma_pontas=r4(M_pontas / W), sigma_meio=r4(M_meio / W),
                tau=r4(tau), u_pontas=r4(M_pontas / W / fm), u_meio=r4(M_meio / W / fm), u_cola=r4(tau / fr),
                arrancamento=dict(R_um=r4(Rax), F_levantar_kgf=r4(F_lev), U=r4(U_arr)))


def _empunhadura_antiga():
    d = 32.0
    W = math.pi * d ** 3 / 32
    sob = BRACO_Y[0][0] - HW["J"]["cyl"]["Y"][0]      # 98 para cada lado
    M_pontas = KGF / 2 * sob / 2
    L = (BRACO_Y[1][0] + BRACO_Y[1][1]) / 2 - (BRACO_Y[0][0] + BRACO_Y[0][1]) / 2
    M_meio = KGF * L / 4
    f = F_M_EMPUNHADURA * FD
    return dict(sobra=sob, vao=L, sigma_pontas=r4(M_pontas / W), sigma_meio=r4(M_meio / W),
                u_pontas=r4(M_pontas / W / f), u_meio=r4(M_meio / W / f))


# --------------------------------------------------------------- 5. uso ----
def uso(placa_info, br, tor):
    g = MASSAS["grupos"]
    M = MASSAS["total"]
    xcg = MASSAS["cg"][0]
    x_apoio = PARTS["A"]["boxes"][0]["X"][1]          # 840
    x_mao = X_MAO                                     # 940
    F_tomb = M * (x_apoio - xcg) / (x_mao - x_apoio)
    # alavanca no encosto (theta_open): força perpendicular na empunhadura para tirá-la
    th = math.radians(LEV["theta_open_deg"])
    Mw = g["alavanca"]["m"] * X_L * math.cos(th) + g["prato"]["m"] * A_K * math.cos(th)   # kg·mm (negativo: segura aberta)
    Rp = (g["alavanca"]["m"] + g["prato"]["m"])
    F_enc = (-Mw + MR * Rp * 1.0) / A_H              # kgf, com atrito no pivô
    # curso da empunhadura sob carga, por kgf (equivalente) na mão
    PK = RATIO * KGF
    PL = (RATIO - 1) * KGF / 2
    dK = placa_info["wA"] * PK                       # forro + prato + berço + eixo K e embutimentos
    dL = AC["L"]["desloc_por_N"] * PL                # pino L e embutimentos
    dT = tor["desloc_por_N"] * PL                    # torre e junta
    partes = dict(forro_prato_berco_eixo=RATIO * dK, pivo_pino_L=(RATIO - 1) * dL, torre=(RATIO - 1) * dT,
                  bracos=br["flecha_mao_por_kgf"])
    total = sum(partes.values())
    so_feltro = RATIO * RATIO * KGF / (210 * 148) / FELTRO["k_feltro_3mm"]   # parcela só do feltro (A5), mm na mão por kgf
    jan = SPEC["stack"]["window"]
    # pilha mais baixa que ainda chega à força S antes de os braços baterem nas longarinas
    pil = {}
    for S in (500, 800):
        Feq = (S - W_P / KGF) / RATIO
        dth = math.degrees(total * Feq / A_H)
        pil[str(S)] = dict(giro_graus=r4(dth), curso_mao=r4(total * Feq),
                           pilha_min=r4(SPEC["stack"]["gap_at_theta0"] + A_K * math.sin(math.radians(LEV["theta_min_deg"] + dth))))
    return dict(massa_total=r4(M), x_cg=r4(xcg), x_apoio=x_apoio, x_mao=x_mao, F_tombamento_kgf=r4(F_tomb),
                F_encosto_kgf=r4(F_enc), curso_por_kgf=r4(total), curso_partes_por_kgf={k: r4(v) for k, v in partes.items()}, feltro_por_kgf=r4(so_feltro),
                janela_pilha=jan, theta_min=LEV["theta_min_deg"], theta_max_trabalho=10.0, pilha_min=pil)


# ---------------------------------------------------------- verificações ---
def verificacoes(J, br, tor, tfp, be, em, us):
    """Lista de verificações: u = utilização por kgf (equivalente) na mão,
    Fw = kgf somados à força da mão (peso da alavanca)."""
    v = []
    def add(id_, grupo, nome, u, Fw=F_W, nota=""):
        v.append(dict(id=id_, grupo=grupo, nome=nome, u=r4(u), Fw=r4(Fw), nota=nota))
    add("K_flexao", "aço", "eixo K: flexão", AC["K"]["u_flexao"],
        nota=("com metade e com o dobro da rigidez de embutimento; σ de "
              + f"{AC['K']['faixa'][0]:.3g} a {AC['K']['faixa'][1]:.3g}".replace(".", ",") + " MPa por kgf"))
    add("K_corte", "aço", "eixo K: corte", AC["K"]["u_corte"])
    add("L_flexao", "aço", "pino L: flexão", AC["L"]["u_flexao"], nota="apoiado de um lado só (corte simples), com 5 mm de arruelas")
    add("L_corte", "aço", "pino L: corte", AC["L"]["u_corte"])
    add("J_torre_braco", "juntas", "pino L entre torre e braço", J["torre_braco"]["u"],
        nota=f"Johansen, modo {J['torre_braco']['modo']}; não considera os 5 mm de arruelas")
    add("J_braco_prato", "juntas", "eixo K entre braço e prato", J["braco_prato"]["u"], nota=f"Johansen, modo {J['braco_prato']['modo']}")
    add("J_cola", "juntas", "cola entre torre e longarina", J["cola_torre"]["u"])
    add("J_parafusos", "juntas", "parafusos da torre, sem cola", J["parafusos_torre"]["u"])
    add("B_mef", "braço", "braço: tensões (MEF)", br["u"])
    add("B_lig", "braço", "braço: cisalhamento entre H1 e H2", br["u_ligamento"])
    add("B_rasga", "braço", "braço: rasgamento do furo à aresta", max(r["u"] for r in br["rasgamento"].values()))
    add("T_mef", "torre", "torre: tensões no plano (MEF)", tor["u"])
    add("T_emb", "torre", "torre: esmagamento no furo D1", tor["u_embutimento"])
    sig = tfp["sigma_por_Nmm"] * AC["L"]["M_torre_por_N"] * (RATIO - 1) * KGF / 2
    add("T_fora", "torre", "torre: flexão fora do plano", sig / (F_T * FD),
        nota="placa de Mindlin; momento do pino apoiado de um lado só")
    add("C_flexao", "berço", "travessa do berço: flexão", be["u_flexao"])
    add("C_cis", "berço", "travessa do berço: cisalhamento", be["u_cisalhamento"])
    add("C_topo", "berço", "travessa do berço: parafusos da ponta", be["topo"]["u"])
    add("E_pontas", "empunhadura", "empunhadura: mãos nas pontas", em["u_pontas"], Fw=0.0)
    add("E_meio", "empunhadura", "empunhadura: mãos no meio", em["u_meio"], Fw=0.0)
    add("E_cola", "empunhadura", "empunhadura: cola entre as tiras", em["u_cola"], Fw=0.0)
    add("E_arr", "empunhadura", "empunhadura: parafusos ao levantar", 0.0, Fw=0.0,
        nota="só o peso da alavanca; não depende da força de aperto")
    v[-1]["U0"] = em["arrancamento"]["U"]
    add("tomb", "tombamento", "tombamento para a frente", 1 / us["F_tombamento_kgf"], Fw=0.0)
    wp = W_P / KGF
    for x in v:
        for S in (500, 800):
            Feq = (S - wp) / RATIO if x["Fw"] else (S - EST["prato_mao_zero"]) / EST["prato_por_kgf"]
            x[f"U{S}"] = r4(x["u"] * Feq + x.get("U0", 0.0))
    return v


# ------------------------------------------------------------------ main ---
def main():
    casos, extra, dmax = pressao()
    info = extra["feltro|A5|55"]
    J = juntas()
    br = braco()
    tor = torre()
    tfp = torre_fora_do_plano()
    be = berco(info["trav"])
    em = empunhadura()
    us = uso(info, br, tor)
    ver = verificacoes(J, br, tor, tfp, be, em, us)
    fraco = max(ver, key=lambda x: x["U800"])
    S25 = EST["prato_por_kgf"] * 25 + EST["prato_mao_zero"]
    def br_(v, fmt):                                   # número com vírgula decimal
        return format(v, fmt).replace(".", ",")

    hip = [
        "A força das mãos é vertical. As massas do prato e da alavanca vêm " + MASSAS["fonte"] + ", e os centros de massa, da geometria.",
        f"Atrito nos pinos: coeficiente μ = {br_(MU, 'g')}, no raio de {br_(R_PINO, '.3f')} mm, no pivô e no eixo K, sempre contra o movimento "
        "de apertar. As verificações de resistência usam a relação sem atrito, a favor da segurança; a pressão na matriz usa a relação com atrito.",
        f"O peso da alavanca entra como {br_(F_W, '.2f')} kgf a mais nas mãos, o que dá o mesmo momento no pivô.",
        "Pressão, primeiro modelo: duas vigas de Timoshenko cruzadas. Na largura (Y), o prato com E na espessura e G rolante, sobre o berço "
        "apoiado nas longarinas em Y ±123; no comprimento (X), o prato com E e G no plano, sobre base rígida. Entre o prato e a matriz há um "
        "forro que só comprime, e p(x, y) = p̄·f(x)·g(y). A carga do eixo K entra no prato com a distribuição dada pelo modelo de viga sobre apoio elástico.",
        "Pressão, segundo modelo: o prato como placa de Mindlin ortotrópica, sobre o forro que só comprime, sobre o berço (outra placa "
        "ortotrópica, com as travessas distribuídas na largura). O eixo K é uma viga ligada ao prato e aos braços por molas. "
        "Em cada caso foi adotado o resultado mais desfavorável dos dois modelos.",
        f"O momento de atrito no eixo K (μ·r·força = {br_(MR, '.2f')} mm × força) é aplicado ao prato e inclina a pressão para a frente.",
        f"Apoio dos pinos na madeira (embutimento): K_ser = ρm^1,5·d/23 = {K_SER:.0f} N/mm por plano de corte (EC5), com ρm = {RHO_M:.0f} kg/m³. "
        f"Cada peça entra com 2·K_ser distribuído na sua espessura (torre de 18 mm: {k_emb(18):.0f}; braço de 36 mm: {k_emb(36):.0f}; "
        f"cada metade do prato, de 90 mm: {k_emb(90):.0f} N/mm por mm). Na flexão dos pinos, a conta foi repetida com metade e com o dobro dessa rigidez.",
        "MEF: numa faixa de meio diâmetro em volta de cada furo, a tensão é de esmagamento pelo pino, já verificada por Johansen e pelo "
        "embutimento médio. O valor do MEF é o maior encontrado fora dessa faixa.",
        "Curso da empunhadura: forro, prato, berço, eixo K e embutimentos pelo modelo de placa (feltro, A5, G rolante de 55 MPa); pino L pelo "
        "modelo de viga sobre apoio elástico; torre e braços pelo MEF plano. O cálculo é linear, embora o feltro de verdade endureça ao ser comprimido.",
        f"Madeira em valores de cálculo: k_mod = {br_(K_MOD, 'g')} e γ_M = {br_(GAMMA_M, 'g')} (resistência × {br_(FD, '.3f')}). "
        f"Aço: fy = {FY:.0f} MPa e γ_M0 = 1,0; no corte, fy/√3.",
        f"Ligações com pinos: Johansen (EC5, item 8.6), corte simples madeira–madeira, f_h = 0,11(1 − 0,01d)ρk, M_y = 0,3·{F_U_PINO:.0f}·d^2,6, sem efeito de corda.",
        f"MEF plano (triângulos de deformação constante) do braço (36 × 90) e da torre (18): compensado com E = {E_PL:.0f} MPa, G = {G_PL:.0f} MPa "
        f"e ν = {br_(NU_PL, 'g')}; tração e flexão comparadas a {F_T:.0f} MPa, compressão a {F_C:.0f} MPa e cisalhamento a {br_(F_V, 'g')} MPa (valores característicos).",
        f"Junta entre torre e longarina: molas de {br_(min(G_ROL) / T, '.1f')} N/mm³ (cisalhamento rolante em meia espessura de cada peça).",
        "Parafusos de 5 × 70: diâmetro efetivo de 3,6 mm; na ponta das travessas, embutimento reduzido à metade (topo do compensado).",
        "Empunhadura: barra de compensado de 45 × 36 (duas tiras deitadas), verificada à flexão; a cola entre as tiras, ao cisalhamento rolante. "
        "Com as mãos nas pontas: balanço de 98 mm, com a carga no meio dele. Com as mãos no meio: vão de 218 mm, com a carga concentrada. "
        "Parafusos de 5 × 70: arrancamento pelo EC5, reduzido à metade no topo das camadas do braço.",
        "Não entram no modelo: folgas, umidade, fluência do feltro e da madeira, fadiga, defeitos do compensado e impacto.",
    ]
    sim = dict(
        revisao="R3", spec="spec/prensa-r3-geometria.json", unidades="mm, N, MPa; forças em kgf quando indicado",
        hipoteses=hip,
        parametros=dict(compensado=PLY, aco=ACO, feltro=FELTRO, k_mod=K_MOD, gamma_M=GAMMA_M, rho_m=RHO_M,
                        K_ser=r4(K_SER), k_fundacao={"torre": r4(k_emb(18)), "braco": r4(k_emb(36)), "prato_lado": r4(k_emb(90))}, f_u_pino=F_U_PINO, f_m_empunhadura=F_M_EMPUNHADURA,
                        faixa_necessaria_kgf=DES["forca_necessaria_A5_kgf"], forca_nominal=SPEC["concept"]["forca_nominal"],
                        forca_limite=SPEC["concept"]["forca_limite"]),
        massas=dict(fonte=MASSAS["fonte"], total=r4(MASSAS["total"]), cg=[r4(c) for c in MASSAS["cg"]],
                    grupos={k: dict(m=r4(v["m"]), m_geom=r4(v["m_geom"]), cg=[r4(c) for c in v["cg"]]) for k, v in MASSAS["grupos"].items()}),
        alavanca=EST,
        geometria=dict(pivo=PIV, eixo_K=[X_C, PIV[1]], mao=[X_MAO, PIV[1]], empunhadura_Z=[J_BOX[0]["Z"][0], J_BOX[-1]["Z"][1]], braco_X=PARTS["H"]["boxes"][0]["X"],
                       braco_Z=PARTS["H"]["boxes"][0]["Z"], prato_X=PRATO_X, prato_Y=PRATO_Y, prato_Z=[G_Z[0], LAM_Z[1]],
                       tampo_Z=TAMPO_Z, torre_X=PARTS["D"]["boxes"][0]["X"], torre_Z=PARTS["D"]["boxes"][0]["Z"],
                       longarina_X=PARTS["A"]["boxes"][0]["X"], gap=SPEC["stack"]["gap_at_theta0"]),
        pressao=dict(casos=casos, divergencia_max_min=r4(dmax),
                     referencia=dict(F=25, S=r4(S25), media_A5_kgfcm2=r4(S25 / (21.0 * 14.8))),
                     carga_K=dict(y=info["ky"], q=info["kq"]), travessas=[r4(x) for x in info["trav"]]),
        aco=AC, juntas=J, braco=br, torre=tor, torre_fora=tfp, berco=be, empunhadura=em, uso=us,
        verificacoes=ver, elo_mais_fraco=dict(id=fraco["id"], nome=fraco["nome"], U500=fraco["U500"], U800=fraco["U800"]),
    )
    out = ROOT / "analise" / "simulacao.json"
    txt = json.dumps(sim, ensure_ascii=False, separators=(",", ":"))
    out.write_text(txt, encoding="utf-8")
    return sim, len(txt.encode("utf-8"))


def imprime(sim, nbytes):
    A = sim["alavanca"]
    print(f"simulacao.json: {nbytes / 1024:.1f} kB")
    print(f"\n1) ALAVANCA  relação ideal {A['relacao_ideal']:.0f}, efetiva (atrito) {A['relacao_efetiva']:.2f}; "
          f"peso da alavanca {A['peso_alavanca_kgf']:.2f} kgf a {A['x_cg_alavanca']:.0f} mm do pivô (= {A['Fw']:.2f} kgf na mão); "
          f"prato {A['peso_prato_kgf']:.2f} kgf; com a mão parada o prato aperta {A['prato_mao_zero']:.1f} kgf")
    print("   mão kgf | prato kgf (ideal) | A5 kgf/cm² | MPa")
    for r in A["tabela"]:
        print(f"   {r['F']:7.0f} | {r['S']:7.1f} ({r['S_ideal']:6.1f}) | {r['p_kgfcm2']:9.2f} | {r['p_MPa']:.3f}")
    print("   θ (°) | pilha mm | rel. vertical | rel. perpendicular | desliza mm/mm")
    for r in A["theta"]:
        print(f"   {r['theta']:6.2f} | {r['pilha']:7.2f} | {r['rel_vertical']:6.2f} | {r['rel_perpendicular']:6.2f} | {r['desliza_mm_por_mm']:+.3f}")
    P = sim["pressao"]
    print(f"\n2) PRESSÃO (normalizada pela média; modelo pessimista). divergência máx. entre modelos no mínimo: {P['divergencia_max_min']:.3f}")
    print("   caso               | vigas mín/máx | placa mín/máx | usado | ≥80 % | ≥90 % | ≥50 % | canto")
    for k, c in P["casos"].items():
        print(f"   {k:18s} | {c['vigas']['min']:.2f}/{c['vigas']['max']:.2f} | {c['placa']['min']:.2f}/{c['placa']['max']:.2f} | "
              f"{c['modelo']:5s} | {c['f80']:.2f} | {c['f90']:.2f} | {c['f50']:.2f} | {c['canto']:.2f}")
    print(f"   travessas (fração da força, A5 feltro G55): {P['travessas']}")
    print("\n3) AÇO   σ por kgf na mão (MPa): K", AC["K"]["sigma"], AC["K"]["faixa"], " L", AC["L"]["sigma"], AC["L"]["faixa"],
          " M torre/N no pino:", AC["L"]["M_torre_por_N"], "mm")
    print("4) JUNTAS", {k: (v.get("Rk", v.get("Rk_um")), v.get("modo"), v["u"]) for k, v in sim["juntas"].items()})
    print("   braço:", sim["braco"]["regioes"], "rasgamento", sim["braco"]["rasgamento"])
    print("   torre:", sim["torre"]["regioes"], " fora do plano σ/N·mm", sim["torre_fora"])
    print("   berço:", sim["berco"], " empunhadura:", sim["empunhadura"])
    u = sim["uso"]
    print(f"\n5) USO  curso da mão {u['curso_por_kgf']:.3f} mm por kgf → {u['pilha_min']['500']['curso_mao']:.1f} mm até 500 kgf no prato; partes/kgf {u['curso_partes_por_kgf']}")
    print(f"   tombamento: massa {u['massa_total']:.1f} kg, CG X {u['x_cg']:.0f}; tomba com {u['F_tombamento_kgf']:.0f} kgf na mão; "
          f"tirar do encosto: {u['F_encosto_kgf']:.2f} kgf")
    print("\n6) VERIFICAÇÕES (U = demanda / capacidade de cálculo)")
    for x in sorted(sim["verificacoes"], key=lambda x: -x["U800"]):
        print(f"   {x['nome']:52s} u/kgf {x['u']:.4f}  U500 {x['U500']:.2f}  U800 {x['U800']:.2f}")
    print("   elo mais fraco:", sim["elo_mais_fraco"])


if __name__ == "__main__":
    s, nb = main()
    imprime(s, nb)
