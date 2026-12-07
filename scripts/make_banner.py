"""Draw the organization page's banner: the "AI to value" page as an animated SVG.

GitHub shows a profile README's images without running scripts or loading fonts, so the
banner is self-contained: the words are drawn as outlines, and the motion is CSS that
moves dashes along precomputed flow lines (noise on the left, ordered lanes on the right),
the same field as the website's animation.

    python scripts/make_banner.py FONTS_DIR

FONTS_DIR holds stix-two-text-latin-400-normal.woff2 and stix-two-text-latin-400-italic.woff2
(the website repository's fonts/ folder). Writes profile/ai-to-value-dark.svg and
profile/ai-to-value-light.svg. Needs: pip install fonttools brotli uharfbuzz
"""
import io
import math
import os
import random
import sys

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

W, H = 1200, 600
HEADLINE = "AI to value"
LINES = ["Work not for the impossible,", "but for real value."]

THEMES = {
    "dark": {"bg": "#14213b", "noise": "#5f708e", "value": "#ffb445",
             "text": "#eef1f6", "soft": "#bcc6d6", "noise_alpha": 0.5},
    "light": {"bg": "#eef1f5", "noise": "#8592a8", "value": "#b35e00",
              "text": "#14213b", "soft": "#3b4862", "noise_alpha": 0.6},
}


# ---------- text as outlines ----------

def load(path):
    font = TTFont(path)
    font.flavor = None
    buf = io.BytesIO()
    font.save(buf)
    data = buf.getvalue()
    return TTFont(io.BytesIO(data)), hb.Font(hb.Face(data))


def outline(path, text, size, x, baseline, tracking=0.0):
    """SVG path data for text set in the font at path, with kerning."""
    tt, font = load(path)
    upem = tt["head"].unitsPerEm
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(font, buf, {"kern": True, "liga": True})
    glyphs = tt.getGlyphSet()
    s = size / upem
    pen = SVGPathPen(glyphs, ntos=lambda v: f"{v:.1f}".rstrip("0").rstrip("."))
    cx = 0.0
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
        name = tt.getGlyphName(info.codepoint)
        gx = x + (cx + pos.x_offset) * s
        gy = baseline - pos.y_offset * s
        glyphs[name].draw(TransformPen(pen, (s, 0, 0, -s, gx, gy)))
        cx += pos.x_advance + tracking * upem
    return pen.getCommands()


# ---------- the field (same as the website's) ----------

A0, A1 = W * 0.28, W * 0.74
LANES = max(5, round(H / 78))
GAP = H / LANES


def order(x):
    k = (x - A0) / (A1 - A0)
    k = min(1.0, max(0.0, k))
    return k * k * (3 - 2 * k)


def trace(rng, x, y, t, phase, steps, to_edge):
    pts = [(x, y)]
    for _ in range(steps):
        k = order(x)
        ang = (math.sin(x * 0.0105 + t * 0.6) * math.cos(y * 0.0125 - t * 0.45) * 2.6
               + math.sin((x + y) * 0.0068 + t * 0.3) * 1.2 + phase)
        jitter = 0.7 * (1 - k)
        nvx = math.cos(ang) * 1.35 + 0.6 + (rng.random() - 0.5) * jitter
        nvy = math.sin(ang) * 1.35 + (rng.random() - 0.5) * jitter
        lane = (math.floor(y / GAP) + 0.5) * GAP
        vx = nvx + (2.3 - nvx) * k
        vy = nvy + ((lane - y) * 0.07 - nvy) * k
        x, y, t = x + vx, y + vy, t + 0.006
        pts.append((x, y))
        if x > W + 20 or x < -30 or y < -20 or y > H + 20:
            break
        if not to_edge and k > 0.05:
            break
    return pts


def simplify(pts, eps):
    """Ramer-Douglas-Peucker."""
    if len(pts) < 3:
        return pts
    (x1, y1), (x2, y2) = pts[0], pts[-1]
    dx, dy = x2 - x1, y2 - y1
    norm = math.hypot(dx, dy) or 1.0
    far, idx = 0.0, 0
    for i in range(1, len(pts) - 1):
        d = abs(dy * (pts[i][0] - x1) - dx * (pts[i][1] - y1)) / norm
        if d > far:
            far, idx = d, i
    if far <= eps:
        return [pts[0], pts[-1]]
    return simplify(pts[:idx + 1], eps)[:-1] + simplify(pts[idx:], eps)


def num(v):
    s = f"{v:.1f}"
    s = s[:-2] if s.endswith(".0") else s
    return "0" if s == "-0" else s


def path_data(pts):
    pts = [(round(x, 1), round(y, 1)) for x, y in simplify(pts, 0.7)]
    out = [f"M{num(pts[0][0])} {num(pts[0][1])}l"]
    for (px, py), (x, y) in zip(pts, pts[1:]):
        out.append(f"{num(x - px)} {num(y - py)}")
    return " ".join(out)


def flows(seed=7):
    rng = random.Random(seed)
    lines = []
    per_lane = [0] * LANES  # long lines, from the noise into the lanes: the same number per lane
    for _ in range(4000):
        if min(per_lane) >= 10:
            break
        pts = trace(rng, rng.uniform(-10, W * 0.36), rng.uniform(0, H), rng.uniform(0, 12),
                    rng.uniform(-0.9, 0.9), 2000, True)
        lane = int(pts[-1][1] // GAP)
        if pts[-1][0] > W and 0 <= lane < LANES and per_lane[lane] < 10:
            per_lane[lane] += 1
            lines.append(("long", pts))
    for _ in range(260):   # short lines: noise only
        pts = trace(rng, rng.uniform(-10, W * 0.42), rng.uniform(0, H), rng.uniform(0, 12),
                    rng.uniform(-0.9, 0.9), rng.randint(50, 170), False)
        if len(pts) > 12:
            lines.append(("short", pts))
    rng.shuffle(lines)
    return lines, rng


# ---------- the SVG ----------

def svg(theme, fonts, lines, rng):
    c = THEMES[theme]
    regular = os.path.join(fonts, "stix-two-text-latin-400-normal.woff2")
    italic = os.path.join(fonts, "stix-two-text-latin-400-italic.woff2")
    head = outline(regular, HEADLINE, 132, 66, 438, tracking=-0.02)
    sub = [outline(italic, line, 31, 68, 500 + i * 43) for i, line in enumerate(LINES)]

    paths = []
    for kind, pts in lines:
        period, dur = (110, 0.8) if kind == "long" else (36, 0.4)
        delay = -rng.uniform(0, dur)
        paths.append(f'<path class="{kind[0]}" style="animation-delay:{delay:.2f}s" d="{path_data(pts)}"/>')

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-labelledby="t">
<title id="t">AI to value. Work not for the impossible, but for real value.</title>
<style>
.f path {{ fill: none; stroke: url(#flow); stroke-linecap: round; }}
.f .l {{ stroke-width: 1.7; stroke-dasharray: 14 96; animation: l .8s linear infinite; }}
.f .s {{ stroke-width: 1.4; stroke-dasharray: 10 26; animation: s .4s linear infinite; }}
@keyframes l {{ to {{ stroke-dashoffset: -110; }} }}
@keyframes s {{ to {{ stroke-dashoffset: -36; }} }}
@media (prefers-reduced-motion: reduce) {{ .f path {{ animation: none; }} }}
</style>
<defs>
<clipPath id="c"><rect width="{W}" height="{H}" rx="14"/></clipPath>
<linearGradient id="flow" gradientUnits="userSpaceOnUse" x1="{A0:.0f}" y1="0" x2="{A1:.0f}" y2="0">
<stop offset="0" stop-color="{c['noise']}" stop-opacity="{c['noise_alpha']}"/>
<stop offset="1" stop-color="{c['value']}" stop-opacity="0.95"/>
</linearGradient>
<radialGradient id="scrim" cx="0" cy="1" r="0.75">
<stop offset="0" stop-color="{c['bg']}"/>
<stop offset="0.45" stop-color="{c['bg']}" stop-opacity="0.7"/>
<stop offset="0.8" stop-color="{c['bg']}" stop-opacity="0"/>
</radialGradient>
</defs>
<g clip-path="url(#c)">
<rect width="{W}" height="{H}" fill="{c['bg']}"/>
<g class="f">
{chr(10).join(paths)}
</g>
<rect width="{W}" height="{H}" fill="url(#scrim)"/>
<path fill="{c['text']}" d="{head}"/>
<path fill="{c['soft']}" d="{' '.join(sub)}"/>
</g>
</svg>
"""


def main():
    fonts = sys.argv[1] if len(sys.argv) > 1 else "fonts"
    out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "profile")
    os.makedirs(out, exist_ok=True)
    for theme in THEMES:
        lines, rng = flows()
        path = os.path.join(out, f"ai-to-value-{theme}.svg")
        with open(path, "w") as f:
            f.write(svg(theme, fonts, lines, rng))
        print(f"wrote {path} ({os.path.getsize(path) // 1024} KB)")


if __name__ == "__main__":
    main()
