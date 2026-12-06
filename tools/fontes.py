"""Gera assets/fonts.css com as fontes da identidade ~/petro embutidas em base64.

Space Mono (400 e 700) e Inter Variable, subconjunto latin (cobre o português),
tiradas dos pacotes fontsource (@fontsource/space-mono e @fontsource-variable/inter) de um
projeto Node. As duas são SIL Open Font License 1.1.

uso: python tools/fontes.py <pasta do projeto que tem node_modules>
"""
import base64, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
LATIN = ("U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,"
         "U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD")


def face(family, arq, peso, fmt):
    b64 = base64.b64encode(arq.read_bytes()).decode("ascii")
    return (f"@font-face{{font-family:'{family}';font-style:normal;font-display:swap;font-weight:{peso};"
            f"src:url(data:font/woff2;base64,{b64}) format('{fmt}');unicode-range:{LATIN}}}\n")


def main(blog):
    nm = pathlib.Path(blog) / "node_modules"
    sm = nm / "@fontsource" / "space-mono" / "files"
    it = nm / "@fontsource-variable" / "inter" / "files"
    css = ["/* Space Mono e Inter: SIL Open Font License 1.1 (fontsource). Identidade ~/petro. */\n",
           face("Space Mono", sm / "space-mono-latin-400-normal.woff2", "400", "woff2"),
           face("Space Mono", sm / "space-mono-latin-700-normal.woff2", "700", "woff2"),
           face("Inter Variable", it / "inter-latin-wght-normal.woff2", "100 900", "woff2-variations")]
    out = ROOT / "assets" / "fonts.css"
    out.write_text("".join(css), encoding="utf-8")
    print(out, out.stat().st_size)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(sys.argv[1])
