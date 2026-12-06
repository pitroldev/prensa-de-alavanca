"""Elementos finitos mínimos para a simulação de esforços da prensa.

Unidades: mm, N, MPa.

- `malha()` + `peca_plana()`: estado plano de tensões com triângulos de
  deformação constante (CST). Madeira ortotrópica, fibra em x ou em z.
- `pino()`: viga de Euler-Bernoulli sobre apoios elásticos (Winkler). Corpos
  rígidos (braços, rolete, empunhadura) ligam-se ao pino por molas; o contato
  pode ser só de compressão.
- `prato()`: placa de Mindlin (Q4, integração 2 × 2) sobre base elástica sem
  tração (a matriz não puxa o prato).

Todos os casos são lineares na força aplicada (inclusive o contato sem tração,
que é homogêneo de grau 1): basta resolver para 1 kgf e multiplicar.
"""
import numpy as np
from scipy.spatial import Delaunay
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve

KGF = 9.80665


# --------------------------------------------------------------- materiais ---
def orto_D(EL, ET, G, nuLT, fibra="x"):
    """Matriz constitutiva de estado plano de tensões, ortotrópica."""
    nuTL = nuLT * ET / EL
    den = 1.0 - nuLT * nuTL
    a, b, c = EL / den, ET / den, nuLT * ET / den
    if fibra == "x":
        return np.array([[a, c, 0], [c, b, 0], [0, 0, G]])
    return np.array([[b, c, 0], [c, a, 0], [0, 0, G]])


def tsai_hill(s_par, s_perp, tau, f):
    """Índice de Tsai-Hill (raiz): 1 = ruptura no valor característico.

    f: dict com t0, c0, t90, c90, v (MPa). Homogêneo de grau 1 nas tensões."""
    X = np.where(s_par >= 0, f["t0"], f["c0"])
    Y = np.where(s_perp >= 0, f["t90"], f["c90"])
    I = (s_par / X) ** 2 - s_par * s_perp / X ** 2 + (s_perp / Y) ** 2 + (tau / f["v"]) ** 2
    return np.sqrt(np.maximum(I, 0.0))


# ------------------------------------------------------------------ malha ----
def malha(W, H, furos, h=1.0, s0=0.45):
    """Retângulo [0,W] × [0,H] com furos circulares (cx, cz, r).

    Grade uniforme de passo h, com anéis concêntricos em volta de cada furo
    (passo s0 na borda do furo, crescendo até h). Devolve nós, triângulos e,
    para cada furo, os índices dos nós da borda."""
    nx, nz = int(round(W / h)), int(round(H / h))
    gx, gz = np.meshgrid(np.linspace(0, W, nx + 1), np.linspace(0, H, nz + 1))
    P = np.column_stack([gx.ravel(), gz.ravel()])
    keep = np.ones(len(P), bool)
    extra, borda_n = [], []
    for cx, cz, r in furos:
        rk, sk, primeiro = r, s0, True
        while True:
            n = max(16, int(4 * np.ceil(2 * np.pi * rk / sk / 4)))
            t = np.arange(n) * 2 * np.pi / n
            ring = np.column_stack([cx + rk * np.cos(t), cz + rk * np.sin(t)])
            m = ((ring[:, 0] > 0.3 * sk) & (ring[:, 0] < W - 0.3 * sk)
                 & (ring[:, 1] > 0.3 * sk) & (ring[:, 1] < H - 0.3 * sk))
            if primeiro:
                assert m.all(), "furo encosta na borda"
                borda_n.append(len(ring))
                primeiro = False
            extra.append(ring[m])
            if sk >= 0.95 * h:
                break
            rk += 0.9 * sk
            sk = min(h, sk * 1.3)
        d = np.hypot(P[:, 0] - cx, P[:, 1] - cz)
        keep &= d > rk + 0.6 * h
    P = np.vstack([P[keep]] + extra)
    T = Delaunay(P).simplices
    c = P[T].mean(1)
    ok = np.ones(len(T), bool)
    for cx, cz, r in furos:
        ok &= np.hypot(c[:, 0] - cx, c[:, 1] - cz) > r
    x, z = P[T, 0], P[T, 1]
    A2 = (x[:, 1] - x[:, 0]) * (z[:, 2] - z[:, 0]) - (x[:, 2] - x[:, 0]) * (z[:, 1] - z[:, 0])
    ok &= np.abs(A2) > 1e-6
    T = T[ok]
    A2 = A2[ok]
    T[A2 < 0] = T[A2 < 0][:, [0, 2, 1]]
    bordas = []
    for cx, cz, r in furos:
        d = np.hypot(P[:, 0] - cx, P[:, 1] - cz)
        bordas.append(np.where(np.abs(d - r) < 1e-6)[0])
    return P, T, bordas


# ----------------------------------------------------- estado plano (CST) ----
def _B(P, T):
    x, z = P[T, 0], P[T, 1]
    b = np.stack([z[:, 1] - z[:, 2], z[:, 2] - z[:, 0], z[:, 0] - z[:, 1]], 1)
    c = np.stack([x[:, 2] - x[:, 1], x[:, 0] - x[:, 2], x[:, 1] - x[:, 0]], 1)
    A2 = (x[:, 1] - x[:, 0]) * (z[:, 2] - z[:, 0]) - (x[:, 2] - x[:, 0]) * (z[:, 1] - z[:, 0])
    B = np.zeros((len(T), 3, 6))
    B[:, 0, 0::2] = b
    B[:, 1, 1::2] = c
    B[:, 2, 0::2] = c
    B[:, 2, 1::2] = b
    B /= A2[:, None, None]
    return B, A2 / 2


def peca_plana(P, T, D, t, cargas, molas=(), fixos=()):
    """Resolve K u = f.

    cargas: lista de (nós, vetores de força Nx2).
    molas: lista de (nós, kx, kz) ligando ao chão (N/mm por nó).
    fixos: lista de (nó, gdl 0|1) com deslocamento nulo.
    Devolve deslocamentos (Nx2), tensões por elemento (Ex3: sx, sz, txz) e reações."""
    N = len(P)
    B, A = _B(P, T)
    Ke = t * A[:, None, None] * np.einsum("eki,kl,elj->eij", B, D, B)
    dof = np.empty((len(T), 6), int)
    dof[:, 0::2] = 2 * T
    dof[:, 1::2] = 2 * T + 1
    I = np.repeat(dof, 6, 1).ravel()
    J = np.tile(dof, 6).ravel()
    rows, cols, vals = [I], [J], [Ke.ravel()]
    for nos, kx, kz in molas:
        rows += [2 * nos, 2 * nos + 1]
        cols += [2 * nos, 2 * nos + 1]
        vals += [np.broadcast_to(kx, nos.shape).astype(float), np.broadcast_to(kz, nos.shape).astype(float)]
    K = coo_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(2 * N, 2 * N)).tocsr()
    f = np.zeros(2 * N)
    for nos, F in cargas:
        np.add.at(f, 2 * nos, F[:, 0])
        np.add.at(f, 2 * nos + 1, F[:, 1])
    fix = np.array([2 * n + g for n, g in fixos], int)
    free = np.setdiff1d(np.arange(2 * N), fix)
    u = np.zeros(2 * N)
    u[free] = spsolve(K[free][:, free].tocsc(), f[free])
    reac = K @ u - f
    ue = u[dof]
    s = np.einsum("kl,elj,ej->ek", D, B, ue)
    return u.reshape(-1, 2), s, reac


def mancal(P, borda, centro, F):
    """Pressão de mancal (distribuição cosseno) de um pino sobre a parede do furo.

    F: força que o pino aplica na peça (N). A pressão age na metade da parede
    voltada para F, no sentido radial para fora."""
    F = np.asarray(F, float)
    mag = np.hypot(*F)
    if mag == 0:
        return borda, np.zeros((len(borda), 2))
    u = F / mag
    d = P[borda] - np.asarray(centro)
    th = np.arctan2(d[:, 1], d[:, 0])
    w = np.maximum(0.0, np.cos(th - np.arctan2(u[1], u[0])))
    v = np.column_stack([np.cos(th), np.sin(th)]) * w[:, None]
    v *= mag / (v @ u).sum()
    return borda, v


def contato_borda(P, z0, x0, a, F):
    """Carga de contato (elíptica, semilargura a) na borda z = z0.

    F: vetor (fx, fz) da força total na peça (N)."""
    nos = np.where((np.abs(P[:, 1] - z0) < 1e-9) & (np.abs(P[:, 0] - x0) <= a))[0]
    dx = P[nos, 0] - x0
    w = np.sqrt(np.maximum(0.0, 1 - (dx / a) ** 2)) + 1e-3
    w *= 1 - (w @ dx) / (w @ dx ** 2) * dx      # resultante exatamente em x0
    v = np.outer(w / w.sum(), np.asarray(F, float))
    return nos, v


def nodal(P, T, s):
    """Média das tensões dos elementos nos nós, ponderada pela área."""
    _, A = _B(P, T)
    acc = np.zeros((len(P), s.shape[1]))
    wt = np.zeros(len(P))
    for k in range(3):
        np.add.at(acc, T[:, k], s * A[:, None])
        np.add.at(wt, T[:, k], A)
    return acc / wt[:, None]


def area_nos(P, T):
    _, A = _B(P, T)
    a = np.zeros(len(P))
    for k in range(3):
        np.add.at(a, T[:, k], A / 3)
    return a


# ------------------------------------------------------------ pinos (BEF) ----
def pino(d, y0, y1, chao, corpos, E=210000.0, h=0.5, detalhes=False):
    """Pino como viga sobre apoios elásticos.

    chao: [(ya, yb, k)] apoios fixos (k em N/mm por mm de comprimento).
    corpos: [dict(trechos=[(ya, yb, k)], P=força total no pino (+ = sobe),
             unilateral=bool)] corpos rígidos que só transladam.
    Devolve y, momento fletor M(y) (N·mm) e a tensão máxima de flexão (MPa).
    Com detalhes=True devolve também um dict com os nós (y), o deslocamento do
    pino (w), o dos corpos (wb), a força de cada mola de corpo por nó (qb, N,
    + = o corpo empurra o pino no sentido de P) e a força do chão por nó (qc, N)."""
    y = np.round(np.arange(y0, y1 + 1e-9, h), 6)
    n = len(y)
    nb = len(corpos)
    ndof = 2 * n + nb
    EI = E * np.pi * d ** 4 / 64
    L = h
    ke = EI / L ** 3 * np.array([[12, 6 * L, -12, 6 * L], [6 * L, 4 * L * L, -6 * L, 2 * L * L],
                                 [-12, -6 * L, 12, -6 * L], [6 * L, 2 * L * L, -6 * L, 4 * L * L]])
    K0 = np.zeros((ndof, ndof))
    for e in range(n - 1):
        g = [2 * e, 2 * e + 1, 2 * e + 2, 2 * e + 3]
        K0[np.ix_(g, g)] += ke

    def trib(ya, yb):
        lo = np.maximum(y - h / 2, ya)
        hi = np.minimum(y + h / 2, yb)
        return np.clip(hi - lo, 0, None)

    for ya, yb, k in chao:
        K0[2 * np.arange(n), 2 * np.arange(n)] += k * trib(ya, yb)
    molas = []
    for b, c in enumerate(corpos):
        kl = sum(k * trib(ya, yb) for ya, yb, k in c["trechos"])
        molas.append(kl)
    ativo = [m > 0 for m in molas]
    f = np.zeros(ndof)
    for b, c in enumerate(corpos):
        f[2 * n + b] = c["P"]
    for _ in range(30):
        K = K0.copy()
        for b, kl in enumerate(molas):
            k = kl * ativo[b]
            iw = 2 * np.arange(n)
            ub = 2 * n + b
            K[iw, iw] += k
            K[ub, ub] += k.sum()
            K[iw, ub] -= k
            K[ub, iw] -= k
        u = np.linalg.solve(K, f)
        mudou = False
        for b, c in enumerate(corpos):
            if not c.get("unilateral"):
                continue
            gap = (u[2 * n + b] - u[0:2 * n:2]) * np.sign(c["P"])
            novo = (molas[b] > 0) & (gap > 0)
            if (novo != ativo[b]).any():
                ativo[b] = novo
                mudou = True
        if not mudou:
            break
    w = u[0:2 * n:2]
    th = u[1:2 * n:2]
    M = []
    ym = []
    for e in range(n - 1):
        ue = np.array([w[e], th[e], w[e + 1], th[e + 1]])
        for xi in (0.0, 0.5, 1.0):
            dd = np.array([(12 * xi - 6) / L ** 2, (6 * xi - 4) / L, (-12 * xi + 6) / L ** 2, (6 * xi - 2) / L])
            M.append(EI * dd @ ue)
            ym.append(y[e] + xi * L)
    M = np.array(M)
    ym = np.array(ym)
    smax = np.abs(M).max() * 32 / (np.pi * d ** 3)
    if not detalhes:
        return ym, M, smax
    wb = u[2 * n:]
    qb = [molas[b] * ativo[b] * (wb[b] - w) for b in range(nb)]
    kc = np.zeros(n)
    for ya, yb, k in chao:
        kc += k * trib(ya, yb)
    return ym, M, smax, dict(y=y, w=w, wb=wb, qb=qb, qc=-kc * w)


# ------------------------------------------------------ prato (Mindlin Q4) ----
def prato(Lx, Ly, h, E, nu, Gt, t, k_base, area_base, area_carga, P, kappa=5 / 6):
    """Placa retangular [0,Lx] × [0,Ly] sobre base elástica sem tração.

    area_base, area_carga: (x0, x1, y0, y1). P: força total para baixo (N).
    Devolve (xs, ys, pressão nodal em MPa, deslocamento nodal em mm)."""
    nx, ny = int(round(Lx / h)), int(round(Ly / h))
    xs = np.linspace(0, Lx, nx + 1)
    ys = np.linspace(0, Ly, ny + 1)
    nn = (nx + 1) * (ny + 1)
    a, b = h / 2, h / 2
    Db = E * t ** 3 / (12 * (1 - nu ** 2)) * np.array([[1, nu, 0], [nu, 1, 0], [0, 0, (1 - nu) / 2]])
    Ds = kappa * Gt * t * np.eye(2)
    xi_n = np.array([-1, 1, 1, -1])
    et_n = np.array([-1, -1, 1, 1])
    g = 1 / np.sqrt(3)
    Ke = np.zeros((12, 12))
    for xi in (-g, g):
        for et in (-g, g):
            N = (1 + xi * xi_n) * (1 + et * et_n) / 4
            dNx = xi_n * (1 + et * et_n) / 4 / a
            dNy = et_n * (1 + xi * xi_n) / 4 / b
            Bb = np.zeros((3, 12))
            Bs = np.zeros((2, 12))
            for i in range(4):
                Bb[0, 3 * i + 1] = dNx[i]
                Bb[1, 3 * i + 2] = dNy[i]
                Bb[2, 3 * i + 1] = dNy[i]
                Bb[2, 3 * i + 2] = dNx[i]
                Bs[0, 3 * i] = dNx[i]
                Bs[0, 3 * i + 1] = -N[i]
                Bs[1, 3 * i] = dNy[i]
                Bs[1, 3 * i + 2] = -N[i]
            Ke += (Bb.T @ Db @ Bb + Bs.T @ Ds @ Bs) * a * b
    ex, ey = np.meshgrid(np.arange(nx), np.arange(ny), indexing="ij")
    n0 = (ex * (ny + 1) + ey).ravel()
    nos = np.stack([n0, n0 + (ny + 1), n0 + (ny + 1) + 1, n0 + 1], 1)
    dof = np.repeat(3 * nos, 3, 1) + np.tile([0, 1, 2], 4)
    I = np.repeat(dof, 12, 1).ravel()
    J = np.tile(dof, 12).ravel()
    K0 = coo_matrix((np.tile(Ke.ravel(), len(dof)), (I, J)), shape=(3 * nn, 3 * nn)).tocsr()

    X, Y = np.meshgrid(xs, ys, indexing="ij")
    X, Y = X.ravel(), Y.ravel()

    def trib(r):
        x0, x1, y0, y1 = r
        wx = np.clip(np.minimum(X + h / 2, min(x1, Lx)) - np.maximum(X - h / 2, max(x0, 0)), 0, None)
        wy = np.clip(np.minimum(Y + h / 2, min(y1, Ly)) - np.maximum(Y - h / 2, max(y0, 0)), 0, None)
        return wx * wy

    Ab = trib(area_base)
    Ac = trib(area_carga)
    f = np.zeros(3 * nn)
    f[0::3] = P * Ac / Ac.sum()
    ativo = Ab > 0
    for _ in range(60):
        kb = k_base * Ab * ativo
        K = K0 + coo_matrix((kb, (3 * np.arange(nn), 3 * np.arange(nn))), shape=K0.shape).tocsr()
        u = spsolve(K.tocsc(), f)
        w = u[0::3]
        novo = (Ab > 0) & (w > 0)
        if (novo == ativo).all():
            break
        ativo = novo
    p = k_base * w * ativo
    return xs, ys, p.reshape(nx + 1, ny + 1), w.reshape(nx + 1, ny + 1), Ab.reshape(nx + 1, ny + 1)


# ------------------------------------------- vigas de Timoshenko (R3) ------
def viga_timo(xs, EI, GA):
    """Rigidez de uma viga de Timoshenko (gdl w, theta por nó) na grade xs.
    EI, GA: funções da abscissa (avaliadas no meio de cada elemento)."""
    n = len(xs)
    K = np.zeros((2 * n, 2 * n))
    for e in range(n - 1):
        L = xs[e + 1] - xs[e]
        xm = 0.5 * (xs[e] + xs[e + 1])
        ei, ga = EI(xm), GA(xm)
        ph = 12 * ei / (ga * L * L)
        k = ei / ((1 + ph) * L ** 3) * np.array([
            [12, 6 * L, -12, 6 * L], [6 * L, (4 + ph) * L * L, -6 * L, (2 - ph) * L * L],
            [-12, -6 * L, 12, -6 * L], [6 * L, (2 - ph) * L * L, -6 * L, (4 + ph) * L * L]])
        g = [2 * e, 2 * e + 1, 2 * e + 2, 2 * e + 3]
        K[np.ix_(g, g)] += k
    return K


def _trib1(xs, a, b):
    h = xs[1] - xs[0]
    lo = np.maximum(np.r_[xs[0], 0.5 * (xs[1:] + xs[:-1])], a)
    hi = np.minimum(np.r_[0.5 * (xs[1:] + xs[:-1]), xs[-1]], b)
    return np.clip(hi - lo, 0, None)


def vigas_acopladas(xs, topo, base, k_linha, fund, q_topo, apoios=(), momento=0.0, it=60):
    """Viga de cima (topo) sobre uma base elástica sem tração (forro) que se apoia
    numa viga de baixo (base) ou num chão rígido (base=None).

    xs: grade comum (mm). topo/base: (EI(x), GA(x), x0, x1) — trecho onde a viga existe.
    k_linha: rigidez do forro por mm de comprimento e por mm de afundamento (N/mm²).
    fund: (a, b) trecho do forro (a matriz). q_topo: força nodal (N, + = para baixo) na
    viga de cima. apoios: abscissas em que a viga de baixo está presa (w = 0).
    momento: momento concentrado (N·mm) aplicado no nó mais perto do centro da viga de cima.
    Devolve (p por mm de comprimento, N/mm), deslocamentos (w_topo, w_base)."""
    n = len(xs)

    def bloco(v):
        EI, GA, a, b = v
        m = (xs >= a - 1e-9) & (xs <= b + 1e-9)
        idx = np.where(m)[0]
        return idx, viga_timo(xs[idx], EI, GA)

    it_idx, Kt = bloco(topo)
    nt = len(it_idx)
    if base is not None:
        ib_idx, Kb = bloco(base)
        nb = len(ib_idx)
    else:
        ib_idx, nb = np.array([], int), 0
    nd = 2 * nt + 2 * nb
    K0 = np.zeros((nd, nd))
    K0[:2 * nt, :2 * nt] = Kt
    if nb:
        K0[2 * nt:, 2 * nt:] = Kb
    f = np.zeros(nd)
    f[0:2 * nt:2] = q_topo[it_idx]
    if momento:
        f[2 * int(np.argmin(np.abs(xs[it_idx]))) + 1] += momento
    trib = _trib1(xs, *fund)
    fix = []
    if nb:
        pos_b = {j: i for i, j in enumerate(ib_idx)}
        for a in apoios:
            fix.append(2 * nt + 2 * pos_b[ib_idx[np.argmin(np.abs(xs[ib_idx] - a))]])
        pos_b_arr = np.array([pos_b.get(j, -1) for j in it_idx])
    ativo = trib[it_idx] > 0
    free = np.setdiff1d(np.arange(nd), fix)
    for _ in range(it):
        K = K0.copy()
        kk = k_linha * trib[it_idx] * ativo
        a_ = 2 * np.arange(nt)
        K[a_, a_] += kk
        if nb:
            ok = pos_b_arr >= 0
            b_ = 2 * nt + 2 * pos_b_arr[ok]
            K[b_, b_] += kk[ok]
            K[a_[ok], b_] -= kk[ok]
            K[b_, a_[ok]] -= kk[ok]
        u = np.zeros(nd)
        u[free] = np.linalg.solve(K[np.ix_(free, free)], f[free])
        wt = u[0:2 * nt:2]
        wb_t = np.zeros(nt)
        if nb:
            wb_t[pos_b_arr >= 0] = u[2 * nt + 2 * pos_b_arr[pos_b_arr >= 0]]
        gap = wt - wb_t
        novo = (trib[it_idx] > 0) & (gap > 0)
        if (novo == ativo).all():
            break
        ativo = novo
    p = np.zeros(n)
    p[it_idx] = k_linha * gap * ativo
    wT = np.full(n, np.nan)
    wT[it_idx] = wt
    wB = np.full(n, np.nan)
    if nb:
        wB[ib_idx] = u[2 * nt::2]
    return p, wT, wB


# ------------------------------------------- placa de Mindlin ortotrópica ---
def mindlin_K(nx, ny, h, Db, Ds, emask=None):
    """Rigidez de uma placa de Mindlin em grade regular (nx × ny elementos Q4 de
    lado h). Nó (i, j) -> i*(ny+1)+j; gdl por nó: w, beta_x, beta_y (w para baixo
    ou para cima, à escolha de quem usa; beta_x = dw/dx pela teoria de Kirchhoff).
    Db: 3×3 [D11 D12 0; D12 D22 0; 0 0 D66] (N·mm). Ds: 2×2 diag(kGh_xz, kGh_yz) (N/mm).
    emask: (nx, ny) booleano com os elementos que existem."""
    a = b = h / 2
    xi_n = np.array([-1, 1, 1, -1])
    et_n = np.array([-1, -1, 1, 1])
    g = 1 / np.sqrt(3)
    Ke = np.zeros((12, 12))
    for xi in (-g, g):
        for et in (-g, g):
            N = (1 + xi * xi_n) * (1 + et * et_n) / 4
            dNx = xi_n * (1 + et * et_n) / 4 / a
            dNy = et_n * (1 + xi * xi_n) / 4 / b
            Bb = np.zeros((3, 12))
            Bs = np.zeros((2, 12))
            for i in range(4):
                Bb[0, 3 * i + 1] = dNx[i]
                Bb[1, 3 * i + 2] = dNy[i]
                Bb[2, 3 * i + 1] = dNy[i]
                Bb[2, 3 * i + 2] = dNx[i]
                Bs[0, 3 * i] = dNx[i]
                Bs[0, 3 * i + 1] = -N[i]
                Bs[1, 3 * i] = dNy[i]
                Bs[1, 3 * i + 2] = -N[i]
            Ke += (Bb.T @ Db @ Bb + Bs.T @ Ds @ Bs) * a * b
    ex, ey = np.meshgrid(np.arange(nx), np.arange(ny), indexing="ij")
    if emask is not None:
        ex, ey = ex[emask], ey[emask]
    n0 = (ex * (ny + 1) + ey).ravel()
    nos = np.stack([n0, n0 + (ny + 1), n0 + (ny + 1) + 1, n0 + 1], 1)
    dof = np.repeat(3 * nos, 3, 1) + np.tile([0, 1, 2], 4)
    I = np.repeat(dof, 12, 1).ravel()
    J = np.tile(dof, 12).ravel()
    nn = (nx + 1) * (ny + 1)
    return coo_matrix((np.tile(Ke.ravel(), len(dof)), (I, J)), shape=(3 * nn, 3 * nn)).tocsr()


def mindlin_momentos(nx, ny, h, Db, u, emask=None):
    """Momentos por unidade de largura (mx, my, mxy; N·mm/mm) no centro de cada elemento."""
    a = h / 2
    xi_n = np.array([-1, 1, 1, -1])
    et_n = np.array([-1, -1, 1, 1])
    dNx = xi_n / 4 / a
    dNy = et_n / 4 / a
    ex, ey = np.meshgrid(np.arange(nx), np.arange(ny), indexing="ij")
    n0 = ex * (ny + 1) + ey
    nos = np.stack([n0, n0 + (ny + 1), n0 + (ny + 1) + 1, n0 + 1], -1)
    bx = u[3 * nos + 1]
    by = u[3 * nos + 2]
    kx = (bx * dNx).sum(-1)
    ky = (by * dNy).sum(-1)
    kxy = (bx * dNy).sum(-1) + (by * dNx).sum(-1)
    m = np.stack([kx, ky, kxy], -1) @ Db.T
    if emask is not None:
        m[~emask] = 0.0
    return m
