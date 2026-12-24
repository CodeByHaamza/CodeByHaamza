"""Briques communes : chemins, polices en tracés, petits helpers SVG, données GitHub.

Bibliothèque standard uniquement : c'est ce qui tourne chaque nuit dans le workflow.
"""
from __future__ import annotations

import base64
import json
import os
import re
import subprocess
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "assets" / "gen"
ICONS = ROOT / "assets" / "icons"
DATA = ROOT / "data"
W = 860  # largeur de rendu d'un README GitHub

REPO_URL = "https://github.com/CodeByHaamza/CodeByHaamza"

# Heure de génération. PROFILE_NOW (ISO 8601) la fige, pour des rendus reproductibles.
NOW = (datetime.fromisoformat(os.environ["PROFILE_NOW"]) if os.environ.get("PROFILE_NOW")
       else datetime.now(timezone.utc))

PHI = (1 + 5 ** .5) / 2
REDUCE = "@media (prefers-reduced-motion: reduce){*{animation:none!important}}"
SANS = "'Segoe UI','Helvetica Neue',Helvetica,Arial,sans-serif"
SERIF = "Georgia,'Times New Roman',serif"


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


# ---------------------------------------------------------------- polices en tracés

_FONTS: dict[str, dict] = {}
MISSING: set[str] = set()


class Font:
    """Texte dessiné en tracés (data/fonts/<nom>.json, fait par tools/build_fonts.py).

    Chaque glyphe est défini une fois dans <defs> puis réutilisé avec <use> :
    un titre ne pèse que ses lettres distinctes. Une instance par SVG (le préfixe
    évite les collisions d'id entre polices d'un même fichier)."""

    def __init__(self, name: str, prefix: str):
        if name not in _FONTS:
            _FONTS[name] = json.loads((DATA / "fonts" / f"{name}.json").read_text(encoding="utf-8"))
        f = _FONTS[name]
        self.upm, self.g, self.p, self.name = f["unitsPerEm"], f["glyphs"], prefix, name
        self.used: set[str] = set()

    def _glyph(self, ch: str) -> tuple[str, dict]:
        if ch in self.g:
            return ch, self.g[ch]
        if ch.strip():
            MISSING.add(f"{self.name}:{ch}")
        return " ", self.g[" "]

    def width(self, s: str, size: float, track: float = 0) -> float:
        return sum(self._glyph(c)[1]["adv"] for c in s) * size / self.upm + track * max(len(s) - 1, 0)

    def fit(self, s: str, size: float, maxw: float, track: float = 0, floor: float = 8) -> float:
        """La plus grande taille <= size qui tient dans maxw."""
        while size > floor and self.width(s, size, track) > maxw:
            size -= .5
        return size

    def text(self, s: str, x: float, y: float, size: float, fill: str, stroke: str | None = None,
             sw: float = 0, anchor: str = "start", track: float = 0, skew: float = 0, attrs: str = "") -> str:
        k = size / self.upm
        w = self.width(s, size, track)
        x -= w / 2 if anchor == "middle" else w if anchor == "end" else 0
        uses, cx = [], 0.0
        for ch in s:
            key, gl = self._glyph(ch)
            if gl["d"]:
                self.used.add(key)
                uses.append(f'<use href="#{self.p}{ord(key):x}" x="{cx:.0f}"/>')
            cx += gl["adv"] + track / k
        st = (f' stroke="{stroke}" stroke-width="{sw / k:.0f}" stroke-linejoin="round" paint-order="stroke"'
              if stroke else "")
        sk = f" skewX({skew})" if skew else ""
        return (f'<g{attrs} transform="translate({x:.1f} {y:.1f}){sk} scale({k:.5f} {-k:.5f})" fill="{fill}"{st}>'
                + "".join(uses) + "</g>")

    def vtext(self, s: str, x: float, y: float, size: float, fill: str, gap: float = 1.0, **kw) -> str:
        """Écriture verticale (de haut en bas), un glyphe par ligne, centré sur x."""
        out = []
        for i, ch in enumerate(s):
            yy = y + i * size * gap
            t = self.text(ch, x, yy, size, fill, anchor="middle", **kw)
            if ch in "ー—…「」":  # ces signes se tournent en écriture verticale
                t = f'<g transform="rotate(90 {x:.1f} {yy - size * .36:.1f})">{t}</g>'
            out.append(t)
        return "".join(out)

    def defs(self) -> str:
        return "".join(f'<path id="{self.p}{ord(c):x}" d="{self.g[c]["d"]}"/>' for c in sorted(self.used))


# ---------------------------------------------------------------- helpers SVG

def svg_open(w: float, h: float, title: str, desc: str = "") -> str:
    d = f"<desc>{esc(desc)}</desc>" if desc else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:.0f} {h:.0f}" width="{w:.0f}" '
            f'height="{h:.0f}" role="img"><title>{esc(title)}</title>{d}')


def txt(x: float, y: float, s: str, fill: str, size: float = 13, weight: int = 600, anchor: str = "start",
        italic: bool = False, family: str = SANS, attrs: str = "") -> str:
    it = ' font-style="italic"' if italic else ""
    return (f'<text x="{x:.1f}" y="{y:.1f}" fill="{fill}" font-family="{family}" font-size="{size}" '
            f'font-weight="{weight}" text-anchor="{anchor}"{it}{attrs}>{esc(s)}</text>')


def wrap(text: str, max_chars: int) -> list[str]:
    lines, cur = [], ""
    for word in text.split():
        if cur and len(cur) + 1 + len(word) > max_chars:
            lines.append(cur)
            cur = word
        else:
            cur = f"{cur} {word}".strip()
    if cur:
        lines.append(cur)
    return lines


def poly(pts) -> str:
    return " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)


def dots(pid: str, color: str, step: float = 6, r: float = 1.25, angle: float = 45) -> str:
    """Motif de trame (points)."""
    return (f'<pattern id="{pid}" width="{step}" height="{step}" patternUnits="userSpaceOnUse" '
            f'patternTransform="rotate({angle})"><circle cx="{step / 2}" cy="{step / 2}" r="{r}" fill="{color}"/></pattern>')


_ICONS: dict[str, str] = {}


def icon(slug: str | None, cx: float, cy: float, s: float, fill: str) -> str:
    """Un logo simple-icons (viewBox 24) de côté s, centré en (cx, cy)."""
    if not slug:
        return ""
    if slug == "__pygame":  # absent de simple-icons : triangle de lecture
        x, y = cx - s / 2, cy - s / 2
        return (f'<path fill="{fill}" d="M{x + s * .2:.1f} {y + s * .12:.1f}L{x + s * .9:.1f} {cy:.1f}'
                f'L{x + s * .2:.1f} {y + s * .88:.1f}Z"/>')
    if slug not in _ICONS:
        f = ICONS / f"{slug}.svg"
        _ICONS[slug] = " ".join(re.findall(r'<path[^>]*\sd="([^"]+)"', f.read_text(encoding="utf-8"))) if f.exists() else ""
    if not _ICONS[slug]:
        return ""
    return (f'<g fill="{fill}" transform="translate({cx - s / 2:.1f},{cy - s / 2:.1f}) scale({s / 24:.4f})">'
            f'<path d="{_ICONS[slug]}"/></g>')


def data_uri(path: Path, mime: str = "image/png") -> str:
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode()


WRITTEN: set[str] = set()  # les SVG écrits pendant cette génération


def write(name: str, svg: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(svg, encoding="utf-8")
    WRITTEN.add(name)


def save(name: str, parts: list[str]) -> None:
    write(name, "".join(parts) + "</svg>")


# ---------------------------------------------------------------- l'horloge commune des deux styles
# Chaque panneau contient les deux styles et bascule sur la même boucle de T secondes :
#   0 → SWITCH_IN : style PSP ; SWITCH_IN → SHOW_MANGA : transition ;
#   SHOW_MANGA → SWITCH_OUT : style manga ; SWITCH_OUT → T : retour au PSP.
T, SWITCH_IN, SHOW_MANGA, SWITCH_OUT = 28.0, 12.0, 14.0, 26.0


def pc(t: float) -> str:
    """Un instant de la boucle, en pourcentage de keyframes."""
    return f"{max(0.0, min(100.0, t / T * 100)):.3f}%"


def keyframes(name: str, frames: list[tuple[float, str]]) -> str:
    """@keyframes sur la boucle commune : frames = [(secondes, 'déclarations'), ...]."""
    return f"@keyframes {name}{{" + "".join(f"{pc(t)}{{{css}}}" for t, css in frames) + "}"


def on_loop(cls: str, name: str, extra: str = "") -> str:
    return f".{cls}{{{extra}animation:{name} {T:g}s linear infinite}}"


Layer = tuple  # (defs, css, body)


def prefix_layer(layer: tuple, pre: str) -> tuple:
    """Préfixe les id et les classes d'un calque, pour en superposer deux dans un même SVG."""
    defs, css, body = layer
    text = defs + "\x00" + body
    ids = set(re.findall(r'\bid="([^"]+)"', text))
    text = re.sub(r'\bid="([^"]+)"', lambda m: f'id="{pre}{m.group(1)}"', text)
    text = re.sub(r'(url\(#|href="#)([^)"]+)',
                  lambda m: m.group(1) + (pre + m.group(2) if m.group(2) in ids else m.group(2)), text)
    text = re.sub(r'\bclass="([^"]+)"', lambda m: 'class="' + " ".join(pre + c for c in m.group(1).split()) + '"', text)
    css = re.sub(r"(?<![\w-])\.([a-zA-Z][\w-]*)", lambda m: "." + pre + m.group(1), css)
    defs, body = text.split("\x00")
    return defs, css, body


def slug(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.replace("œ", "oe").replace("Œ", "Oe"))
    return re.sub(r"[^a-z0-9]+", "-", s.encode("ascii", "ignore").decode().lower()).strip("-")


def num(n: int) -> str:
    return f"{n:,}"


# ---------------------------------------------------------------- données GitHub

GQL = """
query {
  user(login: "%s") {
    login
    contributionsCollection {
      totalCommitContributions restrictedContributionsCount
      totalPullRequestContributions
      totalPullRequestReviewContributions
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
      nodes {
        name
        languages(first: 12, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name } }
        }
      }
    }
  }
}
"""


def _rest(path: str):
    r = subprocess.run(["gh", "api", path], capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        raise RuntimeError(r.stderr.strip()[:200])
    return json.loads(r.stdout)


def fetch_projects(cfg: dict, old: dict) -> dict:
    """Étoiles, dernier push ou nombre de dépôts de chaque projet, d'après son URL GitHub.

    Si un appel échoue, on garde les valeurs de la veille : le profil n'a pas à tomber pour ça.
    """
    out = {}
    for pr in cfg["projects"]:
        path = pr["url"].split("github.com/")[1].strip("/")
        try:
            if "/" in path:
                r = _rest(f"repos/{path}")
                out[pr["name"]] = {"stars": r["stargazers_count"], "pushed": r["pushed_at"][:10]}
            else:
                rs = _rest(f"orgs/{path}/repos?type=public&per_page=100")
                out[pr["name"]] = {"stars": sum(r["stargazers_count"] for r in rs), "repos": len(rs)}
        except RuntimeError as e:
            print(f"{path} : {e} (valeurs précédentes gardées)")
            if pr["name"] in old:
                out[pr["name"]] = old[pr["name"]]
    return out


def fetch(cfg: dict, login: str) -> None:
    DATA.mkdir(exist_ok=True)
    f = DATA / "gh-raw.json"
    old = json.loads(f.read_text(encoding="utf-8")).get("projects", {}) if f.exists() else {}
    r = subprocess.run(["gh", "api", "graphql", "-f", f"query={GQL % login}"],
                       capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        raise SystemExit(f"gh a echoue : {r.stderr[:400]}")
    raw = json.loads(r.stdout)
    raw["projects"] = fetch_projects(cfg, old)
    f.write_text(json.dumps(raw, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def load_cfg() -> dict:
    return json.loads((DATA / "profile.json").read_text(encoding="utf-8"))


def load_gh() -> dict:
    f = DATA / "gh-raw.json"
    if not f.exists():
        raise SystemExit("data/gh-raw.json absent — lance avec --fetch")
    return json.loads(f.read_text(encoding="utf-8"))


def live_projects(cfg: dict, gh: dict) -> None:
    """Pose sur chaque projet ses chiffres du jour, et remplit {repos} dans sa ligne de détails."""
    for pr in cfg["projects"]:
        pr.update(gh.get("projects", {}).get(pr["name"], {}))
        pr["meta"] = pr["meta"].replace("{repos}", str(pr.get("repos", "")))


def longest_streak(weeks: list[dict]) -> int:
    best = run = 0
    for wk in weeks:
        for d in wk["contributionDays"]:
            run = run + 1 if d["contributionCount"] > 0 else 0
            best = max(best, run)
    return best


def languages(repos: list[dict], top: int = 6) -> list[tuple[str, float]]:
    tot: dict[str, int] = {}
    for r in repos:
        for e in r["languages"]["edges"]:
            tot[e["node"]["name"]] = tot.get(e["node"]["name"], 0) + e["size"]
    allsum = sum(tot.values()) or 1
    ranked = sorted(tot.items(), key=lambda kv: -kv[1])
    out = [(n, v * 100.0 / allsum) for n, v in ranked[:top]]
    rest = sum(v for _, v in ranked[top:]) * 100.0 / allsum
    if rest > 0.4:
        out.append(("Other", rest))
    return out


def stats(gh: dict) -> dict:
    """Toutes les grandeurs dont les deux styles ont besoin, calculées une fois."""
    gh = gh["data"]["user"]
    cc = gh["contributionsCollection"]
    cal = cc["contributionCalendar"]
    repos = gh["repositories"]["nodes"]
    best = longest_streak(cal["weeks"])
    nlangs = len({e["node"]["name"] for r in repos for e in r["languages"]["edges"]})
    s = dict(commits=cc["totalCommitContributions"] + cc["restrictedContributionsCount"],
             prs=cc["totalPullRequestContributions"], reviews=cc["totalPullRequestReviewContributions"],
             total=cal["totalContributions"], best=best, nlangs=nlangs, langs=languages(repos))
    s["grades"] = [grade(s[k], th) for _, _, k, th in GRADE_AXES]
    return s


# Les six axes notés de A à E (fiche de Stand côté manga, trophées côté PSP).
GRADES = "EDCBA"
GRADE_AXES = [
    ("POWER", "破壊力", "commits", [300, 1000, 2500, 4000]),
    ("SPEED", "スピード", "prs", [20, 80, 200, 500]),
    ("RANGE", "射程距離", "nlangs", [2, 4, 7, 12]),
    ("STAMINA", "持続力", "best", [7, 21, 45, 90]),
    ("PRECISION", "精密動作性", "reviews", [10, 30, 80, 200]),
    ("POTENTIAL", "成長性", "total", [500, 1500, 3000, 5000]),
]
UNIT = {"commits": "commits", "prs": "PRs", "nlangs": "languages", "best": "day streak", "reviews": "reviews",
        "total": "contributions"}


def grade(v: int, th: list[int]) -> int:
    """0..4, c'est-à-dire E..A."""
    return sum(v >= t for t in th)
