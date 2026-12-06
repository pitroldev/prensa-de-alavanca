"""Página mínima com a seção de esforços (build/verificacao/preview-sim.html).

Extrai o bloco CSS = r\"\"\"...\"\"\" de tools/build_html.py lendo o arquivo como texto
(sem importar), soma assets/fonts.css e assets/simulacao.css, monta o corpo com
tools/esforcos_html.py e embute analise/simulacao.json e assets/simulacao.js.
"""
import json, pathlib, re, sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
from esforcos_html import esforcos_html  # noqa: E402


def css_da_pagina():
    txt = (HERE / "build_html.py").read_text(encoding="utf-8")
    m = re.search(r'CSS = r"""(.*?)"""', txt, flags=re.S)
    assert m, "bloco CSS não encontrado em build_html.py"
    return m.group(1)


def monta(saida=None):
    SIM = json.loads((ROOT / "analise" / "simulacao.json").read_text(encoding="utf-8"))
    css = (ROOT / "assets" / "fonts.css").read_text(encoding="utf-8") + css_da_pagina() + \
        (ROOT / "assets" / "simulacao.css").read_text(encoding="utf-8")
    js = (ROOT / "assets" / "simulacao.js").read_text(encoding="utf-8")
    dados = json.dumps(SIM, ensure_ascii=False, separators=(",", ":"))
    assert "</script" not in dados and "</script" not in js
    corpo = esforcos_html(SIM)
    html = f"""<!doctype html><html lang="pt-BR" data-theme="dark"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="dark light">
<title>simulação de esforços · prévia</title>
<script>(()=>{{const t=new URLSearchParams(location.search).get('tema');if(t)document.documentElement.dataset.theme=t}})()</script>
<style>{css}</style></head><body>
<header><div class="shell"><span class="mark">~/petro</span><nav class="util"><button type="button" id="theme">[tema]</button></nav></div></header>
<main><section class="chapter" id="esf"><div class="chapter-heading"><span class="chapter-marker" aria-hidden="true"></span><h2>simulação de esforços</h2></div>
<div class="chapter-body"><p class="chapter-meta">alavanca · pressão · madeira · aço</p>
{corpo}
</div></section></main>
<script>document.getElementById('theme').addEventListener('click',()=>{{const r=document.documentElement;r.dataset.theme=r.dataset.theme==='light'?'dark':'light'}})</script>
<script type="application/json" id="sim-data">{dados}</script>
<script>
{js}</script></body></html>"""
    out = pathlib.Path(saida) if saida else ROOT / "build" / "verificacao" / "preview-sim.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    return out, len(dados.encode("utf-8"))


if __name__ == "__main__":
    o, n = monta()
    print(o, f"json {n / 1024:.1f} kB")
