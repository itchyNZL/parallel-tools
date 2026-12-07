"""Shaded 3D Pile icons in the style of Vectorworks' own 3D tool icons (Slab, Extruded
Rectangle): top / lit side / shadow side greys; light theme with a 1 px #2e2e2e outline and
0.5 inner edges, dark theme with #575757 inner edges only. Footing, post, and a greyed bearer."""
import sys, os

# python dev/pile_icon_gen.py "Plug-ins/Parallel Tools/Icons"
OUT = sys.argv[1]
AX = (0.94, -0.33)      # +x: right and up
AY = (-0.90, -0.40)     # +y: left and up
ZS = 1.0                # +z: up

THEMES = {
    'light': dict(top='#dbdbdb', left='#e7e7e7', right='#b5b5b5', outline='#2e2e2e', ow=1.0,
                  edge='#2e2e2e', ew=0.5, eop=1.0),
    'dark': dict(top='#e3e3e3', left='#f5f5f5', right='#c2c2c2', outline=None, ow=0,
                 edge='#575757', ew=0.5, eop=0.6),
}

# boxes: (x0, y0, z0, dx, dy, dz, greyed); drawn in this order (back to front)
F = 10.0                     # footing plan size
P = 3.4                      # post size
H = 6.4                      # post height
BOXES = [
    (0, 0, 0, F, F, 2.6, False),                                   # footing
    ((F - P) / 2, (F - P) / 2, 2.6, P, P, H, False),               # post
    (-3.5, (F - 2.8) / 2, 2.6 + H, F + 7.0, 2.8, 2.4, True),       # bearer (greyed)
]


def proj(x, y, z):
    return (x * AX[0] + y * AY[0], x * AX[1] + y * AY[1] - z * ZS)


def faces(b):
    x0, y0, z0, dx, dy, dz, _g = b
    x1, y1, z1 = x0 + dx, y0 + dy, z0 + dz
    top = [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    right = [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)]     # y = y0 face
    left = [(x0, y0, z0), (x0, y1, z0), (x0, y1, z1), (x0, y0, z1)]      # x = x0 face
    hexa = [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1), (x0, y1, z0)]
    inner = [((x0, y0, z1), (x1, y0, z1)), ((x0, y0, z1), (x0, y1, z1)), ((x0, y0, z1), (x0, y0, z0))]
    return top, left, right, hexa, inner


# fit everything into 26 x 20 with a margin
pts = [proj(*p) for b in BOXES for f in faces(b)[:3] for p in f]
minx = min(p[0] for p in pts); maxx = max(p[0] for p in pts)
miny = min(p[1] for p in pts); maxy = max(p[1] for p in pts)
s = min(24.0 / (maxx - minx), 18.0 / (maxy - miny))
ox = (26 - (maxx - minx) * s) / 2 - minx * s
oy = (20 - (maxy - miny) * s) / 2 - miny * s


def scr(p):
    u, v = proj(*p)
    return (round(u * s + ox, 2), round(v * s + oy, 2))


def poly(points, **attrs):
    a = ' '.join('%s="%s"' % (k.replace('_', '-'), v) for k, v in attrs.items())
    return '<polygon points="%s" %s/>' % (' '.join('%g,%g' % scr(p) for p in points), a)


def line(a, b, **attrs):
    (x1, y1), (x2, y2) = scr(a), scr(b)
    at = ' '.join('%s="%s"' % (k.replace('_', '-'), v) for k, v in attrs.items())
    return '<line x1="%g" y1="%g" x2="%g" y2="%g" %s/>' % (x1, y1, x2, y2, at)


for theme, t in THEMES.items():
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<svg xmlns="http://www.w3.org/2000/svg" width="26" height="20" viewBox="0 0 26 20">']
    for b in BOXES:
        top, left, right, hexa, inner = faces(b)
        g = []
        g.append(poly(top, fill=t['top']))
        g.append(poly(left, fill=t['left']))
        g.append(poly(right, fill=t['right']))
        for a, c in inner:
            g.append(line(a, c, fill='none', stroke=t['edge'], stroke_width=t['ew'],
                          stroke_linecap='round', opacity=t['eop']))
        if t['outline']:
            g.append(poly(hexa, fill='none', stroke=t['outline'], stroke_width=t['ow'],
                          stroke_linejoin='round'))
        elif b is not BOXES[0]:
            g.append(poly(hexa, fill='none', stroke=t['edge'], stroke_width=t['ew'],
                          stroke_linejoin='round', opacity=t['eop']))
        op = ' opacity="0.4"' if b[6] else ''
        out.append('<g%s>%s</g>' % (op, ''.join(g)))
    out.append('</svg>')
    name = 'pile_icon.svg' if theme == 'light' else 'pile_icon_dark.svg'
    with open(os.path.join(OUT, name), 'w', encoding='utf-8') as f:
        f.write('\n'.join(out) + '\n')
    print('wrote', name, 'scale', round(s, 3))
