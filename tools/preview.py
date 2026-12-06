"""Gera uma página de pré-visualização com as folhas e tira screenshot de cada uma."""
import sys, pathlib, importlib

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

DT_CSS = """
svg.dt{display:block;width:100%;height:auto;background:#fff}
.dt-k{stroke:#000;stroke-width:.5;stroke-linejoin:miter;stroke-linecap:butt}
.dt-k3{stroke:#000;stroke-width:.35}
.dt-f{stroke:#000;stroke-width:.7}
.dt-n{stroke:#000;stroke-width:.25}
.dt-h{stroke:#000;stroke-width:.25;stroke-dasharray:2.5 1}
.dt-c{stroke:#000;stroke-width:.25;stroke-dasharray:6 1 .5 1}
.dt-p{stroke:#000;stroke-width:.25;stroke-dasharray:6 1 .5 1 .5 1}
.dt-a{stroke:none}
.dt-t,.dt-tn{font-family:Arial,Helvetica,"Liberation Sans",sans-serif;fill:#000}
.dt-t{paint-order:stroke;stroke:#fff;stroke-width:.55px;stroke-linejoin:round}
"""


def main():
    import sheets
    importlib.reload(sheets)
    which = sys.argv[1:] or None
    out = HERE.parent / "build" / "folhas"
    out.mkdir(parents=True, exist_ok=True)
    built = sheets.build_all(which)
    html = ["<!doctype html><meta charset=utf-8><style>body{margin:0;background:#888}"
            ".pg{width:840px;margin:10px auto}" + DT_CSS + "</style>"]
    for key, svg in built:
        html.append(f'<div class="pg" id="{key}">{svg}</div>')
    page = out / "preview.html"
    page.write_text("\n".join(html), encoding="utf-8")
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(channel="msedge")
        pg = b.new_page(viewport={"width": 900, "height": 1200}, device_scale_factor=2)
        pg.goto(page.as_uri())
        pg.wait_for_timeout(300)
        for key, _ in built:
            pg.query_selector(f"#{key}").screenshot(path=str(out / f"{key}.png"))
        b.close()
    print("ok", [k for k, _ in built])


if __name__ == "__main__":
    main()
