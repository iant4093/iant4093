"""Draws each card's title as an SVG wordmark (Inter Display SemiBold, text as paths).

Run once when a card is added or renamed: python3 .github/scripts/make_wordmarks.py
Needs fontTools and the Inter Display font (set INTER_DISPLAY to its .otf if it isn't
in the default place). Writes assets/titles/<repo>-light.svg and -dark.svg.
"""
import os
import re

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

FONT = os.environ.get("INTER_DISPLAY", "/usr/share/fonts/opentype/inter/InterDisplay-SemiBold.otf")
SIZE = 30          # font size in px
TRACKING = -0.012  # letter spacing, in em
HEIGHT = 36
COLORS = {"light": "#1f2328", "dark": "#f0f6fc"}
HEADING = re.compile(r'<h3 align="center"><a href="https://github\.com/[^/"]+/([^"/]+)">(.*?)</a></h3>')


def wordmark(font, text):
    glyphs = font.getGlyphSet()
    cmap = font.getBestCmap()
    upm = font["head"].unitsPerEm
    scale = SIZE / upm
    ascender = font["hhea"].ascent
    descender = font["hhea"].descent
    baseline = (HEIGHT - (ascender - descender) * scale) / 2 + ascender * scale
    pen = SVGPathPen(glyphs)
    x = 0.0
    for ch in text:
        name = cmap[ord(ch)]
        glyph = glyphs[name]
        tpen = TransformPen(pen, (scale, 0, 0, -scale, x, baseline))
        glyph.draw(tpen)
        x += glyph.width * scale + TRACKING * SIZE
    width = x - TRACKING * SIZE
    return pen.getCommands(), width


def main():
    font = TTFont(FONT)
    readme = open("README.md", encoding="utf-8").read()
    os.makedirs("assets/titles", exist_ok=True)
    for repo, inner in HEADING.findall(readme):
        alt = re.search(r'alt="([^"]+)"', inner)
        text = alt.group(1) if alt else re.sub(r"<[^>]+>", "", inner).strip()
        path, width = wordmark(font, text)
        for theme, color in COLORS.items():
            svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:.0f}" height="{HEIGHT}" '
                   f'viewBox="0 0 {width:.1f} {HEIGHT}" role="img" aria-label="{text}">\n'
                   f'  <path fill="{color}" d="{path}"/>\n</svg>\n')
            with open(f"assets/titles/{repo.lower()}-{theme}.svg", "w", encoding="utf-8") as f:
                f.write(svg)
        print(f"{repo}: {text} ({width:.0f}px)")


if __name__ == "__main__":
    main()
