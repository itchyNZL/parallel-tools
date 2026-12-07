"""Tool icons for Parallel Tools, light and dark (26 x 20 SVG), in the style of
Vectorworks' own tool icons. Shaded 3D (Truss, HTB): a 2D outline extruded back,
top / lit / shadow greys, light theme with a 1 px #2e2e2e outline and 0.5 inner edges,
dark theme with #575757 inner edges. Pile has its own script (pile_icon_gen.py).

    python dev/icon_gen.py "Plug-ins/Parallel Tools/Icons" [truss] [htb] [comment] ...
"""
import math
import os
import sys

DEPTH = (0.62, -0.48)        # screen offset per unit of depth: back and to the right

THEMES = {
    'light': dict(front='#e7e7e7', top='#dbdbdb', side='#b5b5b5', outline='#2e2e2e',
                  edge='#2e2e2e', eop=1.0, ink='#2e2e2e', paper='#e7e7e7'),
    'dark': dict(front='#f5f5f5', top='#e3e3e3', side='#c2c2c2', outline=None,
                 edge='#575757', eop=0.6, ink='#f5f5f5', paper='#f5f5f5'),
}


def _fmt(pts):
    return ' '.join('%g,%g' % (round(x, 2), round(y, 2)) for x, y in pts)


class Prisms:
    """2D polygons in the front plane (x right, z up), each extruded back by depth."""

    def __init__(self):
        self.items = []          # (polygon [(x, z)], depth, extras)

    def add(self, poly, depth, extras=()):
        self.items.append((poly, depth, extras))

    def svg(self, theme, margin=1.0):
        t = THEMES[theme]
        # screen points before fitting: (x, -z), back face offset by DEPTH * depth
        allpts = []
        for poly, d, _e in self.items:
            for x, z in poly:
                allpts.append((x, -z))
                allpts.append((x + DEPTH[0] * d, -z + DEPTH[1] * d))
        minx = min(p[0] for p in allpts); maxx = max(p[0] for p in allpts)
        miny = min(p[1] for p in allpts); maxy = max(p[1] for p in allpts)
        s = min((26 - 2 * margin) / (maxx - minx), (20 - 2 * margin) / (maxy - miny))
        ox = (26 - (maxx - minx) * s) / 2 - minx * s
        oy = (20 - (maxy - miny) * s) / 2 - miny * s

        def scr(x, z, d=0.0):
            return ((x + DEPTH[0] * d) * s + ox, (-z + DEPTH[1] * d) * s + oy)

        out = []
        for poly, d, extras in self.items:
            front = [scr(x, z) for x, z in poly]
            # orientation of the front polygon on screen
            area = sum(front[i][0] * front[(i + 1) % len(front)][1] -
                       front[(i + 1) % len(front)][0] * front[i][1] for i in range(len(front)))
            sign = 1 if area > 0 else -1
            off = (DEPTH[0] * d * s, DEPTH[1] * d * s)
            faces = []
            for i in range(len(poly)):
                a, b = front[i], front[(i + 1) % len(front)]
                ex, ey = b[0] - a[0], b[1] - a[1]
                n = (ey * sign, -ex * sign)        # outward normal on screen
                if n[0] * off[0] + n[1] * off[1] <= 1e-9:
                    continue
                quad = [a, b, (b[0] + off[0], b[1] + off[1]), (a[0] + off[0], a[1] + off[1])]
                # faces turned up (screen normal pointing up) are tops
                faces.append((quad, t['top'] if n[1] < 0 and abs(n[1]) >= abs(n[0]) * 0.35 else t['side']))
            g = []
            if t['outline']:
                for quad, _c in faces:
                    g.append('<polygon points="%s" fill="none" stroke="%s" stroke-width="2" '
                             'stroke-linejoin="round"/>' % (_fmt(quad), t['outline']))
                g.append('<polygon points="%s" fill="none" stroke="%s" stroke-width="2" '
                         'stroke-linejoin="round"/>' % (_fmt(front), t['outline']))
            for quad, c in faces:
                g.append('<polygon points="%s" fill="%s"/>' % (_fmt(quad), c))
            g.append('<polygon points="%s" fill="%s"/>' % (_fmt(front), t['front']))
            for quad, _c in faces:
                g.append('<polygon points="%s" fill="none" stroke="%s" stroke-width="0.5" '
                         'stroke-linejoin="round" opacity="%s"/>' % (_fmt(quad), t['edge'], t['eop']))
            for kind, data in extras:
                if kind == 'dash':
                    (x1, z1), (x2, z2) = data
                    (a1, b1), (a2, b2) = scr(x1, z1), scr(x2, z2)
                    g.append('<line x1="%g" y1="%g" x2="%g" y2="%g" stroke="%s" stroke-width="0.6" '
                             'stroke-dasharray="1.2 1" opacity="%s"/>'
                             % (round(a1, 2), round(b1, 2), round(a2, 2), round(b2, 2),
                                t['edge'] if theme == 'dark' else t['outline'], t['eop']))
                elif kind == 'line':
                    (x1, z1, d1), (x2, z2, d2) = data
                    (a1, b1), (a2, b2) = scr(x1, z1, d1), scr(x2, z2, d2)
                    g.insert(0, '<line x1="%g" y1="%g" x2="%g" y2="%g" stroke="%s" stroke-width="1" '
                             'stroke-linecap="round"/>' % (round(a1, 2), round(b1, 2), round(a2, 2),
                                                            round(b2, 2), t['ink']))
                elif kind == 'dot':
                    x, z, r = data[:3]
                    cx, cy = scr(x, z, data[3] if len(data) > 3 else 0.0)
                    g.append('<circle cx="%g" cy="%g" r="%g" fill="%s"/>'
                             % (round(cx, 2), round(cy, 2), r, t['ink']))
            out.append('<g>%s</g>' % ''.join(g))
        return out


def band(p, q, w):
    """A member of width w centred on p-q."""
    dx, dz = q[0] - p[0], q[1] - p[1]
    L = math.hypot(dx, dz)
    nx, nz = -dz / L * w / 2, dx / L * w / 2
    return [(p[0] + nx, p[1] + nz), (q[0] + nx, q[1] + nz), (q[0] - nx, q[1] - nz), (p[0] - nx, p[1] - nz)]


def truss():
    """A half (mono) truss: bottom chord, a vertical at the high end, the top chord, and a
    vertical and a diagonal web, each web cut where it meets a chord so nothing overlaps."""
    P = Prisms()
    span, rise, w, d = 20.0, 11.0, 1.6, 1.8
    a = math.atan2(rise, span)
    hv = w / math.cos(a)                      # top chord depth measured plumb

    def under_top(x):                         # underside of the top chord at x
        return x * math.tan(a) - hv

    P.add([(0, 0), (span, 0), (span, -w), (0, -w)], d)                     # bottom chord
    xm = span * 0.5                                                        # mid vertical
    P.add([(xm - w / 2, 0), (xm + w / 2, 0), (xm + w / 2, under_top(xm + w / 2)),
           (xm - w / 2, under_top(xm - w / 2))], d)
    # diagonal from the foot of the mid vertical up to the end vertical's inner face
    xe = span - w
    x0 = xm + w / 2
    ze = under_top(xe) - 0.4
    th = math.atan2(ze, xe - x0)
    wd = w / math.sin(th)                     # its width along the bottom chord
    hd = w / math.cos(th)                     # its depth up the end vertical
    P.add([(x0, 0), (x0 + wd, 0), (xe, ze - hd), (xe, ze)], d)
    P.add([(xe, 0), (span, 0), (span, rise), (xe, under_top(xe) + hv - 0.0001 + 0 * hv)], d)  # end vertical
    P.add([(-1.4, -1.4 * math.tan(a)), (span, rise), (span, rise - hv),
           (-1.4, -1.4 * math.tan(a) - hv)], d)                           # top chord, with a tail
    return P


def htb(theme):
    """One boundary running across the icon, a peg at each end: the height at the boundary
    straight up from it (a plane facing you), then the recession plane sloping back from its
    top edge at 45 degrees, with no top. Planes, not a solid."""
    t = THEMES[theme]
    W, h, L = 18.0, 6.0, 8.0               # boundary length, height at boundary, plane run back
    quads = [
        ([(0, 0, 0), (W, 0, 0), (W, h, 0), (0, h, 0)], t['front']),           # height at boundary
        ([(0, h, 0), (W, h, 0), (W, h + L, L), (0, h + L, L)], t['top']),     # recession plane
    ]
    pts = [(x + DEPTH[0] * d, -z + DEPTH[1] * d) for q, _c in quads for x, z, d in q]
    minx = min(p[0] for p in pts); maxx = max(p[0] for p in pts)
    miny = min(p[1] for p in pts); maxy = max(p[1] for p in pts)
    s = min(23.0 / (maxx - minx), 16.5 / (maxy - miny))
    ox = (26 - (maxx - minx) * s) / 2 - minx * s
    oy = (20 - (maxy - miny) * s) / 2 - miny * s - 0.6

    def scr(x, z, d=0.0):
        return ((x + DEPTH[0] * d) * s + ox, (-z + DEPTH[1] * d) * s + oy)

    face = [scr(*p) for p in quads[0][0]]
    out = [SVG_HEAD]
    if t['outline']:
        out.append('<polygon points="%s" fill="none" stroke="%s" stroke-width="2" stroke-linejoin="round"/>'
                   % (_fmt(face), t['outline']))
    # the plane fades out going back in strips (it has no top); no gradients, as
    # Vectorworks' own icons use plain fills only
    steps = (1.0, 0.7, 0.45, 0.2)
    for i, op in enumerate(steps):
        f0, f1 = i / len(steps), (i + 1) / len(steps)
        q = [scr(0, h + L * f0, L * f0), scr(W, h + L * f0, L * f0), scr(W, h + L * f1, L * f1), scr(0, h + L * f1, L * f1)]
        out.append('<polygon points="%s" fill="%s" opacity="%s"/>' % (_fmt(q), t['top'], op))
        for x in (0, W):
            (x1, y1), (x2, y2) = scr(x, h + L * f0, L * f0), scr(x, h + L * f1, L * f1)
            out.append('<line x1="%g" y1="%g" x2="%g" y2="%g" stroke="%s" stroke-width="%s" opacity="%s"/>'
                       % (round(x1, 2), round(y1, 2), round(x2, 2), round(y2, 2), t['ink'],
                          1 if t['outline'] else 0.6, round(op * (1 if t['outline'] else t['eop']), 2)))
    out.append('<polygon points="%s" fill="%s"/>' % (_fmt(face), t['front']))
    (x1, y1), (x2, y2) = scr(0, h), scr(W, h)
    out.append('<line x1="%g" y1="%g" x2="%g" y2="%g" stroke="%s" stroke-width="0.5" opacity="%s"/>'
               % (round(x1, 2), round(y1, 2), round(x2, 2), round(y2, 2), t['edge'], t['eop']))
    # the boundary on the ground, past each end, with its pegs
    (a1, b1), (a2, b2) = scr(-1.5, 0), scr(W + 1.5, 0)
    out.append('<line x1="%g" y1="%g" x2="%g" y2="%g" stroke="%s" stroke-width="1" stroke-linecap="round"/>'
               % (round(a1, 2), round(b1, 2), round(a2, 2), round(b2, 2), t['ink']))
    for x in (0, W):
        cx, cy = scr(x, 0)
        out.append('<circle cx="%g" cy="%g" r="1.5" fill="%s"/>' % (round(cx, 2), round(cy, 2), t['ink']))
    return out + ['</svg>']


SVG_HEAD = '<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" width="26" height="20" viewBox="0 0 26 20">'


def cloud(x, y, w, h, n_top, n_side):
    """A revision cloud outline: n_top scallops along the top and bottom, n_side up each side."""
    sx, sy = w / n_top, h / n_side
    d = 'M%g,%g ' % (x, y)
    d += ' '.join('a%g,%g 0 0 1 %g,0' % (sx / 2, sx / 2, sx) for _ in range(n_top))
    d += ' ' + ' '.join('a%g,%g 0 0 1 0,%g' % (sy / 2, sy / 2, sy) for _ in range(n_side))
    d += ' ' + ' '.join('a%g,%g 0 0 1 %g,0' % (sx / 2, sx / 2, -sx) for _ in range(n_top))
    d += ' ' + ' '.join('a%g,%g 0 0 1 0,%g' % (sy / 2, sy / 2, -sy) for _ in range(n_side))
    return d + ' Z'


def comment(theme):
    """A light revision cloud (thin line, no fill), a leader and a solid note, as
    Vectorworks' Callout: light theme a grey note with a dark border, dark theme a white
    note with the text lines cut out."""
    t = THEMES[theme]
    ink = t['ink']
    c = cloud(2.6, 12.2, 6.6, 4.6, 3, 2)
    out = [SVG_HEAD,
           '<path d="%s" fill="none" stroke="%s" stroke-width="0.6" stroke-linejoin="round"/>' % (c, ink),
           '<line x1="9.9" y1="12.0" x2="12.0" y2="10.2" stroke="%s" stroke-width="0.75" stroke-linecap="round"/>' % ink]
    if theme == 'light':
        out += ['<rect x="11.2" y="1.6" width="13.2" height="8.4" rx=".6" fill="#e7e7e7" stroke="#2e2e2e" stroke-width="1.2"/>',
                '<rect x="14.2" y="4.0" width="6.4" height="1" fill="#2e2e2e"/>',
                '<rect x="14.2" y="6.2" width="5.0" height="1" fill="#2e2e2e"/>']
    else:
        out += ['<path d="M11.8,1.6 h12 a.6,.6 0 0 1 .6,.6 v7.2 a.6,.6 0 0 1 -.6,.6 h-12 a.6,.6 0 0 1 -.6,-.6 v-7.2 '
                'a.6,.6 0 0 1 .6,-.6 Z M14.2,4.0 v1 h6.4 v-1 Z M14.2,6.2 v1 h5 v-1 Z" fill="#f5f5f5" fill-rule="evenodd"/>']
    return out + ['</svg>']


def revision(theme):
    """A light revision cloud, a leader and a solid revision triangle."""
    t = THEMES[theme]
    ink = t['ink']
    c = cloud(2.4, 10.6, 10.2, 7.2, 3, 2)
    out = [SVG_HEAD,
           '<path d="%s" fill="none" stroke="%s" stroke-width="0.6" stroke-linejoin="round"/>' % (c, ink),
           '<polyline points="13.0,9.6 15.4,6.0 17.0,6.0" fill="none" stroke="%s" stroke-width="0.75" '
           'stroke-linecap="round" stroke-linejoin="round"/>' % ink]
    if theme == 'light':
        out.append('<path d="M20.6,0.9 L25.2,9.0 L16.0,9.0 Z" fill="#e7e7e7" stroke="#2e2e2e" stroke-width="1.2" stroke-linejoin="round"/>')
    else:
        out.append('<path d="M20.6,0.9 L25.2,9.0 L16.0,9.0 Z" fill="#f5f5f5" stroke="#f5f5f5" stroke-width="1" stroke-linejoin="round"/>')
    return out + ['</svg>']


PLANT_GREEN = '#c6edc6'                     # Vectorworks' Plant and Landscape Area fill
PLANT_CLOUD = ('M4.79,10.11A2.23,2.23 0 0 1 9.05,8.82A2.32,2.32 0 0 1 12.51,5.77A2.3,2.3 0 0 1 16.47,3.43'
               'A2.3,2.3 0 0 1 21.02,2.88A2.16,2.16 0 0 1 24.65,5.19A2.14,2.14 0 0 1 23.38,9.25'
               'A2.27,2.27 0 0 1 18.91,10A2.3,2.3 0 0 1 15.22,12.71A2.31,2.31 0 0 1 11.61,15.57'
               'A2.3,2.3 0 0 1 7.28,17.08A2.28,2.28 0 0 1 2.77,16.57A2.15,2.15 0 0 1 1.27,12.55'
               'A2.15,2.15 0 0 1 4.79,10.11Z')


def planting(theme):
    """The hedge outline filled pale green as Vectorworks' Landscape Area, the plants as dots."""
    stroke = ' stroke="#2e2e2e" stroke-width="1" stroke-linejoin="round"' if theme == 'light' else ''
    out = [SVG_HEAD, '<path d="%s" fill="%s"%s/>' % (PLANT_CLOUD, PLANT_GREEN, stroke)]
    for cx, cy in ((7.5, 13.5), (13.5, 10.5), (18.5, 6.5)):
        out.append('<circle cx="%g" cy="%g" r="1" fill="#2e2e2e"/>' % (cx, cy))
    return out + ['</svg>']


ICONS = {
    'truss': lambda th: [SVG_HEAD] + truss().svg(th) + ['</svg>'],
    'htb': htb,
    'comment': comment,
    'revision': revision,
    'planting': planting,
}


def main():
    out_dir = sys.argv[1]
    names = sys.argv[2:] or list(ICONS)
    for name in names:
        for theme in ('light', 'dark'):
            fn = '%s_icon%s.svg' % (name, '' if theme == 'light' else '_dark')
            with open(os.path.join(out_dir, fn), 'w', encoding='utf-8', newline='\n') as f:
                f.write('\n'.join(ICONS[name](theme)) + '\n')
            print('wrote', fn)


if __name__ == '__main__':
    main()
