"""Renderiza o HTML final (tela clara/escura e PDF) para inspeção."""
import pathlib, sys
from playwright.sync_api import sync_playwright
ROOT = pathlib.Path(__file__).resolve().parent.parent
src = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs" / "index.html"
out = ROOT / "build" / "verificacao"; out.mkdir(parents=True, exist_ok=True)
with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge")
    pg = b.new_page(viewport={"width": 1100, "height": 900})
    errs = []
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(src.as_uri()); pg.wait_for_selector("#esf[data-pronto='1']", timeout=15000)
    H = pg.evaluate("document.documentElement.scrollHeight")
    print("altura", H, "erros", errs)
    print("fontes", pg.evaluate("[document.fonts.check('700 16px \"Space Mono\"'),document.fonts.check('16px \"Inter Variable\"')]"))
    # menor corpo de texto fora das pranchas técnicas (identidade: nada abaixo de 12 px)
    print("menor fonte", pg.evaluate("""(()=>{let m=99,q='';for(const e of document.querySelectorAll('body *')){
      if(e.closest('svg.dt')||!e.childNodes.length)continue;const t=[...e.childNodes].some(n=>n.nodeType===3&&n.textContent.trim());
      if(!t)continue;const r=e.getBoundingClientRect();if(!r.width)continue;let f=parseFloat(getComputedStyle(e).fontSize);
      const sv=e.closest('svg');if(sv&&sv.viewBox.baseVal&&sv.viewBox.baseVal.width){f*=sv.getBoundingClientRect().width/sv.viewBox.baseVal.width}
      if(f<m){m=f;q=e.tagName+'|'+e.textContent.trim().slice(0,30)}}return [Math.round(m*10)/10,q]})()"""))
    pg.screenshot(path=str(out / "tela-topo.png"))
    for sid in ["leitura", "p01", "p02", "p03", "p3d", "val", "esf"]:
        el = pg.query_selector(f"#{sid}")
        if el: el.screenshot(path=str(out / f"tela-{sid}.png"))
    pg.click("#theme"); pg.wait_for_timeout(200)
    pg.screenshot(path=str(out / "tela-dark-topo.png"))
    pg.query_selector("#p05").screenshot(path=str(out / "tela-dark-p05.png"))
    pg.query_selector("#esf").screenshot(path=str(out / "tela-dark-esf.png"))
    pg.query_selector("#val").screenshot(path=str(out / "tela-dark-val.png"))
    pg.click("#theme")
    m = b.new_page(viewport={"width": 390, "height": 800}, device_scale_factor=2)
    m.goto(src.as_uri()); m.wait_for_timeout(300)
    m.screenshot(path=str(out / "mobile-topo.png"))
    m.query_selector("#p01").screenshot(path=str(out / "mobile-p01.png"))
    m.query_selector("#val").screenshot(path=str(out / "mobile-val.png"))
    sw = m.evaluate("document.documentElement.scrollWidth")
    print("mobile scrollWidth", sw)
    pg.emulate_media(media="print")
    pg.pdf(path=str(out / "impressao.pdf"), prefer_css_page_size=True, print_background=True)
    b.close()
import fitz
d = fitz.open(str(out / "impressao.pdf"))
print("paginas", d.page_count)
for i, page in enumerate(d):
    r = page.rect
    txt = page.get_text()[:70].replace("\n", " | ")
    print(i + 1, round(r.width / 72 * 25.4, 1), "x", round(r.height / 72 * 25.4, 1), "|", txt)
