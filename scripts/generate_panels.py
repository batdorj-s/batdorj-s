"""VOID://SYSTEM - what the film's light does next, as two animated SVGs.

    python3 scripts/generate_panels.py    # writes assets/story.svg, assets/portfolio.svg

One line of light leaves the film, lights each section as it passes, and
becomes the song. Everything shares the film's letters, palette and 75 BPM.
"""
import math
import random
from html import escape

import generate_ascii as film

ASSETS = film.OUTPUT.parent
WIDTH, LEFT = 960, 24
BEAT = 0.8  # seconds
LOOP = BEAT * 20
NIGHT, WHITE, SILVER, DIM, LINE = "#080A0D", "#FFFFFF", "#B4B8BE", "#7B8087", "#20252C"

GLYPHS = film.GLYPHS | {
    "E": ("####", "#   ", "### ", "#   ", "####"),
    "F": ("####", "#   ", "### ", "#   ", "#   "),
    "G": (" ###", "#   ", "# ##", "#  #", " ###"),
    "H": ("#  #", "#  #", "####", "#  #", "#  #"),
    "I": ("#", "#", "#", "#", "#"),
    "L": ("#   ", "#   ", "#   ", "#   ", "####"),
    "N": ("#  #", "## #", "# ##", "#  #", "#  #"),
    "P": ("### ", "#  #", "### ", "#   ", "#   "),
    "U": ("#  #", "#  #", "#  #", "#  #", " ## "),
    "V": ("#   #", "#   #", " # # ", " # # ", "  #  "),
    ">": ("  #  ", "   # ", "#####", "   # ", "  #  "),
}
CAT = ("#   #          ",
       "#####          ",
       "# # #  ######  ",
       "############## ",
       "###############",
       "###############")


def pixels(x, y, word, unit):
    """Top-left corner of every block in a word, and the word's right edge."""
    found = []
    for letter in word:
        for row, line in enumerate(GLYPHS[letter]):
            found += [(x + col * unit, y + row * unit) for col, dot in enumerate(line) if dot == "#"]
        x += (len(GLYPHS[letter][0]) + 1) * unit
    return found, x - unit


def shape(cells, unit):
    return "".join(f"M{x} {y}h{unit}v{unit}h-{unit}z" for x, y in cells)


def text(x, y, words, size, fill=SILVER, weight=400, extra=""):
    """Monospace text pinned to one width, whichever font the reader has."""
    length = len(words) * size * 0.602
    return (f'<text x="{x:.0f}" y="{y:.0f}" font-size="{size}" fill="{fill}" font-weight="{weight}" '
            f'textLength="{length:.1f}" xml:space="preserve" {extra}>{escape(words)}</text>')


def over(x, y, words, size, fill):
    """Text that clears a little night around itself before it is drawn."""
    edge = f'stroke="{NIGHT}" stroke-width="16" stroke-linejoin="round"'
    return text(x, y, words, size, NIGHT, 400, edge) + text(x, y, words, size, fill)


def lit(moment):
    """Style for something the light touches `moment` seconds into the loop."""
    return f'class="lit" style="animation-delay:{moment - LOOP - 0.5:.2f}s"'


def save(name, height, style, body):
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {height}" width="{WIDTH}" height="{height}" font-family="Menlo, Consolas, 'DejaVu Sans Mono', 'Liberation Mono', monospace">
<style>
.blink{{animation:blink {BEAT * 2}s ease-in-out infinite}}
@keyframes blink{{0%,45%{{opacity:1}}60%,85%{{opacity:0}}100%{{opacity:1}}}}
{style}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}
</style>
<rect width="{WIDTH}" height="{height}" fill="{NIGHT}"/>
{body}
</svg>
'''
    (ASSETS / name).write_text(svg)
    print(f"[ OK ] {name}: {len(svg) / 1000:.1f} kB")


def story():
    rng = random.Random(4)
    unit, body = 20, ""
    tools = [("DATA", LEFT + 16, "Python / Pandas / SQL / PySpark"),
             ("DESIGN", 290, "Photoshop / Illustrator / Figma"),
             ("VIDEO", LEFT + 16, "Premiere Pro / DaVinci Resolve"),
             ("DEV", 290, "JavaScript / Git / GitHub")]
    tools_top, tools_step, song = 1100, 190, 2040

    # The road the light takes: down the margin, zigzag through the tools, into the song.
    near, far = 8, WIDTH - 10
    road = [(far, 0)]
    for i in range(4):
        y = tools_top + i * tools_step + 35
        side = near if i % 2 == 0 else far
        road += [(road[-1][0], y), (side, y)]
    road += [(far, song), (0, song)]
    reach = [0]
    for a, b in zip(road, road[1:]):
        reach.append(reach[-1] + math.dist(a, b))
    total = reach[-1]
    travel = LOOP * 0.86

    def when(distance):
        return distance / total * travel

    d = "M" + "L".join(f"{x} {y}" for x, y in road)
    body += f'<path d="{d}" fill="none" stroke="{LINE}" stroke-width="2"/>'
    tails = ((700, 2, 0.35), (420, 3, 0.5), (200, 4, 1), (130, 9, 0.16), (70, 14, 0.12))
    frames = ""
    for i, (tail, width, alpha) in enumerate(tails):
        frames += (f"@keyframes run{i}{{0%{{stroke-dashoffset:{tail}px}}"
                   f"86%,100%{{stroke-dashoffset:{tail - total - 700:.0f}px}}}}")
        body += (f'<path class="run" style="animation-name:run{i}" d="{d}" fill="none" stroke="{WHITE}" '
                 f'stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round" opacity="{alpha}" stroke-dasharray="{tail} {total + 800:.0f}" '
                 f'stroke-dashoffset="{tail}"/>')
    travel *= total / (total + 700)

    # 01: BUILDING and THINGS are solid; DIGITAL is made of living characters.
    body += text(LEFT, 60, "01 / WHOAMI", 30, DIM)
    for word, x, y in (("BUILDING", LEFT, 120), ("THINGS", LEFT + 80, 420)):
        cells, _ = pixels(x, y, word, unit)
        body += f'<path {lit(when(y + 50))} d="{shape(cells, unit)}"/>'
    cells, _ = pixels(LEFT + 200, 270, "DIGITAL", unit)
    body += f'<path d="{shape(cells, unit)}" fill="#343A42"/>'
    for x, y in cells:
        late = (x + y * 0.6) / 260 + rng.uniform(0, 0.5)
        body += (f'<text class="code" style="animation-delay:-{late:.2f}s" x="{x + 10}" y="{y + 17}" '
                 f'font-size="21" font-weight="700" text-anchor="middle">{escape(rng.choice("01{}<>/#@%&$=+"))}</text>')
    body += text(LEFT, 592, "through data, design and technology.", 36, WHITE)
    for i, (x, words) in enumerate(((LEFT, "Data Science student"), (LEFT, "in Ulaanbaatar, Mongolia."),
                                    (150, "I enjoy turning complex"), (150, "information into meaningful"),
                                    (150, "insights and visual experiences."))):
        y = 690 + i * 50 + (26 if i > 1 else 0)
        body += text(x, y, words, 34, SILVER, 400, lit(when(y)))

    # 02: the light threads the tools together.
    body += text(LEFT, tools_top - 40, "02 / TOOLS", 30, DIM)
    for i, (name, x, words) in enumerate(tools):
        y = tools_top + i * tools_step
        cells, end = pixels(x, y, name, 14)
        middle = (x + end) / 2
        before = reach[2 * i + 1] + abs(road[2 * i + 1][0] - middle)
        body += f'<rect x="{x - 18}" y="{y - 6}" width="{end - x + 36}" height="82" fill="{NIGHT}"/>'
        body += f'<path {lit(when(before))} d="{shape(cells, 14)}"/>'
        body += text(x, y + 118, words, 34, SILVER, 400, lit(when(before) + 0.25))

    # 03: the light becomes the song.
    body += f'<rect x="0" y="{song - 8}" width="{WIDTH - 60}" height="16" fill="{NIGHT}"/>'
    body += text(LEFT, song - 150, "03 / CURRENT TRANSMISSION", 30, DIM)
    waves = ""
    for k, (length, height, width, alpha, seconds) in enumerate(
            ((480, 74, 4, 1, 9.6), (320, 46, 3, 0.55, 12.8), (240, 92, 2.5, 0.32, 16))):
        points = " ".join(f"{x} {height * math.sin(math.tau * x / length) * (0.72 + 0.28 * math.sin(math.tau * x / length * 2 + k)):.1f}"
                          for x in range(-length, WIDTH + 1, 8))
        waves += (f'<g class="swell" style="animation-delay:-{k * 1.1}s"><g class="flow" '
                  f'style="--by:{length}px;animation-duration:{seconds}s"><polyline points="{points}" fill="none" '
                  f'stroke="{WHITE}" stroke-width="{width}" stroke-linecap="round" stroke-dasharray=".1 {9 + k * 2}" '
                  f'opacity="{alpha}"/></g></g>')
    body += ('<defs><linearGradient id="fade"><stop offset="0" stop-color="#000"/><stop offset=".18" stop-color="#FFF"/>'
             '<stop offset=".8" stop-color="#FFF"/><stop offset="1" stop-color="#555"/></linearGradient>'
             f'<mask id="edges" maskUnits="userSpaceOnUse" x="0" y="-130" width="{WIDTH}" height="260">'
             f'<rect y="-130" width="{WIDTH}" height="260" fill="url(#fade)"/></mask></defs>'
             f'<g transform="translate(0 {song})"><g mask="url(#edges)">{waves}</g></g>')
    rows = ((LEFT, "LEARNING", "Data Science & AI"), (200, "BUILDING", "Analytics platforms"),
            (LEFT, "EXPLORING", "Creative technology"), (200, "EXPERIMENTING", "Visual storytelling"))
    for i, (x, label, words) in enumerate(rows):
        y = song + 190 + i * 136
        body += text(x, y, f"> {label}", 30, DIM)
        body += text(x, y + 58, words, 50, SILVER, 700, lit(when(total) + 0.6 + i * BEAT))

    save("story.svg", song + 720, f'''
.lit{{fill:{SILVER};animation:lit {LOOP}s linear infinite}}
@keyframes lit{{0%,100%{{fill:{SILVER}}}4%{{fill:{WHITE}}}9%{{fill:{WHITE}}}30%{{fill:{SILVER}}}}}
.run{{animation-duration:{LOOP}s;animation-timing-function:linear;animation-iteration-count:infinite}}
{frames}
.code{{fill:{WHITE};animation:code {BEAT * 4}s ease-in-out infinite}}
@keyframes code{{0%,100%{{opacity:1;transform:translateY(0)}}50%{{opacity:.3;transform:translateY(-2px)}}}}
.flow{{animation:flow 10s linear infinite}}
@keyframes flow{{to{{transform:translateX(var(--by))}}}}
.swell{{animation:swell {BEAT * 4}s ease-in-out infinite}}
@keyframes swell{{0%,100%{{transform:scaleY(1)}}50%{{transform:scaleY(.45)}}}}''', body)


def portfolio():
    light = film.ring_light(0, 0)
    light[light < 0.18] = 0
    ring, size, step, rise = "", 24, 24 * 0.602, 28
    for row, line in enumerate(light):
        words = "".join(film.SOLID[min(len(film.SOLID) - 1, int(v ** 0.8 * len(film.SOLID)))] for v in line).rstrip()
        start = len(words) - len(words.lstrip())
        if words.strip():
            ring += text(420 + (start - 62) * step, 90 + (row - 3) * rise, words[start:], size, "url(#sun)", 400,
                         f'opacity="{0.45 + 0.55 * max(line):.2f}"')
    cx, cy = 715, 350

    unit, top = 17, 430
    cells, end = pixels(LEFT, top, "PORTFOLIO", unit)
    arrow, _ = pixels(end + 2 * unit, top, ">", unit)
    edge = f'stroke="{NIGHT}" stroke-width="18" stroke-linejoin="round" paint-order="stroke"'
    c = 12
    cat_x, cat_y = LEFT + 20 * unit, top - len(CAT) * c
    cat = [(cat_x + x * c, cat_y + y * c) for y, line in enumerate(CAT) for x, dot in enumerate(line) if dot == "#"]
    hip_x, hip_y = cat_x + 14 * c, cat_y + 5.5 * c
    curl = f'd="M{hip_x} {hip_y}h{2.5 * c}v-{3 * c}h{c * 1.2}v-{2 * c}" fill="none" stroke-linecap="square"'
    tail = (f'<g class="tail" style="transform-origin:{hip_x}px {hip_y}px">'
            f'<path {curl} stroke="{NIGHT}" stroke-width="{c * 2.4}"/><path {curl} stroke="{SILVER}" stroke-width="{c}"/></g>')
    body = f'''<defs>
<linearGradient id="sun" gradientUnits="userSpaceOnUse" x1="{cx - 290}" y1="{cy}" x2="{cx + 290}" y2="{cy}">
<stop offset="0" stop-color="#FFF"/><stop offset=".45" stop-color="#8A9098"/><stop offset="1" stop-color="#2A2F36"/>
<animateTransform attributeName="gradientTransform" type="rotate" from="0 {cx} {cy}" to="360 {cx} {cy}" dur="{LOOP}s" repeatCount="indefinite"/>
</linearGradient>
<linearGradient id="gleam" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="300" y2="100">
<stop offset="0" stop-color="#C9CCD1"/><stop offset=".5" stop-color="#FFF"/><stop offset="1" stop-color="#C9CCD1"/>
<animateTransform attributeName="gradientTransform" type="translate" values="-500 0;1300 0;1300 0" keyTimes="0;.5;1" calcMode="spline" keySplines=".45 0 .55 1;0 0 1 1" dur="{BEAT * 10}s" repeatCount="indefinite"/>
</linearGradient></defs>
<g class="hover">{ring}</g>'''
    body += over(LEFT, 60, "04 / ESTABLISH CONNECTION", 30, DIM)
    body += tail + (f'<g class="purr" style="transform-origin:{cat_x}px {top}px"><path d="{shape(cat, c)}" fill="{NIGHT}" '
                    f'stroke="{NIGHT}" stroke-width="18"/><path d="{shape(cat, c)}" fill="{SILVER}"/></g>')
    body += f'<path d="{shape(cells, unit)}" fill="{NIGHT}" stroke="{NIGHT}" stroke-width="18"/>'
    body += f'<path d="{shape(cells, unit)}" fill="url(#gleam)"/>'
    body += f'<g class="push"><path d="{shape(arrow, unit)}" fill="{WHITE}" {edge}/></g>'
    body += over(LEFT, top + 145, "portfolio-batdorj-s.vercel.app", 34, WHITE)
    body += over(LEFT, 712, "END OF TRANSMISSION", 30, DIM)
    body += f'<rect class="blink" x="{LEFT + 19 * 18.06 + 14:.0f}" y="687" width="17" height="30" fill="{WHITE}"/>'
    save("portfolio.svg", 760, f'''
.hover{{animation:hover {BEAT * 10}s ease-in-out infinite}}
@keyframes hover{{50%{{transform:translateY(-14px)}}}}
.push{{animation:push {BEAT * 2}s ease-in-out infinite}}
@keyframes push{{50%{{transform:translateX(14px)}}}}
.tail{{animation:tail {BEAT * 4}s ease-in-out infinite}}
@keyframes tail{{0%,100%{{transform:rotate(-9deg)}}50%{{transform:rotate(16deg)}}}}
.purr{{animation:purr {BEAT * 4}s ease-in-out infinite}}
@keyframes purr{{50%{{transform:scaleY(1.045)}}}}''', body)


if __name__ == "__main__":
    story()
    portfolio()
