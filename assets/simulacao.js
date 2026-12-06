/* Simulação de esforços da prensa R3. Lê analise/simulacao.json, embutido na
   página em <script id="sim-data" type="application/json">, e desenha as três
   figuras em SVG. Os SVGs usam 1 unidade = 1 px da tela (redesenhados quando a
   largura muda), então o texto tem sempre o tamanho escrito aqui (>= 12 px).
   As verificações guardam a utilização por kgf na mão: U = u·(F + Fw) + U0. */
(() => {
  'use strict';
  const $ = (id) => document.getElementById(id);
  const fonte = $('sim-data');
  if (!fonte || !$('sim-F')) return;
  const raiz = $('esf') || $('sim-F').closest('section') || document.body;
  const S = JSON.parse(fonte.textContent);
  const A = S.alavanca, GEO = S.geometria, PR = S.pressao;
  const NS = 'http://www.w3.org/2000/svg';
  const st = { F: 25, mat: 'A5', forro: 'feltro', G: '55' };
  let imprimindo = false;

  // ------------------------------------------------------------ números --
  const nf = (v, d = 0) => Number(v).toLocaleString('pt-BR', { minimumFractionDigits: d, maximumFractionDigits: d });
  const kg = (v) => nf(v, Math.abs(v) < 10 ? 1 : 0) + ' kgf';
  const pc = (u) => nf(u * 100, 0) + ' %';
  const prato = (F) => A.prato_por_kgf * F + A.prato_mao_zero;
  const eixoK = (F) => A.K_por_kgf * F + A.K_mao_zero;
  const pivo = (F) => A.pivo_por_kgf * F + A.pivo_mao_zero;
  const caso = () => PR.casos[`${st.forro}|${st.mat}|${st.G}`];
  const media = (c) => prato(st.F) / (c.mx * c.my / 100);           // kgf/cm²
  const estado = (u) => (u > 1 ? ['ex', 'excede'] : u >= 0.75 ? ['at', 'atenção'] : ['ok', 'ok']);
  const NOME_FORRO = { feltro: 'feltro de 3 mm', manta: 'manta de 2 mm', sem: 'sem forro' };
  const NOME_MAT = { A5: 'A5 (210 × 148)', A6: 'A6 (148 × 105)', '100x70': '100 × 70' };

  // ---------------------------------------------------------------- svg --
  function el(tag, at, pai) {
    const e = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(at || {})) e.setAttribute(k, v);
    if (pai) pai.appendChild(e);
    return e;
  }
  function texto(pai, x, y, s, at = {}) {
    const t = el('text', { x, y, 'font-size': 12.5, ...at }, pai);
    t.textContent = s;
    return t;
  }
  function fundoTexto(t, pad = 3) {      // retângulo da cor do fundo sob um rótulo
    try {
      const b = t.getBBox();
      t.parentNode.insertBefore(el('rect', { x: b.x - pad, y: b.y - 1, width: b.width + 2 * pad, height: b.height + 2, class: 'fundo' }), t);
    } catch (e) { /* sem layout */ }
  }
  function seta(g, x1, y1, x2, y2, w = 1.6) {   // cauda (x1, y1) → ponta (x2, y2)
    const L = Math.hypot(x2 - x1, y2 - y1) || 1, ux = (x2 - x1) / L, uy = (y2 - y1) / L, h = 8;
    const xh = x2 - ux * h, yh = y2 - uy * h;
    el('line', { x1, y1, x2: xh, y2: yh, class: 'ln', 'stroke-width': w }, g);
    el('path', { d: `M${x2},${y2} L${xh - uy * 4.5},${yh + ux * 4.5} L${xh + uy * 4.5},${yh - ux * 4.5} Z`, class: 'pt' }, g);
  }
  function largura(svg) {
    if (imprimindo) return 640;
    const w = svg.parentElement.getBoundingClientRect().width;
    return Math.max(260, Math.round(w || 640));
  }
  function prepara(svg, W, H) {
    svg.textContent = '';
    svg.setAttribute('viewBox', `0 0 ${W} ${H}`);
    svg.setAttribute('width', W);
    svg.setAttribute('height', H);
    svg.classList.add('sim-svg');
  }

  // ------------------------------------------------------------ tooltip --
  function dica(plot) {
    let d = plot.querySelector('.sim-tip');
    if (!d) { d = document.createElement('div'); d.className = 'sim-tip'; d.setAttribute('role', 'status'); plot.appendChild(d); }
    return d;
  }
  function mostra(plot, ev, html) {
    const d = dica(plot), r = plot.getBoundingClientRect();
    d.innerHTML = html; d.style.display = 'block';
    let x = ev.clientX - r.left + 14, y = ev.clientY - r.top + 14;
    if (x + d.offsetWidth > r.width) x = ev.clientX - r.left - d.offsetWidth - 14;
    if (y + d.offsetHeight > r.height) y = ev.clientY - r.top - d.offsetHeight - 14;
    d.style.left = Math.max(0, x) + 'px'; d.style.top = Math.max(0, y) + 'px';
  }
  const esconde = (plot) => { const d = plot.querySelector('.sim-tip'); if (d) d.style.display = 'none'; };

  // ----------------------------------------- figura 1: corpo livre --------
  function dcl() {
    const svg = $('sim-dcl-svg'), W = largura(svg), F = st.F;
    const pad = 8, X0 = -5, X1 = 990, s = (W - 2 * pad) / (X1 - X0);
    const Ztop = GEO.torre_Z[1], top = Math.max(20, 58 - (Ztop - GEO.empunhadura_Z[1]) * s);
    const bottom = 10;
    const H = Math.round(top + (Ztop + 4) * s + bottom);
    prepara(svg, W, H);
    const x = (X) => pad + (X - X0) * s, y = (Z) => top + (Ztop - Z) * s;
    const rect = (X, Z, cls, g, extra = {}) => el('rect', { x: x(X[0]), y: y(Z[1]), width: (X[1] - X[0]) * s, height: (Z[1] - Z[0]) * s, class: cls, 'stroke-width': 1, ...extra }, g);
    const ctx = el('g', {}, svg);
    el('line', { x1: x(X0), y1: y(0), x2: x(X1), y2: y(0), class: 'ln2', 'stroke-width': 1 }, ctx);
    rect(GEO.torre_X, GEO.torre_Z, 'sombra', ctx);
    rect(GEO.longarina_X, [0, 100], 'sombra', ctx);
    rect([0, 600], GEO.tampo_Z, 'sombra', ctx);
    rect([75, 285], [GEO.tampo_Z[1], GEO.prato_Z[0]], 'lnf', ctx, { 'stroke-dasharray': '3 2' });
    rect(GEO.prato_X, GEO.prato_Z, 'ln2', ctx, { 'stroke-dasharray': '4 3' });
    // alavanca: braço e empunhadura (opacos sobre o prato, que fica entre os braços)
    const alav = el('g', {}, svg);
    rect(GEO.braco_X, GEO.braco_Z, 'ln', alav, { style: 'fill:var(--bg);fill-opacity:.78', 'stroke-width': 1.4 });
    rect([917.5, 962.5], GEO.empunhadura_Z, 'ln', alav, { style: 'fill:var(--bg)', 'stroke-width': 1.4 });
    const [Xp, Zp] = GEO.pivo, [Xk, Zk] = GEO.eixo_K, Xm = GEO.mao[0];
    el('circle', { cx: x(Xp), cy: y(Zp), r: 4, class: 'pt' }, alav);
    el('circle', { cx: x(Xk), cy: y(Zk), r: Math.max(3, 9.5 * s), class: 'ln', 'stroke-width': 1.4, style: 'fill:var(--bg)' }, alav);
    // forças sobre a alavanca
    const g = el('g', {}, svg), Ls = 32, rot = [];
    const zTop = GEO.braco_Z[1], zBot = GEO.braco_Z[0];
    seta(g, x(Xm), y(GEO.empunhadura_Z[1]) - Ls, x(Xm), y(GEO.empunhadura_Z[1]));
    rot.push(texto(g, W - pad, y(GEO.empunhadura_Z[1]) - Ls - 6, `mão ${kg(F)}`, { 'text-anchor': 'end', class: 'tb' }));
    seta(g, x(Xp), y(zTop) - Ls, x(Xp), y(zTop), 2);
    rot.push(texto(g, Math.max(pad, x(Xp) - 12), y(zTop) - Ls - 6, `pivô ${kg(pivo(F))}`, { class: 'tb' }));
    seta(g, x(Xk), y(zBot) + Ls, x(Xk), y(zBot), 2);
    rot.push(texto(g, x(Xk) + 8, y(zBot) + Ls + 4, `eixo K ${kg(eixoK(F))}`, { class: 'tb' }));
    const Xcg = Xp + A.x_cg_alavanca;
    seta(g, x(Xcg), y(zBot), x(Xcg), y(zBot) + 22, 1.2);
    rot.push(texto(g, x(Xcg) + 7, y(zBot) + 17, `peso ${kg(A.peso_alavanca_kgf)}`, { class: 't2' }));
    rot.forEach((t) => fundoTexto(t));
    const S0 = prato(F);
    svg.setAttribute('aria-label', `Forças na alavanca com ${kg(F)} nas mãos: pivô ${kg(pivo(F))} para baixo, eixo K ${kg(eixoK(F))} para cima, peso da alavanca ${kg(A.peso_alavanca_kgf)}.`);
    const corte = (A.relacao_ideal - A.relacao_efetiva) / A.relacao_ideal;
    $('sim-dcl-txt').innerHTML = `Com <b>${kg(F)}</b> nas mãos, o prato aperta a matriz com <b>${kg(S0)}</b>. `
      + `A alavanca multiplica a força por ${nf(A.relacao_efetiva, 1)} (seriam ${nf(A.relacao_ideal, 0)} sem o atrito nos pinos, que tira ${pc(corte)}), `
      + `e o peso da alavanca e do prato acrescenta ${kg(A.prato_mao_zero)}.`;
  }

  // ------------------------------------------- figura 2: mapa de pressão --
  const LIM = [0.5, 0.8, 0.9, 1.0, 1.1, 1.25];
  const TINTA = [6, 18, 30, 44, 58, 74, 90];
  const faixaDe = (r) => { let i = 0; while (i < LIM.length && r >= LIM[i]) i++; return i; };
  const tinta = (i) => `fill:color-mix(in oklab, var(--fg) ${TINTA[i]}%, var(--bg))`;
  let MAPA = null;
  function mapa() {
    const svg = $('sim-mapa-svg'), W = largura(svg), c = caso(), pm = media(c);
    const Lx = GEO.prato_X[1] - GEO.prato_X[0], Ly = GEO.prato_Y[1] - GEO.prato_Y[0];
    const s = Math.min((W - 16) / Lx, 2.0), top = 24, Hp = Ly * s, H = Math.round(top + Hp + 26);
    prepara(svg, W, H);
    const ox = Math.round((W - Lx * s) / 2);
    const px = (X) => ox + (X - GEO.prato_X[0]) * s, py = (Y) => top + (GEO.prato_Y[1] - Y) * s;
    el('rect', { x: px(GEO.prato_X[0]), y: py(GEO.prato_Y[1]), width: Lx * s, height: Hp, class: 'lnf', 'stroke-width': 1 }, svg);
    const Xc = GEO.eixo_K[0], Yc = 150, mx0 = Xc - c.mx / 2, my1 = Yc + c.my / 2, dx = c.mx / c.nx, dy = c.my / c.ny;
    const g = el('g', { 'shape-rendering': 'crispEdges' }, svg);
    for (let j = 0; j < c.ny; j++) {
      for (let i = 0; i < c.nx; i++) {
        const r = c.v[j * c.nx + i] / 100;
        el('rect', { x: px(mx0 + i * dx), y: py(my1 - j * dy), width: dx * s + 0.6, height: dy * s + 0.6, style: tinta(faixaDe(r)) }, g);
      }
    }
    el('rect', { x: px(mx0), y: py(my1), width: c.mx * s, height: c.my * s, class: 'ln', 'stroke-width': 1 }, svg);
    el('line', { x1: px(Xc), y1: py(GEO.prato_Y[1]) - 6, x2: px(Xc), y2: py(GEO.prato_Y[0]) + 6, class: 'ln2', 'stroke-width': 1, 'stroke-dasharray': '5 3' }, svg);
    texto(svg, px(Xc), top - 8, 'eixo K', { 'text-anchor': 'middle', class: 't2' });
    texto(svg, px(GEO.prato_X[0]), top - 8, 'prato', { class: 't2' });
    texto(svg, px(GEO.prato_X[0]), H - 8, '← fundo', { class: 't2' });
    texto(svg, px(GEO.prato_X[1]), H - 8, 'frente →', { class: 't2', 'text-anchor': 'end' });
    MAPA = { c, pm, px, py, s, mx0, my1, dx, dy };
    svg.setAttribute('aria-label', `Mapa de pressão na matriz ${NOME_MAT[st.mat]}, ${NOME_FORRO[st.forro]}: mínima ${nf(c.min * pm, 2)}, `
      + `máxima ${nf(c.max * pm, 2)} kgf/cm², média ${nf(pm, 2)} kgf/cm².`);
    // legenda (kgf/cm² na força escolhida)
    const v = LIM.map((l) => nf(l * pm, 2));
    const rot = [`< ${v[0]}`].concat(LIM.slice(1).map((_, i) => `${v[i]}–${v[i + 1]}`), [`≥ ${v[v.length - 1]}`]);
    $('sim-leg-p').innerHTML = '<span>kgf/cm²</span>' + rot.map((t, i) => `<span><i style="${tinta(i).replace('fill', 'background')}"></i>${t}</span>`).join('');
    // números
    const dd = (t, val, sub = '') => `<div><dt>${t}</dt><dd>${val}${sub ? ` <small>${sub}</small>` : ''}</dd></div>`;
    $('sim-kpi').innerHTML = dd('mínima', nf(c.min * pm, 2), 'kgf/cm²') + dd('média', nf(pm, 2), 'kgf/cm²')
      + dd('máxima', nf(c.max * pm, 2), 'kgf/cm²') + dd('área ≥ 80 % da média', pc(c.f80));
  }
  function montaMapa() {
    const svg = $('sim-mapa-svg'), plot = svg.parentElement;
    svg.addEventListener('mousemove', (ev) => {
      if (!MAPA) return;
      const b = svg.getBoundingClientRect(), k = (svg.viewBox.baseVal.width || b.width) / b.width;
      const sx = (ev.clientX - b.left) * k, sy = (ev.clientY - b.top) * k;
      const { c, pm, px, py, s, mx0, my1, dx, dy } = MAPA;
      const i = Math.floor((sx - px(mx0)) / (dx * s)), j = Math.floor((sy - py(my1)) / (dy * s));
      if (i < 0 || j < 0 || i >= c.nx || j >= c.ny) return esconde(plot);
      const r = c.v[j * c.nx + i] / 100;
      mostra(plot, ev, `<b>${nf(r * pm, 2)} kgf/cm²</b> · ${pc(r)} da média<br>a ${nf((i + 0.5) * dx, 0)} mm do fundo e `
        + `${nf((j + 0.5) * dy, 0)} mm da borda direita da matriz`);
    });
    svg.addEventListener('mouseleave', () => esconde(plot));
  }

  // --------------------------------------- barra: força frente à faixa ----
  function faixa() {
    const svg = $('sim-faixa-svg'), W = largura(svg), H = 92, pad = 8, vmax = 1100;
    prepara(svg, W, H);
    const X = (v) => pad + (Math.min(v, vmax) / vmax) * (W - 2 * pad - 10);
    const [a, b] = S.parametros.faixa_necessaria_kgf, S0 = prato(st.F);
    el('rect', { x: X(a), y: 26, width: X(b) - X(a), height: 16, class: 'sombra', 'stroke-width': 1 }, svg);
    el('line', { x1: X(0), y1: 34, x2: X(vmax), y2: 34, class: 'ln2', 'stroke-width': 1 }, svg);
    texto(svg, X(b), 18, `faixa estimada para um A5: ${nf(a)} a ${nf(b)} kgf`, { 'text-anchor': 'end', class: 't2' });
    el('line', { x1: X(S0), y1: 20, x2: X(S0), y2: 48, class: 'ln', 'stroke-width': 3 }, svg);
    const tS = texto(svg, X(S0), 64, `no prato: ${kg(S0)}`, { class: 'tb', 'text-anchor': 'middle' });
    try {   // afasta os rótulos se encostarem e mantém tudo dentro da largura
      const bS = tS.getBBox();
      if (bS.x < pad) tS.setAttribute('x', X(S0) + (pad - bS.x));
      if (bS.x + bS.width > W - pad) tS.setAttribute('x', X(S0) - (bS.x + bS.width - W + pad));
    } catch (e) { /* sem layout */ }
    for (const v of [0, 500, 1000]) texto(svg, X(v), 82, nf(v), { class: 't2', 'text-anchor': v ? 'middle' : 'start' });
    const dentro = S0 >= a ? (S0 <= b ? 'dentro da faixa' : 'acima da faixa') : 'abaixo da faixa';
    svg.setAttribute('aria-label', `Força no prato: ${kg(S0)}, ${dentro} de ${a} a ${b} kgf.`);
  }

  // -------------------------------------------- figura 3: utilização ------
  const GRUPOS = ['aço', 'juntas', 'braço', 'torre', 'berço', 'empunhadura', 'tombamento'];
  function util() {
    const svg = $('sim-util-svg'), W = largura(svg), F = st.F, pad = 2;
    const largo = W >= 560, Lw = largo ? Math.min(310, Math.round(W * 0.46)) : 0;
    const vw = 108, x0 = Lw + 6, x1 = W - vw, umax = 1.5;
    const X = (u) => x0 + (Math.min(u, umax) / umax) * (x1 - x0);
    const linhas = [];
    for (const g of GRUPOS) {
      linhas.push({ grupo: g });
      for (const v of S.verificacoes.filter((v) => v.grupo === g)) linhas.push(v);
    }
    const hRow = largo ? 22 : 38, hGrp = largo ? 26 : 28, top = 22;
    let H = top;
    for (const l of linhas) H += l.grupo && !l.id ? hGrp : hRow;
    H += 6;
    prepara(svg, W, H);
    for (const u of [0, 0.5, 1, 1.5]) {
      el('line', { x1: X(u), y1: top - 4, x2: X(u), y2: H - 4, class: u === 1 ? 'ln' : 'lnf', 'stroke-width': 1, ...(u === 1 ? { 'stroke-dasharray': '4 3' } : {}) }, svg);
      texto(svg, X(u), 12, nf(u * 100) + ' %', { class: u === 1 ? 'tb' : 't2', 'text-anchor': u ? (u === umax ? 'end' : 'middle') : 'start' });
    }
    let yy = top, resumo = [];
    for (const l of linhas) {
      if (!l.id) { const tg = texto(svg, pad, yy + 18, l.grupo, { class: 't2' }); if (!largo) fundoTexto(tg, 2); yy += hGrp; continue; }
      const U = l.u * (F + l.Fw) + (l.U0 || 0), [cl, nome] = estado(U);
      const yb = largo ? yy + 5 : yy + 20, bh = 12;
      const ttl = texto(svg, largo ? pad : pad, largo ? yy + 16 : yy + 14, l.nome, {});
      if (largo) {   // corta o nome se passar da coluna
        try { while (ttl.getComputedTextLength() > Lw - 4 && ttl.textContent.length > 8) ttl.textContent = ttl.textContent.slice(0, -2) + '…'; } catch (e) { /* */ }
      }
      if (!largo) fundoTexto(ttl, 2);
      el('title', {}, ttl).textContent = l.nota ? `${l.nome} (${l.nota})` : l.nome;
      el('rect', { x: x0, y: yb, width: Math.max(1.5, X(U) - x0), height: bh, class: cl }, svg);
      const t = texto(svg, x1 + 8, yb + 11, `${U > umax ? '› ' : ''}${pc(U)} `, { class: 'tb' });
      const ts = el('tspan', { class: 't-' + cl }, t); ts.textContent = nome;
      resumo.push(`${l.nome} ${pc(U)} ${nome}`);
      yy += hRow;
    }
    svg.setAttribute('aria-label', 'Esforço de cada peça com ' + kg(F) + ' nas mãos: ' + resumo.join('; '));
  }

  // ------------------------------------------------------------- eventos --
  function tudo() {
    const o = $('sim-Fo'); o.value = `${st.F} kgf`; o.textContent = o.value;
    dcl(); mapa(); faixa(); util();
  }
  function inicia() {
    $('sim-F').addEventListener('input', (e) => { st.F = Number(e.target.value); tudo(); });
    raiz.querySelectorAll('.sim-ctl button[data-g]').forEach((b) => b.addEventListener('click', () => {
      st[b.dataset.g] = b.dataset.v;
      raiz.querySelectorAll(`.sim-ctl button[data-g="${b.dataset.g}"]`).forEach((o) => o.setAttribute('aria-pressed', String(o === b)));
      tudo();
    }));
    montaMapa();
    addEventListener('beforeprint', () => { imprimindo = true; tudo(); });
    addEventListener('afterprint', () => { imprimindo = false; tudo(); });
    let larg = innerWidth, fila = 0;
    addEventListener('resize', () => {
      if (innerWidth === larg) return;
      larg = innerWidth; cancelAnimationFrame(fila); fila = requestAnimationFrame(tudo);
    });
    tudo();
    raiz.dataset.pronto = '1';
  }
  try { inicia(); } catch (e) { console.error(e); const a = $('sim-aviso'); if (a) a.hidden = false; }
})();
