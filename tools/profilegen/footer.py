"""Le bas de page commun, au look GitHub « vanilla » : il ne bascule pas avec les deux styles.

Couleurs et police de GitHub, en deux fichiers (clair et sombre) que le README sert avec
<picture> : c'est le thème GitHub du visiteur qui choisit. Animations jouées une fois au
chargement, depuis un état écrit final. (Commits, PR et séries sont déjà dans les trophées, le
calendrier de contributions, c'est le snake.)
"""
from __future__ import annotations

import math

from .kit import REDUCE, W, esc, write

FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"
PALETTES = {
    "light": "--bg:#ffffff;--fg:#1f2328;--mu:#59636e;--bd:#d1d9e0;--ac:#0969da;--tr:#eff2f5",
    "dark": "--bg:#0d1117;--fg:#f0f6fc;--mu:#9198a1;--bd:#3d444d;--ac:#4493f8;--tr:#21262d",
}


def theme(mode: str) -> str:
    return ("svg{" + PALETTES[mode] + "}"
            ".bg{fill:var(--bg)}.bd{stroke:var(--bd)}.fg{fill:var(--fg)}.mu{fill:var(--mu)}.ac{fill:var(--ac)}"
            f".ftr{{fill:var(--tr)}}text{{font-family:{FONT}}}")

LANG_COLORS = {"JavaScript": "#f1e05a", "Python": "#3572A5", "HTML": "#e34c26", "PHP": "#4F5D95", "CSS": "#663399",
               "TypeScript": "#3178c6", "Java": "#b07219", "C": "#555555", "Shell": "#89e051", "Dockerfile": "#384d54",
               "Other": "#8b949e"}


def t(x, y, s, cls="fg", size=14, weight=400, anchor="start", extra="") -> str:
    a = f' text-anchor="{anchor}"' if anchor != "start" else ""
    return f'<text x="{x:.1f}" y="{y:.1f}" class="{cls}" font-size="{size}" font-weight="{weight}"{a}{extra}>{esc(s)}</text>'


CSS = ("@keyframes grow{from{transform:scaleX(0)}}.grow{animation:grow .7s cubic-bezier(.3,.8,.3,1) both}"
       "@keyframes pop{from{opacity:0;transform:translateY(5px)}}.pop{animation:pop .45s ease-out both}")


def card(x, y, w, h) -> str:
    return f'<rect x="{x + .5:.1f}" y="{y + .5:.1f}" width="{w - 1:.1f}" height="{h - 1:.1f}" rx="6" class="bg bd"/>'


# ---------------------------------------------------------------- la carte des langages

def langs_card(st: dict) -> None:
    b = []
    langs = st["langs"]
    rows_l = math.ceil(len(langs) / 3)
    H = 104 + rows_l * 24
    b.append(card(0, 0, W, H))
    b.append(t(25, 38, "Most Used Languages", "ac", 18, 600))
    b.append(t(W - 25, 37, "my public repos · refreshed every night", "mu", 12, 400, "end"))
    bx, by, bw = 25, 58, W - 50
    b.append(f'<clipPath id="lbar"><rect x="{bx}" y="{by}" width="{bw}" height="10" rx="5"/></clipPath>')
    b.append(f'<rect x="{bx}" y="{by}" width="{bw}" height="10" rx="5" class="ftr"/><g clip-path="url(#lbar)">')
    x = bx
    for i, (n, v) in enumerate(langs):
        wseg = bw * v / 100
        b.append(f'<rect class="grow" x="{x:.1f}" y="{by}" width="{wseg + .5:.1f}" height="10" fill="{LANG_COLORS.get(n, "#8b949e")}" '
                 f'style="transform-origin:{x:.1f}px 0;animation-delay:{.3 + i * .12:.2f}s"/>')
        x += wseg
    b.append("</g>")
    for i, (n, v) in enumerate(langs):
        lx = 25 + (i % 3) * (bw / 3)
        ly = by + 40 + (i // 3) * 24
        b.append(f'<g class="pop" style="animation-delay:{.5 + i * .08:.2f}s">'
                 f'<circle cx="{lx + 5}" cy="{ly - 4}" r="5" fill="{LANG_COLORS.get(n, "#8b949e")}"/>'
                 + f'<text x="{lx + 16:.1f}" y="{ly:.1f}" class="fg" font-size="13" font-weight="600">{esc(n)}'
                 f'<tspan class="mu" font-weight="400" dx="6">{v:.1f}%</tspan></text>' + "</g>")
    title = "Most used languages: " + ", ".join(f"{n} {v:.0f}%" for n, v in langs)
    for mode in PALETTES:
        write(f"langs-{mode}.svg", f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
              f'role="img"><title>{esc(title)}</title><style>{theme(mode)}{CSS}{REDUCE}</style>' + "".join(b) + "</svg>")
