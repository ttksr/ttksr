#!/usr/bin/env python3
"""Draws the picture of the README, in points, dark and light, wide and for phones: python3 tools/draw.py

A lock opens once, then six tools stand where it was: the attack above, the defence below.
To rename a tool or change its sentence: TOOLS. To change its drawing: the function of the same name.
Texts are turned into outlines, because GitHub loads no font inside a picture.
Needs: pip install uharfbuzz fonttools brotli pillow
"""
import io, math, pathlib, random, re
from collections import defaultdict
import uharfbuzz as hb
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from PIL import Image, ImageDraw, ImageFont

HERE = pathlib.Path(__file__).parent
OUT = HERE.parent / 'assets'
TAU = math.tau
THEMES = {'dark': dict(bg='#000', fg='#fff', mid='#a3a3a3', low='#7f7f7f'),
          'light': dict(bg='#fff', fg='#000', mid='#4d4d4d', low='#6b6b6b')}

# ---------- what is written ----------

# drawing, sentence, name, note
TOOLS = {'attack': [('mire', 'Three doors to try.', 'Mire', ''),
                    ('rossignol', 'Bob sees too much.', 'Rossignol', ''),
                    ('cairn', 'Two steps to root.', 'Cairn', '')],
         'defence': [('vigie', '2 strangers aboard.', 'Vigie', ''),
                     ('judas', 'Someone believes they got in.', 'Judas', ''),
                     ('prunelle', 'An SSH key was added.', 'Prunelle', '')]}
OPENED = 'You’re in.'

# ---------- tools ----------

clamp = lambda x, a=0, b=1: max(a, min(b, x))
num = lambda v: (f'{v:.1f}'.rstrip('0').rstrip('.') or '0').replace('-0.', '-.').removeprefix('0') or '0'


class Face:
    def __init__(self, file, **axes):
        font = TTFont(HERE / 'fonts' / file); font.flavor = None
        data = io.BytesIO(); font.save(data)
        self.face = hb.Face(data.getvalue()); self.font = hb.Font(self.face)
        if axes: self.font.set_variations(axes)

    def write(self, text, x, y, size, fill, track=0, anchor='start'):
        buf = hb.Buffer(); buf.add_str(text); buf.guess_segment_properties()
        hb.shape(self.font, buf, {'calt': False, 'liga': not track})
        k = size / self.face.upem
        wide = sum(p.x_advance * k + track * size for p in buf.glyph_positions)
        x -= {'start': 0, 'middle': wide / 2, 'end': wide}[anchor]
        d = []
        P = lambda *v: ' '.join(f'{(x if i % 2 == 0 else y) + (1 if i % 2 == 0 else -1) * q * k:.2f}' for i, q in enumerate(v))
        for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
            pen = hb.DrawFuncs()
            pen.set_move_to_func(lambda a, b, _: d.append('M' + P(a, b)))
            pen.set_line_to_func(lambda a, b, _: d.append('L' + P(a, b)))
            pen.set_quadratic_to_func(lambda a, b, e, f, _: d.append('Q' + P(a, b, e, f)))
            pen.set_cubic_to_func(lambda a, b, e, f, g, h, _: d.append('C' + P(a, b, e, f, g, h)))
            pen.set_close_path_func(lambda _: d.append('Z'))
            self.font.draw_glyph(info.codepoint, pen, None)
            x += pos.x_advance * k + track * size
        return f'<path fill="{fill}" d="{"".join(d)}"/>'


SANS = Face('host-grotesk-latin-wght-normal.woff2', wght=400)
BOLD = Face('host-grotesk-latin-wght-normal.woff2', wght=500)
MONO = Face('jetbrains-mono-latin-400-normal.woff2')


def points(pts, levels=8, digits=1):
    """(x, y, radius, light) -> one path of round dots per size and light."""
    groups = defaultdict(set)
    for x, y, r, a in pts:
        a = math.ceil(clamp(a) * levels) / levels
        if a > 0: groups[round(r * 2, 1), round(a, 2)].add((round(x, digits), round(y, digits)))
    out = []
    for (size, a), where in sorted(groups.items()):
        d, px, py = [], 0, 0
        for x, y in sorted(where, key=lambda p: (p[1], p[0])):
            f = lambda v: f'{v:.{digits}f}'.rstrip('0').rstrip('.') if digits else str(v)
            d.append(f'm{f(x - px)} {f(y - py)}h0'); px, py = x, y
        out.append(f'<path stroke-width="{size}"' + (f' opacity="{a}"' if a < 1 else '') + f' d="{"".join(d)}"/>')
    return ''.join(out)


def svg(name, w, h, label, draw, css='', top=0, left=0):
    for theme, c in THEMES.items():
        style = css + '@media(prefers-reduced-motion:reduce){*{animation:none!important}}' if css else ''
        text = (f'<svg xmlns="http://www.w3.org/2000/svg" style="background:{c["bg"]}" viewBox="{left} {top} {w} {h}" width="{w}" height="{h}" role="img" aria-label="{label}">'
                + (f'<style>{style}</style>' if style else '')
                + f'<rect x="{left}" y="{top}" width="{w}" height="{h}" fill="{c["bg"]}"/>' + draw(c) + '</svg>\n')
        (OUT / f'{name}-{theme}.svg').write_text(text)


ink = lambda c, body, more='': f'<g fill="none" stroke="{c["fg"]}" stroke-linecap="round"{more}>{body}</g>'


def film(frames, times, total, rest, prefix='f'):
    """Frames shown one at a time. times: [(second, frame)], the last one holds until total. rest: the still picture."""
    css, body = '', ''
    for f, picture in enumerate(frames):
        keys, on = [], None
        for t, which in times:
            if (which == f) != on: on = which == f; keys.append(f'{t / total * 100:.2f}%{{opacity:{int(on)}}}')
        css += f'@keyframes {prefix}{f}{{{"".join(keys)}}}.{prefix}{f}{{opacity:{int(f == rest)};animation:{prefix}{f} {total}s step-end infinite}}'
        body += f'<g class="{prefix}{f}">{picture}</g>'
    return css, body


# ---------- the lock: the pins set, the plug turns ----------

HALF, PINS = 1.7, [1.15, 0.6, 0.05, -0.5, -1.05]
KEY = [90, 200, 140, 230, 60, 120, 40, 210, 90, 170]  # how the pins are cut, then how far each one is lifted


def bend(y):
    def s(a, b): t = clamp((y - a) / (b - a)); return t * t * (3 - 2 * t)
    return 0.085 * (s(.36, .26) - 2 * s(.06, -.04) + 1.75 * s(-.26, -.36))


wide = lambda y: .115 if y < -.36 else .088
def span(a, b, step):
    while a < b: yield a; a += step


def profile(step):
    a0 = math.asin(.807)
    yield from ((math.cos(a), math.sin(a)) for a in span(-a0, math.pi + a0, step))
    for y in span(-2.29, -.807, step): yield .59, y; yield -.59, y
    yield from ((.59 * math.cos(a), -2.29 + .59 * math.sin(a)) for a in span(math.pi, TAU, step / .59))


def keyway(step):
    for y in span(-.6, .5, step): yield bend(y) - wide(y), y; yield bend(y) + wide(y), y
    for i in range(-4, 5): yield bend(.5) + i / 4 * wide(.5), .5; yield bend(-.6) + i / 4 * wide(-.6), -.6


def lock(ox, oy, unit, yaw=.42, pitch=.12, cam=10):
    cy, sy, cp, sp = math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch)

    def slice_(z):  # where a slice of the lock stands, and how it is seen
        depth = cam - cp * cy * z; k = unit * cam / depth
        return k, ox + sy * z * k, oy + sp * cy * z * k, clamp(1.25 - (depth - cam + 1.7) * .2, .25, 1.2)

    def see(x, y, z):
        k, X, Y, lum = slice_(z); return X + cy * x * k, Y - (cp * y + sp * sy * x) * k, lum

    size = .62
    still, plug, pin, driver, spring = [], defaultdict(list), [defaultdict(list) for _ in PINS], [[] for _ in PINS], [[] for _ in PINS]
    body = lambda x, y, z, b: still.append((*see(x, y, z)[:2], size, b * see(x, y, z)[2]))
    turn = lambda x, y, z, b: plug[round(z, 3)].append((x, y, b))
    for x, y in profile(.016): body(x, y, HALF, 1)
    for x, y in profile(.03): body(x, y, -HALF, .5)
    for z in span(-HALF + .2, HALF, .2):
        for x, y in profile(.07): body(x, y, z, .2)
    for a in span(0, TAU, .02): turn(.75 * math.cos(a), .75 * math.sin(a), HALF, 1)
    for z in span(-HALF, HALF, .24):
        for a in span(0, TAU, .1): turn(.75 * math.cos(a), .75 * math.sin(a), z, .16)
    for r in span(.08, .71, .052):
        for a in span(0, TAU, .052 / r):
            x, y = r * math.cos(a), r * math.sin(a)
            if not (-.64 < y < .54 and abs(x - bend(y)) < wide(y) + .035): turn(x, y, HALF, .42)
    for y in span(-2.85, 1, .066):
        for x in span(-.99, 1, .066):
            r = math.hypot(x, y)
            if r > .8 and (r < .96 or (abs(x) < .56 and -2.29 < y < 0) or math.hypot(x, y + 2.29) < .55): body(x, y, HALF, .3)
    for x, y in keyway(.012): turn(x, y, HALF, 1)
    for z in span(-HALF, HALF, .13):
        for x, y in keyway(.05): turn(x, y, z, .3)
    for i, z in enumerate(PINS):
        top = -.77 + .2 + KEY[i] / 255 * .16
        def ring(y, n, to, b, r=.15):
            for k in range(n):
                a = k / n * TAU; to(r * math.cos(a), y, z + r * math.sin(a), b)
        inner = lambda x, y, z, b: pin[i][round(z, 2)].append((x, y, b))
        outer = lambda x, y, z, b: driver[i].append((*see(x, y, z)[:2], size, b * see(x, y, z)[2]))
        for y in span(-.77, top, .045): ring(y, 20, inner, .85)
        ring(top + .04, 12, inner, 1, .08)
        for y in span(-1.32, -.79, .045): ring(y, 20, outer, .85)
        for k in range(170):
            a = k / 170 * TAU * 8; X, Y, lum = see(.12 * math.cos(a), -2.72 + 1.38 * k / 170, z + .12 * math.sin(a)); spring[i].append((X, Y, size, .7 * lum))

    # nine seconds: the pins set one by one, the plug turns, waits, and comes back
    css = ('@keyframes turn{0%,26%{transform:rotate(0)}36%,72%{transform:rotate(-90deg)}82%,100%{transform:rotate(0)}}'
           '.t{animation:turn 9s cubic-bezier(.6,0,.3,1) infinite}')
    def slab(z, dots, inside=''):  # a slice of the plug turns in its own plane
        k, X, Y, lum = slice_(z); lum *= .999
        m = f'matrix({cy * k:.3f} {-sp * sy * k:.3f} 0 {-cp * k:.3f} {X:.2f} {Y:.2f})'
        levels = defaultdict(set)
        for x, y, b in dots: levels[math.ceil(clamp(b * lum) * 8) / 8].add((round(x, 3), round(y, 3)))
        s = ''.join(f'<path opacity="{a:g}" d="{"".join(f"M{x:g} {y:g}h0" for x, y in sorted(p))}"/>' for a, p in levels.items())
        return f'<g transform="{m}"><g class="t">{f"""<g class="{inside}">""" if inside else ""}{s}{"</g>" if inside else ""}</g></g>'
    parts = [points(still)] + [slab(z, d) for z, d in sorted(plug.items())]
    for i, z in enumerate(PINS):
        up = .1 + KEY[i + 5] / 255 * .14; a = 5 + i * 3.4; k = slice_(z)[0] * cp
        css += (f'@keyframes k{i}{{0%,{a:g}%{{transform:translateY({up:.3f}px)}}{a + 2:g}%,90%{{transform:none}}96%,100%{{transform:translateY({up:.3f}px)}}}}'
                f'@keyframes d{i}{{0%,{a:g}%{{transform:translateY({-up * k:.2f}px)}}{a + 2:g}%,90%{{transform:none}}96%,100%{{transform:translateY({-up * k:.2f}px)}}}}'
                f'.k{i}{{animation:k{i} 9s ease-in-out infinite}}.d{i}{{animation:d{i} 9s ease-in-out infinite}}')
        parts += [slab(q, d, f'k{i}') for q, d in sorted(pin[i].items())]
        parts += [f'<g class="d{i}">{points(driver[i])}</g>', points(spring[i])]
    css += f'.t path{{vector-effect:non-scaling-stroke;stroke-width:{size * 2}px}}'
    return css, ''.join(parts)


# ---------- the six tools ----------

W, TALL = 416, 236  # the size of a drawing
ART = {}


def keep(name, body, css): ART[name] = (body if callable(body) else lambda c: body, css)
def label(text, x, y, c, anchor='middle'): return f'<g stroke="none">{MONO.write(text, x, y, 22, c, 0, anchor)}</g>'


def vigie():
    RING, N, w, h = [.38, .68, .94], 15, W, TALL
    at = lambda a, r: (w / 2 + math.sin(a) * r * w * .485, h - 16 - math.cos(a) * r * (h - 34))
    base, beam, SECT = [], defaultdict(list), 40
    for i in range(2, N + 1):
        n, r = round(i * 5.2), i / (N + .6); main = any(abs(q - r) < .5 / N for q in RING)
        for k in range(n + 1):
            a = (k / n - .5) * math.pi; x, y = at(a, r); q = 1.4 if main else .9
            base.append((x, y, q, .42 if main else .16)); beam[min(SECT - 1, int(k / n * SECT))].append((x, y, q, .9))
    css = '@keyframes b{0%,5%{opacity:.9}14%,100%{opacity:0}}.b{opacity:0;animation:b 7s linear infinite}@keyframes n{50%{opacity:.15}}.n{animation:n 1.4s steps(1) infinite}'
    out = points(base) + ''.join(f'<g class="b" style="animation-delay:{s / SECT * 7 - 7:.2f}s">{points(d)}</g>' for s, d in sorted(beam.items()))
    for a, r in [(-.62, .38), (.12, .38), (.72, .38), (-1.0, .68), (-.18, .68)]: out += points([(*at(a, r), 5, 1)])
    out += points([(*at(0, 0), 7.5, 1)])
    for a, r in [(-.93, .94), (.5, .94)]:
        x, y = at(a, r); out += f'<g class="n"><circle cx="{x:.1f}" cy="{y:.1f}" r="6" stroke-width="2"/><circle cx="{x:.1f}" cy="{y:.1f}" r="11" stroke-width="1" opacity=".5"/></g>'
    keep('vigie', out, css)


def grid(light, w, h, step):
    nx, ny = int(w / step / 2), int(h / step / 2)
    for i in range(-nx, nx + 1):
        for j in range(-ny, ny + 1):
            l = clamp(light(i * step, j * step, i, j))
            if l > .02: yield W / 2 + i * step, TALL / 2 + j * step, step * (.13 + .25 * round(l * 7) / 7), .16 + .84 * l


def judas():
    size, step = 224, 5.6
    near = lambda d, w: clamp(1 - abs(d) / w)
    def chance(a, b): s = math.sin(a * 127.1 + b * 311.7) * 43758.5453; return s - math.floor(s)
    def seen(come):
        def light(px, py, i, j):
            x, y = px / (size / 2 - 3), py / (size / 2 - 3); r = math.hypot(x, y)
            if r > .88: return 0
            k = 1 / math.sqrt(1.12 - r * r); u, v = x * k, y * k
            if come > .01:
                s = .12 + .88 * come; X, Y = u / s, v / s + .1 * (1 - come)
                head, body = math.hypot(X / .25, (Y + .24) / .32), math.hypot(X / .62, (Y - .86) / .78)
                if head < 1 or body < 1: return .95 if (head if head < 1 else body) > .86 else .3 + .22 * chance(i, j)
                if head < 1.16 or body < 1.09: return 0
            d = max(abs(u), abs(v) * .86, 1e-6)
            if d < .2: return .4 - .34 * come
            return .07 + .36 * max(near(((math.log(d / .2) * 2.2) % 1) - .5, .16), near(abs(u) - abs(v) * .86, .035))
        return light
    rim = lambda x, y, i, j: .95 if .935 < math.hypot(x, y) / (size / 2 - 3) <= 1.0 else 0
    steps = 9; frames = [points(grid(seen((lambda t: t * t * (3 - 2 * t))(f / steps)), size, size, step)) for f in range(steps + 1)]
    times = [(0, 0)] + [(1.6 + f * .13, f) for f in range(1, steps + 1)] + [(7.5 + f * .13, steps - f) for f in range(1, steps + 1)]
    css, body = film(frames, times, 10, steps)
    keep('judas', points(grid(rim, size, size, step)) + body, css)


def prunelle():
    w, h, step = 400, 224, 6.6
    def eye(gx, gy, open_):
        def light(px, py, i, j):
            x, Hh = px / (w / 2 - 6), h / 2 - 8
            if abs(x) > 1: return 0
            arch = 1 - x * x; lid = arch ** .85 * Hh * .92 * open_; e = abs(py) - lid
            if abs(e) < step * .75: return 1
            if e > 0: return .25 if py < 0 and abs(abs(py) - arch ** .7 * Hh * 1.02) < step * .5 else 0
            cx, cy = gx * Hh, gy * Hh; r, I = math.hypot(px - cx, py - cy), Hh * .66
            if r < I * .4: return 1 if math.hypot(px - cx + I * .15, py - cy + I * .16) < I * .11 else 0
            if r < I: return 1 if r > I * .9 else .45 + .4 * abs(math.sin(math.atan2(py - cy, px - cx) * 11))
            return 0 if r < I * 1.08 else .08
        return points(grid(light, w, h, step))
    looks = [(0, 0, 1), (-.22, -.03, 1), (-.45, -.06, 1), (-.45, -.06, .5), (-.45, -.06, .06), (.22, 0, 1), (.42, 0, 1), (0, 0, .5), (0, 0, .06)]
    times = [(0, 0), (1.6, 1), (1.7, 2), (4.0, 3), (4.07, 4), (4.17, 3), (4.24, 2), (5.6, 1), (5.7, 0), (5.8, 5), (5.9, 6), (7.6, 5), (7.7, 0), (8.6, 7), (8.67, 8), (8.77, 7), (8.84, 0)]
    css, body = film([eye(*l) for l in looks], times, 9.5, 2)
    keep('prunelle', body, css)


def mire():
    K, x0, y0, g = 15, W / 2, TALL / 2 - 2, TALL * .47 / 15
    def chance(n): x = math.sin(n * 127.1 + 11.7) * 43758.5453; return x - math.floor(x)
    def at(k, a):
        r, s = k * g, math.sin(a); low = max(0, s)
        return (x0 + r * .82 * math.cos(a) * (1 + low * .12) + math.sin(a * 3 + k * .5) * g * .3 + low * low * g * 1.2,
                y0 + r * s + math.cos(a * 2 + k * .35) * g * .35)
    css = '@keyframes r{0%,3%{opacity:0}7%,94%{opacity:1}98%,100%{opacity:0}}.r{animation:r 12s linear infinite both}@keyframes m{0%,22%{opacity:0}23%,94%{opacity:1}97%,100%{opacity:0}}.m{animation:m 12s linear infinite both}'
    out = ''
    for k in range(1, K + 1):
        n = round(TAU * k * g * .9 / 4.7)
        ridge = [(*at(k, i / n * TAU), 1.05, .45) for i in range(n) if not math.sin(k * 12.9 + math.floor(i / n * TAU * 2.6) * 78.2) > .86]
        out += f'<g class="r" style="animation-delay:{(K - k) * .11:.2f}s">{points(ridge)}</g>'
    out += '<g class="m" style="animation-delay:-.4s">' + points([(*at(10 + round(chance(m) * 5), chance(m + .5) * TAU), 2, .85) for m in range(38)]) + '</g>'
    for i, (k, a, side) in enumerate([(2.6, 3.75, -1), (4.6, .55, 1), (6.4, 2.35, -1)]):
        x, y = at(k, a); end = x0 + side * 168
        ring = [(x + 10 * math.cos(q / 14 * TAU), y + 10 * math.sin(q / 14 * TAU), 1.2, 1) for q in range(14)]
        n = int((abs(end - x) - 14) / 5.5); trail = [(x + side * (14 + q * 5.5), y, .95, .65) for q in range(n + 1)]
        out += (f'<g class="m" style="animation-delay:{i * .45:.2f}s">' + points([(x, y, 3.8, 1)] + ring + trail)
                + f'<g stroke="none">{MONO.write(str(i + 1), end + side * 12, y + 8, 22, "@fg", 0, "middle")}</g></g>')
    keep('mire', lambda c: out.replace('@fg', c['fg']), css)


def curve(key, each=24, closed=False):  # Catmull-Rom through the knots
    n = len(key); at = (lambda i: key[i % n]) if closed else (lambda i: key[clamp(i, 0, n - 1)]); path = []
    for i in range(n if closed else n - 1):
        p0, p1, p2, p3 = at(i - 1), at(i), at(i + 1), at(i + 2)
        for q in range(each):
            t = q / each; path.append(tuple(.5 * (2 * p1[k] + (p2[k] - p0[k]) * t + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t * t + (3 * p1[k] - p0[k] - 3 * p2[k] + p3[k]) * t ** 3) for k in (0, 1)))
    return path


def filled(shape, step):
    """The cells of a grid inside a closed shape -> {(column, row): is it on the edge}."""
    im = Image.new('1', (W, TALL)); ImageDraw.Draw(im).polygon(shape, fill=1)
    cells = {(i, j) for i in range(int(W / step)) for j in range(int(TALL / step)) if im.getpixel((int((i + .5) * step), int((j + .5) * step)))}
    return {(i, j): not {(i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)} <= cells for i, j in cells}


def rossignol():  # a nightingale and a picklock, the same word in French: it sings, perched on the tool
    step = 5.2
    dot = lambda i, j, l: ((i + .5) * step, (j + .5) * step, step * (.13 + .25 * l), .16 + .84 * l)
    back = [(262, 40), (246, 28), (224, 30), (206, 50), (176, 82), (136, 120), (66, 168), (74, 184), (140, 168), (188, 168), (228, 150), (252, 116), (258, 84), (264, 62)]
    wing = curve([(222, 84), (190, 90), (156, 122), (116, 158), (166, 150), (206, 128), (222, 84)])
    def bird(gap):
        body = filled(curve(back, closed=True), step); inside = filled(wing, step); pts = []
        for beak in ([(258, 40), (296, 46 - gap), (260, 52)], [(258, 50), (290, 52 + gap), (258, 60)]): body.update({k: True for k in filled(beak, step) if k not in body})
        for (i, j), edge in body.items():
            eye = max(abs(i - 47), abs(j - 8))  # a bright point in a dark ring
            if eye == 1 and not edge: continue
            l = 1 if eye == 0 else .95 if edge else .75 if inside.get((i, j)) else .42 if (i, j) in inside else .14
            pts.append(dot(i, j, l))
        return points(pts)
    css, body = film([bird(0), bird(7)], [(0, 0), (1.2, 1), (2.2, 0), (2.5, 1), (3.9, 0)], 6, 1)
    pick = [(x, 212, 1.9, 1) for x in span(138, 344, 5.2)] + [(344 + 13 * math.sin(a), 199 + 13 * math.cos(a), 1.9, 1) for a in span(.3, 1.9, .38)]
    pick += [(x, y, 1.9, 1 if y in (203, 221) or x < 45 else .4) for y in (203, 207.5, 212, 216.5, 221) for x in span(40, 138, 5.2)]
    legs = [(x + (y - 166) * .12, y, 1.5, .9) for x in (188, 208) for y in span(170, 209, 5.2)]
    song = ''
    for k in range(3):
        r = 26 + k * 21; arc = [(292 + r * math.cos(a), 49 + r * math.sin(a), 1.5, .95 - k * .22) for a in span(-.62, .63, 5.4 / r)]
        song += f'<g class="s" style="animation-delay:{k * .16:.2f}s">{points(arc)}</g>'
    css += '@keyframes s{0%,20%{opacity:0}23%,34%{opacity:1}39%,42%{opacity:0}45%,62%{opacity:1}68%,100%{opacity:0}}.s{animation:s 6s linear infinite both}'
    keep('rossignol', body + points(pick + legs) + song, css)


def cairn():  # the stones that mark the way: they settle one by one, then the path climbs to root
    step, out = 5.6, ''
    css = ('@keyframes p{0%{opacity:0;transform:translateY(-26px)}4%,88%{opacity:1;transform:none}93%,100%{opacity:0;transform:none}}.p{animation:p 14s ease-in infinite both}'
           '@keyframes g{0%{opacity:0}2%,52%{opacity:1}55%,100%{opacity:0}}.g{animation:g 14s linear infinite both}')
    # slabs of slate, from the ground up: the left corner, the top edge, the right corner, then the underside
    slabs = [([(98, 207), (112, 201), (210, 199), (312, 203), (320, 209)], [(314, 225), (210, 224), (102, 225)]),
             ([(126, 187), (140, 182), (262, 177), (306, 180), (310, 185)], [(303, 199), (200, 197), (131, 199)]),
             ([(110, 159), (126, 152), (204, 148), (260, 152), (267, 158)], [(258, 177), (190, 179), (117, 181)]),
             ([(150, 139), (166, 133), (240, 128), (290, 131), (294, 136)], [(284, 147), (210, 147), (154, 150)]),
             ([(156, 111), (174, 104), (230, 101), (251, 107)], [(246, 127), (204, 130), (163, 132)]),
             ([(170, 95), (184, 90), (246, 86), (264, 91)], [(252, 100), (210, 101), (175, 104)]),
             ([(190, 74), (206, 62), (230, 66), (238, 73)], [(231, 86), (196, 88)])]
    def line(knots, gap, r, light):
        for (x, y), (u, v) in zip(knots, knots[1:]):
            n = max(1, round(math.dist((x, y), (u, v)) / gap))
            for q in range(n + 1): yield x + (u - x) * q / n, y + (v - y) * q / n, r, light
    def height(knots, x):  # of a broken line, at x
        for (a, b), (u, v) in zip(knots, knots[1:]):
            if a <= x <= u: return b + (v - b) * (x - a) / (u - a)
    R = random.Random(3)
    for n, (top, under) in enumerate(slabs):
        left, right = top[0], top[-1]; low = [left] + under[::-1] + [right]
        ridge = [left] + [(x, left[1] + (right[1] - left[1]) * (x - left[0]) / (right[0] - left[0]) + R.uniform(.5, 3)) for x in span(left[0] + 22, right[0] - 14, 27)] + [right]
        pts = [*line(top, 4.2, 1.5, 1), *line(low, 4.2, 1.5, .85), *line(ridge, 4.2, 1.1, .7)]
        for j, y in enumerate(span(top[0][1] - 14, left[1] + 6, 3.4)):  # the face that catches the light
            for x in span(left[0] + 4 + j % 2 * 2, right[0] - 3, 4.2):
                if height(top, x) + 2.6 < y < height(ridge, x) - 2: pts.append((x, y, .95, .55))
        for k in (.3, .55, .8):  # the layers of the slate, broken here and there
            x = left[0] + 6
            while x < right[0] - 6:
                end = x + R.uniform(14, 52)
                for q in span(x, min(end, right[0] - 6), 3.4):
                    a, b = height(ridge, q), height(low, q)
                    if b - a > 6: pts.append((q, a + (b - a) * k, .8, .4))
                x = end + R.uniform(6, 16)
        shape = 'M' + 'L'.join(f'{x} {y}' for x, y in top + under) + 'Z'
        out += f'<g class="p" style="animation-delay:{n * .25:.2f}s"><path d="{shape}" fill="@bg" stroke="none"/>{points(pts)}</g>'
    out += points([(x, 226, .9, .4) for x in span(24, 394, 5.6)])
    way = curve([(62, 226), (132, 190), (244, 166), (180, 118), (214, 43)], 60); stem = [way[0]]
    for p in way:
        if math.dist(p, stem[-1]) > 7: stem.append(p)
    near = lambda x, y: min(range(len(stem)), key=lambda i: math.dist(stem[i], (x, y)))
    marks = [(0, *way[0], 'you'), (near(244, 166), 244, 166, ''), (near(180, 118), 180, 118, ''), (len(stem), 214, 43, 'root')]
    def grown(i, body): return f'<g class="g" style="animation-delay:{2.2 + i / len(stem) * 2.4:.2f}s">{body}</g>'
    def dr(c):
        t = out.replace('@bg', c['bg'])
        for i in range(0, len(stem), 2):
            t += grown(i, ''.join(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="{c["bg"]}" stroke="none"/>' for x, y in stem[i:i + 2]) + points([(x, y, 2.1, 1) for x, y in stem[i:i + 2]]))
        for i, x, y, name in marks:
            t += grown(i, f'<circle cx="{x}" cy="{y}" r="9.5" fill="{c["bg"]}" stroke-width="1.8"/><circle cx="{x}" cy="{y}" r="4.2" fill="{c["fg"]}" stroke="none"/>'
                       + (label(name, x + (18 if name == 'root' else -16), y + (2 if name == 'root' else -19), c['fg'], 'start' if name == 'root' else 'middle') if name else ''))
        return t
    keep('cairn', dr, css)


# ---------- the whole picture ----------

font = TTFont(HERE / 'fonts' / 'host-grotesk-latin-wght-normal.woff2'); font.flavor = None
font = instantiateVariableFont(font, {'wght': 600}); SEMI = io.BytesIO(); font.save(SEMI)


def dotted(text, size, pitch, cx, cy):
    """A text as a grid of points."""
    font = ImageFont.truetype(io.BytesIO(SEMI.getvalue()), size * 4); l, t, r, b = font.getbbox(text)
    im = Image.new('L', (r - l + 8, b - t + 8)); ImageDraw.Draw(im).text((4 - l, 4 - t), text, fill=255, font=font)
    w, h = im.width / 4, im.height / 4; im = im.resize((round(w / pitch), round(h / pitch)), Image.BOX)
    return [(cx - w / 2 + i * pitch, cy - h / 2 + j * pitch) for j in range(im.height) for i in range(im.width) if im.getpixel((i, j)) > 110]


def own(tag, body, css):
    """Gives a drawing its own class and animation names, so that several can share one picture."""
    css = re.sub(r'(@keyframes |animation:|animation-name:)([a-z]\w*)', rf'\g<1>{tag}\2', css)
    css = re.sub(r'\.([a-z]\w*)(?=[{ ,])', rf'.{tag}\1', css)
    return re.sub(r'class="([^"]*)"', lambda m: 'class="' + ' '.join(tag + k for k in m[1].split()) + '"', body), css


def opening(w, h, size, pitch):
    """The lock opens, one goes through it, and the words appear among the stars. Played once."""
    cx, cy, unit = w / 2, h / 2, 92; ox, oy = cx - 40, cy - 105; css, piece = lock(ox, oy, unit)
    k = unit * 10 / (10 - math.cos(.12) * math.cos(.42) * HALF); x, y = ox + math.sin(.42) * HALF * k, oy + math.sin(.12) * math.cos(.42) * HALF * k
    to = f'translate({cx - x:.0f}px,{cy - y:.0f}px) scale(16)'
    css += (f'.dive{{transform-origin:{x:.0f}px {y:.0f}px;animation:dive 9s infinite}}.dive path,.star path{{vector-effect:non-scaling-stroke}}'
            f'@keyframes dive{{0%,37%{{transform:none;opacity:1;animation-timing-function:cubic-bezier(.7,0,.9,.4)}}48%{{transform:{to};opacity:.9}}49%,100%{{transform:{to};opacity:0}}}}'
            f'.star{{transform-origin:{cx}px {cy}px;opacity:0;animation:star 9s infinite}}@keyframes star{{0%,40%{{transform:scale(.05);opacity:0;animation-timing-function:cubic-bezier(.5,0,.8,.5)}}46%{{opacity:.9}}60%,100%{{transform:scale(5);opacity:0}}}}'
            '.in{opacity:0;animation:in 9s infinite}@keyframes in{0%,49%{opacity:0}51%,66%{opacity:1}69%,100%{opacity:0}}')
    R = random.Random(4); body = ''
    for g in range(6):
        far = [(R.random() * TAU, 20 + R.random() * 330) for _ in range(70)]
        body += f'<g class="star" style="animation-delay:{g * .13:.2f}s">{points([(cx + math.cos(a) * r, cy + math.sin(a) * r * .7, .9, .9) for a, r in far])}</g>'
    word = defaultdict(list)
    for p in dotted(OPENED, size, pitch, cx, cy): word[R.randrange(12)].append((*p, pitch * .36, 1))
    body += ''.join(f'<g class="in" style="animation-delay:{i * .03:.2f}s">{points(p)}</g>' for i, p in word.items())
    return own('q', body + f'<g class="dive">{piece}</g>', css.replace('infinite', '1 both'))


def scene(name, w, h, place, titles, scale, say, small, words):
    """place(row, rank): the middle and the top of a tool. titles: where the names of the two rows are written."""
    cut = 6.3; first, css = opening(w, h, *words)
    css += (f'.first{{visibility:hidden;animation:first {cut}s step-end 1 both}}@keyframes first{{0%{{visibility:visible}}100%{{visibility:hidden}}}}'
            '.cell{animation:cell .5s ease-out both}@keyframes cell{from{opacity:0}}')
    for key, (_, style) in ART.items(): css += own(f'{key}_', '', style)[1]
    def draw(c):
        t = f'<g class="first">{ink(c, first)}</g>'
        for r, (side, tools) in enumerate(TOOLS.items()):
            x, y, end = titles[r]; t += (f'<g class="cell" style="animation-delay:{cut + r * .45:.2f}s">{MONO.write(side, x, y + 4.5, small, c["low"])}'
                                         f'<path d="M{x + len(side) * small * .6 + 12:.0f} {y}H{end}" stroke="{c["low"]}" opacity=".35"/></g>')
            for q, (key, says, title, note) in enumerate(tools):
                x, y = place(r, q); ch = small * .6; left = x - (len(title) + (2 + len(note) if note else 0)) * ch / 2; foot = y + TALL * scale
                t += (f'<g class="cell" style="animation-delay:{cut + .1 + r * .45 + q * .13:.2f}s">'
                      + ink(c, f'<g transform="translate({x - W / 2 * scale:.1f} {y}) scale({scale})">{own(f"{key}_", ART[key][0](c), "")[0]}</g>')
                      + BOLD.write(says, x, foot + say * 1.52, say, c['fg'], -.02, 'middle') + MONO.write(title, left, foot + say * 1.52 + small * 1.75, small, c['mid' if note else 'fg'])
                      + (MONO.write(note, left + (len(title) + 2) * ch, foot + say * 1.52 + small * 1.75, small, c['low']) if note else '') + '</g>')
        return t
    alt = ' '.join(f'{side.capitalize()}: ' + ', '.join(f'{t[2]} “{t[1]}”' for t in tools) + '.' for side, tools in TOOLS.items())
    svg(name, w, h, 'A lock opens, then six tools. ' + alt, draw, css)


# ---------- the picture of the account: an eye, and its pupil is a keyhole ----------

def avatar():
    o, W2, H2, iris, step = 250, 184, 118, 96, 7.6
    lid = lambda x: H2 * max(0, 1 - (x / W2) ** 2) ** .9
    def hole(x, y): return math.hypot(x, y + 20) < 27 or (3.8 < y < 47.5 and abs(x) < 12.7 + (y - 3.8) * .236)
    def light(x, y):
        if abs(y) > lid(x) - 8 or hole(x / 1.35, (y - 5) / 1.2 + 5): return 0
        r = math.hypot(x, y)
        if r < iris - 4: return .45 + .55 * abs(math.sin(math.atan2(y, x) * 9))
        return 0 if r < iris + 10 else .1
    def along(path, gap, size):  # dots at even distances on a line
        left = 0
        for p, q in zip(path, path[1:]):
            d = math.dist(p, q)
            while left < d: yield o + p[0] + (q[0] - p[0]) * left / d, o + p[1] + (q[1] - p[1]) * left / d, size, 1; left += gap
            left -= d
    arc = lambda r, a, b, y=0: [(r * math.cos(a + (b - a) * i / 240), y + r * math.sin(a + (b - a) * i / 240)) for i in range(241)]
    pts = [*along(arc(199, 0, TAU), 3.7, 2.4), *along(arc(iris, 0, TAU), 5.5, 2.6)]
    for side in (-1, 1): pts += along([(x, side * lid(x)) for x in range(-W2, W2 + 1, 2)], 5.5, 3)
    neck = math.radians(62)
    pts += along(arc(27, math.pi - neck, TAU + neck, -20) + [(23, 47.5), (-23, 47.5), (-12.7, 3.8)], 5, 2.4)
    for i in range(-25, 26):
        for j in range(-25, 26):
            l = light(i * step, j * step)
            if l: pts.append((o + i * step, o + j * step, step * (.13 + .3 * l), .2 + .8 * l))
    (HERE / 'avatar.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 500 500" width="500" height="500"><rect width="500" height="500"/>'
                                     + ink(THEMES['dark'], points(pts)) + '</svg>\n')


if __name__ == '__main__':
    OUT.mkdir(exist_ok=True)
    for side in TOOLS.values():
        for tool in side: globals()[tool[0]]()
    scene('profile', 906, 526, lambda r, q: (167 + q * 286, 44 + r * 270), [(24, 23, 882), (24, 293, 882)], .6, 20.5, 13, (118, 6.4))
    # on a phone: two columns, the attack on the left, the defence on the right
    scene('profile-phone', 420, 596, lambda r, q: (107 + r * 206, 40 + q * 186), [(14, 20, 200), (220, 20, 406)], .45, 14, 11, (78, 4.6))
    avatar()
    print(*(f'{p.stat().st_size // 1024:4d} KB  {p.name}' for p in sorted(OUT.glob('*.svg'))), sep='\n')
