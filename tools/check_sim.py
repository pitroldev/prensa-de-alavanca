"""Verificação visual da seção de esforços (R3).

Monta a prévia (tools/preview_sim.py) e tira capturas em build/verificacao/esf-*.png:
tema escuro e claro a 1100 px, 390 px nos dois temas e vários estados dos controles.
Falha (código 1) se houver erro ou aviso no console, texto visível com menos de
12 px na tela (inclusive dentro dos SVGs) ou rolagem horizontal a 390 px.

    PYTHONIOENCODING=utf-8 python tools/check_sim.py
"""
import pathlib, sys

from playwright.sync_api import sync_playwright

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from preview_sim import monta  # noqa: E402

OUT = HERE.parent / "build" / "verificacao"

MEDE = """() => {
  const raiz = document.getElementById('esf'), ruins = [];
  const vis = (e) => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0 && getComputedStyle(e).visibility !== 'hidden'; };
  for (const e of raiz.querySelectorAll('*')) {
    const temTexto = [...e.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim());
    if (!temTexto || !vis(e) || e.closest('[hidden]') || e.closest('title')) continue;
    let px = parseFloat(getComputedStyle(e).fontSize);
    if (e instanceof SVGElement) { const svg = e.ownerSVGElement; const m = svg && svg.getScreenCTM(); if (m) px *= Math.hypot(m.a, m.b); }
    if (px < 11.95) ruins.push(`${e.tagName.toLowerCase()} ${px.toFixed(2)}px: ${e.textContent.trim().slice(0, 40)}`);
  }
  return ruins;
}"""


def main():
    pagina, nbytes = monta()
    OUT.mkdir(parents=True, exist_ok=True)
    falhas = []
    if nbytes > 150 * 1024:
        falhas.append(f"simulacao.json com {nbytes / 1024:.0f} kB (> 150 kB)")
    with sync_playwright() as p:
        b = p.chromium.launch(channel="msedge")

        def abre(w, tema, h=900, dpr=1):
            pg = b.new_page(viewport={"width": w, "height": h}, device_scale_factor=dpr)
            erros = []
            pg.on("console", lambda m: erros.append(f"{m.type}: {m.text}") if m.type in ("error", "warning") else None)
            pg.on("pageerror", lambda e: erros.append(f"pageerror: {e}"))
            pg.goto(pagina.as_uri() + f"?tema={tema}")
            pg.wait_for_selector("#esf[data-pronto='1']", timeout=15000)
            pg.wait_for_timeout(150)
            return pg, erros

        def confere(pg, erros, nome):
            r = pg.evaluate(MEDE)
            if r:
                falhas.append(f"{nome}: texto < 12 px: " + "; ".join(r[:6]))
            sw, iw = pg.evaluate("[document.documentElement.scrollWidth, innerWidth]")
            if sw > iw:
                falhas.append(f"{nome}: rolagem horizontal ({sw} > {iw})")
            if erros:
                falhas.append(f"{nome}: console: " + "; ".join(erros))

        def estado(pg, F=None, **g):
            for k, v in g.items():
                pg.click(f".sim-ctl button[data-g='{k}'][data-v='{v}']")
            if F is not None:
                pg.eval_on_selector("#sim-F", "(e,v)=>{e.value=v;e.dispatchEvent(new Event('input'))}", F)
            pg.wait_for_timeout(120)

        def foto(pg, sel, nome):
            pg.query_selector(sel).screenshot(path=str(OUT / f"esf-{nome}.png"))

        for tema in ("dark", "light"):
            pg, er = abre(1100, tema)
            foto(pg, "#esf", f"1100-{tema}")
            confere(pg, er, f"1100 {tema}")
            if tema == "dark":
                estado(pg, F=40, forro="sem", mat="A5", G="55")
                foto(pg, "#sim-mapa", "mapa-sem-forro-40")
                foto(pg, "#sim-util", "util-40")
                confere(pg, er, "1100 sem forro 40 kgf")
                estado(pg, F=5, forro="manta", mat="A6", G="150")
                foto(pg, "#esf", "1100-manta-A6-5")
                confere(pg, er, "1100 manta A6 5 kgf")
                estado(pg, F=25, forro="feltro", mat="100x70")
                pg.evaluate("document.querySelector('#sim-mapa').scrollIntoView({block:'center'})")
                bx = pg.query_selector("#sim-mapa-svg").bounding_box()
                pg.mouse.move(bx["x"] + bx["width"] * 0.55, bx["y"] + bx["height"] * 0.5)
                pg.wait_for_timeout(100)
                foto(pg, "#sim-mapa", "hover")
                print("dica:", pg.inner_text("#sim-mapa .sim-tip"))
                pg.click("#theme"); pg.wait_for_timeout(100)
                foto(pg, "#sim-mapa", "hover-tema-trocado")
                confere(pg, er, "1100 hover")
            pg.close()
            m, er = abre(390, tema, h=800, dpr=2)
            foto(m, "#esf", f"390-{tema}")
            confere(m, er, f"390 {tema}")
            estado(m, F=40, forro="sem", mat="100x70", G="150")
            foto(m, "#esf", f"390-{tema}-sem-forro-40")
            confere(m, er, f"390 {tema} sem forro")
            m.close()
        b.close()
    if falhas:
        print("FALHOU:")
        for f in falhas:
            print(" -", f)
        sys.exit(1)
    print("ok: capturas em", OUT)


if __name__ == "__main__":
    main()
