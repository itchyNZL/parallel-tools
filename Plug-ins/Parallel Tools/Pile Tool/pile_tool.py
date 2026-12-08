"""
Pile Tool for Vectorworks 2026 / 2027

Copyright (c) 2026 Ian Thrush
Licensed under the MIT License (see LICENSE.md).

A point object for one timber pile and its footing, after NZS 3604:2011 section 6,
BRANZ Bulletin 560:
- two heights, both above the layer elevation: Bearer (top of pile, what the bearer
  sits on; TopHeight in the record) and Ground (cleared ground level at the pile;
  GroundHeight). Everything else follows: footing bottom = ground less Footing Depth,
  footing top = bottom plus Footing Thickness, pile bottom = footing bottom plus 100
  (concrete under the pile), pile length = top less pile bottom. Driven and cantilever
  piles have no footing: the pile goes Driven Depth into the ground
- Pile Type Ordinary, Braced, Anchor, Driven or Cantilever sets the class, the label
  (blank Label: BP for braced, AP for anchor, none for the rest; anything typed wins),
  the footing thickness minimum, the height limits, the bracing units and the fixing capacity
- plan: the pile filled, the footing outline, the mark beside it, and CHECK beside a pile
  that breaks a rule (the State field says which). 3D: the pile and the footing
- checks: height above ground (150 min; the type's maximum), pile size, footing
  thickness, depth and size, driven depth and length. Braces come in 0.3.0
- classes (made if missing; {Phase} is Proposed or Existing, from the Classes setting:
  it picks class names only, Vectorworks' own phasing is separate): Framing-{Phase}-Pile Ordinary
  (ordinary, driven, cantilever), Framing-{Phase}-Pile Braced, Framing-{Phase}-Pile Anchor,
  Structural-{Phase}-Pile Footing, Notes-Foundations (mark), Notes-Foundations Checks
- sizes work in any file units (mm, m, inches): fixed sizes are held in mm and converted

The .vso holds a short loader stub; all logic lives here.
"""

import math
import os
import sys

import vs

VERSION = '0.12.0'
VERSION_DATE = '2026-12-08'
WEBSITE = 'github.com/itchyNZL/parallel-tools'
TOOL_FOLDER = 'Pile Tool'

DEBUG_LOG = False      # True writes tool_debug.log next to this file (testing)

# Every parameter the code reads or writes (the first draw in a session lists any missing)
REQUIRED = ('PileType', 'Classes', 'Shape', 'PileSize', 'Label', 'TopHeight', 'GroundHeight',
            'FootingShape', 'FootingSize', 'Buried', 'FootingThickness', 'FootingDepth', 'Soil',
            'DrivenDepth', 'AutoFor', 'ControlPoint01X', 'ControlPoint01Y',
            'PileLength', 'FootingInfo', 'BracingUnits', 'Fixing', 'State', 'Version',
            'Concrete', 'Brace', 'BraceTo', 'ControlPoint02X', 'ControlPoint02Y', 'BraceFlip',
            'BraceTarget', 'BraceTop', 'BraceSize', 'ClassSet')

# --------------------------------------------------------------------------
# Rules (mm). NZS 3604:2011 6.4 to 6.9, BRANZ Bulletin 560 table 1
# --------------------------------------------------------------------------

ORDINARY, BRACED, ANCHOR, DRIVEN, CANTILEVER = ('Ordinary', 'Braced', 'Anchor', 'Driven',
                                               'Cantilever')
PILE_TYPES = (ORDINARY, BRACED, ANCHOR, DRIVEN, CANTILEVER)
DRIVEN_TYPES = (DRIVEN, CANTILEVER)

CONCRETE_UNDER = 100.0          # 6.4.5.6: concrete under the bottom of the pile
FOOTING_MIN_THICK = {ORDINARY: 200.0, BRACED: 450.0, ANCHOR: 900.0}     # 6.4.5.4 (timber)
FOOTING_MIN_DEPTH = 200.0       # 6.4.5.3: bottom at least the thickness below CGL, and 200
# Office defaults (Ian, 0.6.1): footing bottom below CGL for a new pile, deeper than the
# 6.4.5.3 minimum for an ordinary pile, so its 200 footing is buried under backfill
FOOTING_DEFAULT_DEPTH = {ORDINARY: 450.0, BRACED: 450.0, ANCHOR: 900.0}
GROUND_ROUND_MM = 10.0          # Ground from Surface rounds to this


def footing_default_depth(ptype):
    return max(FOOTING_DEFAULT_DEPTH.get(ptype, 0.0), FOOTING_MIN_THICK.get(ptype, 0.0),
               FOOTING_MIN_DEPTH)
BRACED_FOOTING_MIN = {'Square': 350.0, 'Round': 400.0}                  # 6.4.5.5
PILE_MIN_SIZE = {'Square': 125.0, 'Round': 140.0}                       # 6.4.2 (d), (e)
# 6.4.1.1 (a): 150 above ground. (c) asks 300 to the pile top unless a DPC goes between
# pile and bearer; the office doesn't model or note the DPC, so 150 is the check
ABOVE_GROUND_MIN = 150.0
# Highest top above CGL: 6.4.1.1 (b); driven: BRANZ 560 figure 5
HEIGHT_MAX = {ORDINARY: 3000.0, BRACED: 3000.0, ANCHOR: 600.0, CANTILEVER: 1200.0}
DRIVEN_HEIGHT_MAX = {'Gravel': 2700.0, 'Other': 2400.0}
DRIVEN_MIN_DEPTH = {'Gravel': 900.0, 'Other': 1200.0}
DRIVEN_MAX_LENGTH = 3600.0      # 6.6.1
# 6.8.2: at least 3 x the lower brace bolt height above CGL; the bolt is at least 200 up
# (BRANZ 560 4.7.6), so a braced pile is at least 600 above ground
BRACED_HEIGHT_MIN = 600.0

AUTO_MARK = {BRACED: 'BP', ANCHOR: 'AP'}
BRACING_UNITS = {BRACED: '160 wind / 120 EQ (per braced pair)', ANCHOR: '160 wind / 120 EQ',
                 CANTILEVER: '70 wind / 30 EQ'}

# Classes: {Phase} is Proposed or Existing
PILE_CLASS = {ORDINARY: 'Framing-{Phase}-Pile Ordinary', DRIVEN: 'Framing-{Phase}-Pile Ordinary',
              CANTILEVER: 'Framing-{Phase}-Pile Ordinary', BRACED: 'Framing-{Phase}-Pile Braced',
              ANCHOR: 'Framing-{Phase}-Pile Anchor'}
FOOTING_CLASS = 'Structural-{Phase}-Pile Footing'
MARK_CLASS = 'Notes-Foundations'               # label, LOW / HIGH, brace arrow: these plot
CHECK_CLASS = 'Notes-Foundations Guides'        # CHECK and guide lines: tick Non Plot in this class
# Fill colour given to a pile class the tool makes (an existing class is left alone)
CLASS_FILL = {'Framing-Proposed-Pile Ordinary': (255, 128, 0),
              'Framing-Proposed-Pile Braced': (230, 0, 0),
              'Framing-Proposed-Pile Anchor': (160, 0, 200)}
EXISTING_FILL = (160, 160, 160)

MARK_POINTS = 8         # mark text size (LabelSize 0 or not there)
CHECK_POINTS = 6        # guide text size: CHECK, LOW / HIGH, the pile ID most (GuideSize 0)
# Text settings (0.9.0, Ian, as Revision and Comment): optional parameters, blank / 0 for the
# sizes above and the file's own font
TEXT_PARAMS = ('FontName', 'LabelSize', 'GuideSize')
# Optional parameters (0.9.0, 0.10.0): the tool works without them, and hides them in Object
# Info until they are added in the Plug-in Manager
OPTIONAL_PARAMS = TEXT_PARAMS + ('FootingFill',)
# The footing class is made with a concrete grey fill, so footings are solid in 3D; in plan
# the outline has no fill unless Fill Footing in Plan is ticked (one class, 0.10.0, Ian)
FOOTING_FILL = (200, 200, 200)
_text = {'font': '', 'mark': MARK_POINTS, 'guide': CHECK_POINTS}
LABEL_GAP_MM = 1.5      # gap from the footing to the mark, mm on the printed sheet
LABEL_X, LABEL_Y = 'ControlPoint01X', 'ControlPoint01Y'   # the label's control point (Label Point)


def pick(txt, choices, default):
    """A pop-up value as one of choices (matched on its start, any case)."""
    t = str(txt).strip().lower()
    for c in choices:
        if t and (t == c.lower() or c.lower().startswith(t) or t.startswith(c.lower())):
            return c
    return default


def pile_type(txt):
    return pick(txt, PILE_TYPES, ORDINARY)


def shape_of(txt):
    return pick(txt, ('Square', 'Round'), 'Square')


def phase_of(txt):
    return pick(txt, ('Proposed', 'Existing'), 'Proposed')


def soil_of(txt):
    return pick(txt, ('Gravel', 'Other'), 'Other')


def mark_for(ptype, typed):
    """The mark shown: what was typed, or BP / AP / none for the type."""
    t = str(typed).strip()
    return t if t else AUTO_MARK.get(ptype, '')


def class_name(template, phase):
    return template.replace('{Phase}', phase)


# The parts a user can put in other classes (Classes... in Object Info), with the office
# default for each. ClassSet holds the changes as part=class;part=class (blank: all default)
CLASS_PARTS = (
    ('pile_ordinary', 'Ordinary, driven and cantilever piles', PILE_CLASS[ORDINARY]),
    ('pile_braced', 'Braced piles', PILE_CLASS[BRACED]),
    ('pile_anchor', 'Anchor piles', PILE_CLASS[ANCHOR]),
    ('footing', 'Footings', FOOTING_CLASS),
    ('brace', 'Braces in 3D', 'Framing-{Phase}-Brace'),
    ('brace_plan', 'Braces in plan (dashed line)', 'Framing-{Phase}-Brace Plan'),
    ('notes', 'Label, LOW / HIGH, brace arrow', MARK_CLASS),
    ('guides', 'CHECK and guide lines (Non Plot)', CHECK_CLASS),
)
PILE_PART = {ORDINARY: 'pile_ordinary', DRIVEN: 'pile_ordinary', CANTILEVER: 'pile_ordinary',
             BRACED: 'pile_braced', ANCHOR: 'pile_anchor'}


def parse_class_set(txt):
    out = {}
    for item in str(txt or '').split(';'):
        if '=' in item:
            k, v = item.split('=', 1)
            if k.strip() and v.strip():
                out[k.strip()] = v.strip()
    return out


def format_class_set(d):
    keys = [k for k, _l, _t in CLASS_PARTS]
    return ';'.join('%s=%s' % (k, d[k]) for k in keys if d.get(k))


def part_class(classSet, key, phase):
    """The class for a part: the one chosen in Classes..., else the office default."""
    default = next(t for k, _l, t in CLASS_PARTS if k == key)
    return class_name(classSet.get(key) or default, phase)


def fixing_for(ptype):
    """The bearer to pile fixing capacity NZS 3604 asks of the type. Capacity only: the
    product, stainless and blocking are the designer's (Ian, 0.8.0)."""
    if ptype in (BRACED, ANCHOR):
        return '12 kN pile fixing'
    if ptype == CANTILEVER:
        return '6 kN pile fixing'
    return 'Ordinary pile fixing'


def fmt_mm(v):
    return '%g' % round(v)


class Pile:
    """One pile's numbers, all in mm (converted from file units on the way in)."""

    def __init__(self, ptype, shape, size, top, ground, fshape, fsize, fthick, fdepth,
                 soil, ddepth, buried=False):
        self.type = ptype
        self.shape = shape
        self.size = size
        self.top = top
        self.ground = ground
        self.driven = ptype in DRIVEN_TYPES
        self.soil = soil
        self.fshape = fshape
        self.fsize = fsize
        if self.driven:
            self.depth = ddepth if ddepth > 0 else DRIVEN_MIN_DEPTH[soil]
            self.depth_auto = abs(self.depth - DRIVEN_MIN_DEPTH[soil]) < 0.5
            self.buried = False
            self.thick = 0.0
            self.footing_bottom = self.footing_top = None
            self.bottom = ground - self.depth
        else:
            # The fields hold real numbers (autofill puts the minimums in); 0 is only a
            # fallback. Not buried: the concrete comes up to the ground, thickness = depth
            tmin = FOOTING_MIN_THICK[ptype]
            self.buried = buried
            if buried:
                self.thick = fthick if fthick > 0 else tmin
                self.depth = fdepth if fdepth > 0 else max(self.thick, FOOTING_MIN_DEPTH)
            else:
                self.depth = fdepth if fdepth > 0 else max(tmin, FOOTING_MIN_DEPTH)
                self.thick = self.depth
            self.thick_auto = abs(self.thick - tmin) < 0.5
            self.footing_bottom = ground - self.depth
            self.footing_top = self.footing_bottom + self.thick
            self.bottom = self.footing_bottom + CONCRETE_UNDER
        self.height = top - ground          # above CGL
        self.length = top - self.bottom

    def problems(self):
        """What breaks a rule, in words; empty when the pile passes."""
        out = []
        t = self.type
        if self.length <= 0:
            out.append('Bearer is not above the pile bottom')
            return out
        if self.height < ABOVE_GROUND_MIN:
            out.append('top %s above ground: %s min' % (fmt_mm(self.height),
                                                        fmt_mm(ABOVE_GROUND_MIN)))
        most = DRIVEN_HEIGHT_MAX[self.soil] if t == DRIVEN else HEIGHT_MAX[t]
        if self.height > most:
            what = {ANCHOR: 'an anchor pile', CANTILEVER: 'a cantilever pile',
                    DRIVEN: 'a driven pile in %s' % ('gravel' if self.soil == 'Gravel'
                                                   else 'this soil')}.get(t, 'a timber pile')
            out.append('%s above ground: %s max for %s' % (fmt_mm(self.height), fmt_mm(most),
                                                             what))
        if t == BRACED and self.height < BRACED_HEIGHT_MIN:
            out.append('%s above ground: a braced pile needs %s (3 x the lower brace bolt)'
                       % (fmt_mm(self.height), fmt_mm(BRACED_HEIGHT_MIN)))
        smallest = PILE_MIN_SIZE[self.shape]
        if self.size < smallest:
            out.append('%s pile under %s %s min' % (fmt_mm(self.size), fmt_mm(smallest),
                                                    'square' if self.shape == 'Square'
                                                    else 'diameter'))
        if self.driven:
            need = DRIVEN_MIN_DEPTH[self.soil]
            if self.depth < need:
                out.append('driven %s deep: %s min' % (fmt_mm(self.depth), fmt_mm(need)))
            if self.length > DRIVEN_MAX_LENGTH:
                out.append('driven pile %s long: %s max' % (fmt_mm(self.length),
                                                            fmt_mm(DRIVEN_MAX_LENGTH)))
        else:
            need = FOOTING_MIN_THICK[t]
            if self.thick < need:
                out.append('footing %s thick: %s min for %s piles' % (
                    fmt_mm(self.thick), fmt_mm(need), t.lower()))
            need = max(self.thick, FOOTING_MIN_DEPTH)
            if self.depth < need:
                out.append('footing %s deep: %s min (%s)' % (
                    fmt_mm(self.depth), fmt_mm(need),
                    'its thickness' if self.thick > FOOTING_MIN_DEPTH else '200 below ground'))
            site = getattr(self, 'site_min', 0.0)
            if site and self.depth < site - 0.5:
                out.append('footing %s deep: site minimum %s (Site Footing Depth)' % (
                    fmt_mm(self.depth), fmt_mm(site)))
            if self.thick <= CONCRETE_UNDER:
                out.append('footing %s thick: the pile needs %s of concrete under it' % (
                    fmt_mm(self.thick), fmt_mm(CONCRETE_UNDER)))
            if t in (BRACED, ANCHOR) and self.fsize < BRACED_FOOTING_MIN[self.fshape]:
                out.append('footing %s: %s min for %s piles' % (
                    fmt_mm(self.fsize), fmt_mm(BRACED_FOOTING_MIN[self.fshape]), t.lower()))
            if self.fsize <= self.size:
                out.append('footing no wider than the pile')
            if self.bottom >= self.ground:
                out.append('pile bottom not below ground: deepen the footing')
        return out

    def concrete_m3(self):
        """Footing concrete in cubic metres, less the pile standing in it (0 for driven)."""
        if self.driven or self.thick <= 0:
            return 0.0

        def area(shape, size):
            return size * size if shape == 'Square' else math.pi * size * size / 4.0
        embedded = max(0.0, min(self.footing_top, self.top) - self.bottom)
        vol = area(self.fshape, self.fsize) * self.thick - area(self.shape, self.size) * embedded
        return max(vol, 0.0) / 1e9

    def concrete_info(self):
        """A plain number (a Real field), so a worksheet can add it up."""
        return '%.3f' % self.concrete_m3()

    def footing_info(self):
        if self.driven:
            return 'none (driven %s deep%s)' % (fmt_mm(self.depth),
                                                 ', soil minimum' if self.depth_auto else '')
        size = '%s %s' % (fmt_mm(self.fsize), 'sq' if self.fshape == 'Square' else 'dia')
        if not self.buried:
            return '%s x %s deep%s' % (size, fmt_mm(self.depth),
                                       ' (min)' if self.thick_auto else '')
        return '%s x %s thick%s, %s deep' % (size, fmt_mm(self.thick),
                                            ' (min)' if self.thick_auto else '',
                                            fmt_mm(self.depth))


# --------------------------------------------------------------------------
# Reading the record
# --------------------------------------------------------------------------

def read_real(recName, objH, field):
    """A number or dimension field. ValidNumStr first: it reads a dimension as
    Vectorworks shows it (2500mm with unit marks on, 8'2" in a feet and inches file),
    which Str2Num alone does not."""
    txt = vs.GetRField(objH, recName, field)
    if txt is None or txt == '':
        return 0.0
    try:
        ok, v = vs.ValidNumStr(str(txt).strip())
        if ok:
            return v
    except Exception:
        pass
    return vs.Str2Num(txt)


def read_bool(recName, objH, field):
    txt = vs.GetRField(objH, recName, field)
    return str(txt).strip().lower() == 'true'


def read_str(recName, objH, field):
    txt = vs.GetRField(objH, recName, field)
    return '' if txt is None else str(txt)


def set_field(recName, objH, field, value):
    """Written only when it differs, so a draw doesn't mark the file changed for nothing."""
    try:
        if read_str(recName, objH, field) != value:
            vs.SetRField(objH, recName, field, value)
    except Exception as e:
        _log('set', field, repr(e))


def read_pile(recName, objH, mm):
    def dim(field):
        return read_real(recName, objH, field) / mm
    p = Pile(pile_type(read_str(recName, objH, 'PileType')),
             shape_of(read_str(recName, objH, 'Shape')),
             dim('PileSize'), dim('TopHeight'), dim('GroundHeight'),
             shape_of(read_str(recName, objH, 'FootingShape')),
             dim('FootingSize'), dim('FootingThickness'), dim('FootingDepth'),
             soil_of(read_str(recName, objH, 'Soil')), dim('DrivenDepth'),
             read_bool(recName, objH, 'Buried'))
    p.site_min = site_min_depth()
    return p


def _auto_key(ptype, soil, buried):
    return '%s|%s|%s' % (ptype, soil if ptype in DRIVEN_TYPES else '',
                         'B' if buried and ptype not in DRIVEN_TYPES else '')


def autofill(recName, objH, mm):
    """Put real numbers in the footing and driven fields instead of '0 = min'. A new
    pile gets its type's minimums. AutoFor (a hidden field) holds the type, soil and
    Footing Below Ground the values were filled for: when one changes, a value still at
    the old minimum (or under the new one) moves to the new minimum; a value typed
    deeper stays. Ticking Footing Below Ground drops the thickness to the minimum."""
    ptype = pile_type(read_str(recName, objH, 'PileType'))
    soil = soil_of(read_str(recName, objH, 'Soil'))
    buried = read_bool(recName, objH, 'Buried')
    site = 0.0 if ptype in DRIVEN_TYPES else site_min_depth()
    siteKey = '|%g' % site if site else ''
    key = _auto_key(ptype, soil, buried) + siteKey
    old = read_str(recName, objH, 'AutoFor')
    parts = (old.split('|') + ['', '', '', ''])[:4] if old else ['', '', '', '']
    try:
        osite = float(parts[3]) if parts[3] else 0.0
    except ValueError:
        osite = 0.0
    otype = pick(parts[0], PILE_TYPES, '') if parts[0] else ''
    changed = old != key

    def get(field):
        return read_real(recName, objH, field) / mm

    def put(field, value_mm):
        if abs(get(field) - value_mm) > 0.01:
            set_field(recName, objH, field, '%g' % (value_mm * mm))

    def refill(value, new_min, old_min):
        # A value typed under the minimum stays (the check flags it) until the type changes
        if value <= 0:
            return new_min
        if changed and (value < new_min - 0.01 or
                        (old_min is not None and abs(value - old_min) < 0.5)):
            return new_min
        return value

    if ptype in DRIVEN_TYPES:
        osoil = soil_of(parts[1]) if parts[1] else None
        old_min = DRIVEN_MIN_DEPTH[osoil] if (osoil and otype in DRIVEN_TYPES) else None
        put('DrivenDepth', refill(get('DrivenDepth'), DRIVEN_MIN_DEPTH[soil], old_min))
    else:
        tmin = FOOTING_MIN_THICK[ptype]
        omin = FOOTING_MIN_THICK.get(otype)
        # The site depth (Site Footing Depth...) raises the default; lifted, a depth still
        # at the old site depth goes back to the type's default
        ddef = max(footing_default_depth(ptype), site)
        odef = (max(footing_default_depth(otype), osite) if otype in FOOTING_MIN_THICK
                else None)
        if otype != ptype:
            # New pile or a new type: Footing Below Ground follows the type's default
            # (ordinary 200 thick, 450 deep; braced 450 / 450; anchor 900 / 900)
            want = footing_default_depth(ptype) > tmin + 0.01
            if want != buried:
                set_field(recName, objH, 'Buried', 'True' if want else 'False')
                buried = want
                key = _auto_key(ptype, soil, buried) + siteKey
        depth = refill(get('FootingDepth'), ddef, odef)
        if buried:
            thick = get('FootingThickness')
            if changed and parts[2] != 'B' and otype == ptype and thick >= depth - 0.01:
                thick = tmin            # just ticked: thickness to the minimum
            thick = refill(thick, tmin, omin)
            put('FootingThickness', thick)
            put('FootingDepth', max(depth, thick))
        else:
            put('FootingDepth', depth)
            put('FootingThickness', depth)
    set_field(recName, objH, 'AutoFor', key)


def get_plugin_name(objName):
    # The plug-in's name is also its parameter record's name
    try:
        ok, pName, pRec = vs.GetPluginInfo()
        if ok:
            return pName
    except Exception:
        pass
    return objName


_checked = set()


def check_params(rec):
    """First draw of a session: say which parameters the plug-in lacks."""
    if rec in _checked:
        return
    _checked.add(rec)
    try:
        fmt = vs.GetObject(rec)
        names = {vs.GetFldName(fmt, i) for i in range(1, vs.NumFields(fmt) + 1)}
    except Exception:
        return
    missing = [n for n in REQUIRED if n not in names]
    if names and missing:
        def norm(s):
            return ''.join(str(s).lower().split())
        near = dict((norm(n), n) for n in names)
        lines = []
        for n in missing:
            if norm(n) in near:
                lines.append('%s (it is there as "%s": rename it, capitals and spaces exactly)'
                             % (n, near[norm(n)]))
            else:
                lines.append(n)
        vs.AlrtDialog('Pile Tool: add these parameters in the Plug-in Manager '
                      '(see README), then restart Vectorworks: ' + ', '.join(lines))


def object_z(objH):
    """The object's own Z above the layer elevation (0 if Vectorworks can't say): the
    heights are above the layer elevation, so the drawing is moved down by it."""
    try:
        r = vs.GetSymLoc3D(objH)
        if isinstance(r, (tuple, list)):
            pt = r[0] if isinstance(r[0], (tuple, list)) else r
            if len(pt) >= 3:
                return float(pt[2])
    except Exception:
        pass
    return 0.0


def absorb_z(recName, objH):
    """A 3D move (Move 3D, Z in Object Info, a 3D placing) moves the pile: its Z is added
    to Bearer and Ground and the object goes back to Z 0 (0.12.0, Ian: a pile placed below
    the ground couldn't be moved up; until then the drawing was moved down by the object's
    Z, so a 3D move did nothing). The fields are written only once the object is back at
    Z 0, so if Vectorworks refused the move the heights can't creep up at every redraw."""
    z = object_z(objH)
    if abs(z) < 1e-6:
        return
    try:
        vs.Move3DObj(objH, 0, 0, -z)
    except Exception as e:
        _log('absorb z move', repr(e))
        return
    if abs(object_z(objH)) > 1e-6:
        _log('absorb z: object still at', object_z(objH))
        return
    for field in ('TopHeight', 'GroundHeight'):
        set_field(recName, objH, field,
                  '%g' % round(read_real(recName, objH, field) + z, 6))


# --------------------------------------------------------------------------
# Drawing
# --------------------------------------------------------------------------

LINE_TYPE_RESOURCE = 96         # resource list type for line types


def _dash_line_style(kind='dash'):
    """A dashed (kind 'dash') or dotted ('dot') line type in this file, as a class line
    style value (negative resource index), or None to leave the class solid. As Revision
    Tool: a plain one (name has the kind but not the other), shortest name first."""
    other = 'dot' if kind == 'dash' else 'dash'
    try:
        list_id, n = vs.BuildResourceList(LINE_TYPE_RESOURCE, 0, '')
        names = [vs.GetNameFromResourceList(list_id, i) for i in range(1, n + 1)]
    except Exception as e:
        _log('line types', repr(e))
        return None
    found = sorted((x for x in names if x and kind in x.lower() and other not in x.lower()),
                   key=len)
    for name in found:
        index = vs.Name2Index(name)
        if index:
            return -index
    # None in the file (a blank drawing): bring in Vectorworks' own
    index = _import_line_type(DEFAULT_DOT if kind == 'dot' else DEFAULT_DASH)
    if not index and kind == 'dot':
        return _dash_line_style('dash')
    return -index if index else None


DEFAULT_DASH = 'ISO-02 Dashed'
DEFAULT_DOT = 'ISO-07 Dotted'
LINE_TYPES_FILE = os.path.join('Libraries', 'Attributes', 'Line Types', 'Line Types.vwx')


def _import_line_type(name):
    """Import a line type from the Vectorworks application's Line Types library; its
    resource index in this file, or 0."""
    folders = []
    try:
        folders.append(str(vs.GetFolderPath(1)))
    except Exception:
        pass
    folders.append(os.path.dirname(sys.executable or ''))
    for folder in folders:
        path = os.path.join(folder, LINE_TYPES_FILE)
        if not os.path.isfile(path):
            continue
        try:
            list_id, n = vs.BuildResourceListN(LINE_TYPE_RESOURCE, path)
            for i in range(1, n + 1):
                if vs.GetNameFromResourceList(list_id, i) == name:
                    vs.ImportResourceToCurrentFile(list_id, i)
                    return vs.Name2Index(name)
        except Exception as e:
            _log('line type import', path, repr(e))
    return 0


def ensure_class(name, fill=None, hollow=False, dashed=False):
    """Make the class if the file hasn't got it; a new pile class gets a solid fill in
    its colour, a hollow one (the footing) no fill. A class that already exists is left
    exactly as it is (Vectorworks matches class names in any case). A new class is set to
    Use at Creation, so whatever is drawn in it later takes the class's look too."""
    if not name or vs.Name2Index(name) != 0:
        return
    if not _new_class(name):
        return
    if not vs.Name2Index(name):
        return
    try:
        vs.SetClUseGraphic(name, True)
    except Exception as e:
        _log('class use at creation', repr(e))
    if dashed:
        # dashed=True: dashed; dashed='dot': dotted
        dash = _dash_line_style('dot' if dashed == 'dot' else 'dash')
        if dash is not None:
            try:
                vs.SetClLSN(name, dash)
            except Exception as e:
                _log('class dash', repr(e))
    if hollow:
        try:
            vs.SetClFPat(name, 0)
        except Exception as e:
            _log('class fill', repr(e))
    elif fill:
        # A solid fill shows the background colour (0.1.0 set the foreground: Vectorworks
        # test 2026-12-06 made the anchor class orange, not purple).
        try:
            vs.SetClFPat(name, 1)
        except Exception as e:
            _log('class fill', repr(e))
        rgb = tuple(c * 257 for c in fill)
        _set_class_colour('SetClFillBack', 'GetClFillBack', name, rgb)


# Every attribute a drawn part takes from its class (line style, weight, colours, fill,
# opacity): nothing is set on the part itself
BY_CLASS = ('SetLSByClass', 'SetLWByClass', 'SetPenColorByClass', 'SetFillColorByClass',
            'SetFPatByClass', 'SetOpacityByClass')


def finish(h, cls):
    """Into its class, with its look from the class."""
    if not h:
        return
    try:
        if cls:
            _set_class(h, cls)
        for fn in BY_CLASS:
            try:
                getattr(vs, fn)(h)
            except Exception:
                pass
    except Exception as e:
        _log('finish', repr(e))


def rect(x1, y1, x2, y2):
    try:
        vs.Rect((x1, y1), (x2, y2))
    except TypeError:
        vs.Rect(x1, y1, x2, y2)


def oval(x1, y1, x2, y2):
    try:
        vs.Oval((x1, y1), (x2, y2))
    except TypeError:
        vs.Oval(x1, y1, x2, y2)


def outline(shape, size):
    """A square or circle of size across, centred on the object."""
    r = size / 2.0
    if shape == 'Round':
        oval(-r, r, r, -r)
    else:
        rect(-r, r, r, -r)


def shape_2d(shape, size, cls):
    outline(shape, size)
    finish(vs.LNewObj(), cls)


def shape_3d(shape, size, z1, z2, cls):
    """An extrusion of the square or circle from z1 up to z2 (file units, from the
    object's own Z)."""
    if z2 <= z1:
        return
    vs.BeginXtrd(z1, z2)
    outline(shape, size)
    vs.EndXtrd()
    finish(vs.LNewObj(), cls)


def ground_ring(shape, size, z, cls):
    """A 3D outline of the pile at height z (file units, from the object's own Z):
    the ground line round the pile when the footing is buried."""
    r = size / 2.0
    if shape == 'Round':
        n = 32
        pts = [(r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n))
               for i in range(n)]
    else:
        pts = [(-r, -r), (r, -r), (r, r), (-r, r)]
    try:
        vs.BeginPoly3D()
        for x, y in pts + pts[:1]:
            vs.Add3DPt(x, y, z)
        vs.EndPoly3D()
        finish(vs.LNewObj(), cls)
    except Exception as e:
        _log('ground ring', repr(e))


def font_name(txt):
    """Font as a name. Only digits is no name (a FontName parameter made as a number gives
    0): blank, the file's own font (as Revision Tool)."""
    txt = (txt or '').strip()
    return '' if txt.isdigit() else txt


def _size(txt):
    """A point size as text: a number over 0, else 0."""
    try:
        v = float(str(txt or '').strip() or 0)
    except ValueError:
        v = 0.0
    return v if v > 0 else 0.0


def text_settings(recName, objH, fs=None):
    """The pile's text: its own Font and sizes, else the file's (Settings...), else the file's
    font and 8 / 6 pt (0.11.0)."""
    fs = file_settings() if fs is None else fs
    return {'font': font_name(read_str(recName, objH, 'FontName')) or font_name(fs.get('FontName')),
            'mark': (_size(read_str(recName, objH, 'LabelSize')) or _size(fs.get('LabelSize'))
                     or MARK_POINTS),
            'guide': (_size(read_str(recName, objH, 'GuideSize')) or _size(fs.get('GuideSize'))
                      or CHECK_POINTS)}


def class_set(recName, objH, fs=None):
    """The pile's classes: the file's (Settings...), with the pile's own on top (0.11.0)."""
    fs = file_settings() if fs is None else fs
    out = parse_class_set(fs.get(FILE_CLASSES, ''))
    out.update(parse_class_set(read_str(recName, objH, 'ClassSet')))
    return out


def _text_font(h, font):
    """The font onto a text just made; blank leaves it in the file's own. Set on the text,
    not with TextFont, which changes the file's current font for everything after (0.10.0:
    one pile's Font turned every pile and the user's text to it). The ID is asked each
    time: it belongs to the file."""
    if not font or not h:
        return
    try:
        fid = vs.GetFontID(font)
        if isinstance(fid, int) and not isinstance(fid, bool) and fid >= 0:
            vs.SetTextFont(h, 0, vs.GetTextLength(h), fid)
    except Exception as e:
        _log('font', repr(font), repr(e))


def text(txt, x, y, points, cls, font=None):
    try:
        for fn, v in (('TextSize', points), ('TextJust', 1), ('TextVerticalAlign', 3)):
            try:
                getattr(vs, fn)(v)          # 1: left; 3: centred up and down
            except Exception:
                pass
        vs.TextOrigin(x, y)
        vs.CreateText(txt)
        _text_font(vs.LNewObj(), _text['font'] if font is None else font)
        finish(vs.LNewObj(), cls)
    except Exception as e:
        _log('text', repr(e))


def text_centred(txt, x, y, points, cls, font=None):
    try:
        for fn, v in (('TextSize', points), ('TextJust', 2), ('TextVerticalAlign', 3)):
            try:
                getattr(vs, fn)(v)          # 2: centred across
            except Exception:
                pass
        vs.TextOrigin(x, y)
        vs.CreateText(txt)
        _text_font(vs.LNewObj(), _text['font'] if font is None else font)
        finish(vs.LNewObj(), cls)
    except Exception as e:
        _log('text', repr(e))


def _object_name(h):
    try:
        return str(vs.GetName(h) or '').strip()
    except Exception:
        return ''


def draw_object():
    ok, objName, objH, _rec, _wall = vs.GetCustomObjectInfo()
    if not ok or not objH:
        return
    recName = get_plugin_name(objName)
    check_params(recName)
    ensure_style_map(objH)
    set_field(recName, objH, 'Version', '%s (%s)' % (VERSION, VERSION_DATE))

    mm = _mm()
    try:
        scale = vs.GetLScale(vs.GetLayer(objH))
    except Exception:
        scale = 1.0
    paper = mm * (scale if scale and scale > 0 else 1.0)    # file units per printed mm

    absorb_z(recName, objH)
    autofill(recName, objH, mm)
    fs = file_settings()
    _text.update(text_settings(recName, objH, fs))
    MP, GP = _text['mark'], _text['guide']
    p = read_pile(recName, objH, mm)
    phase = phase_of(read_str(recName, objH, 'Classes'))
    classSet = class_set(recName, objH, fs)
    pileClass = part_class(classSet, PILE_PART[p.type], phase)
    footClass = part_class(classSet, 'footing', phase)
    markClass = part_class(classSet, 'notes', phase)
    checkClass = part_class(classSet, 'guides', phase)
    ensure_class(pileClass, CLASS_FILL.get(pileClass, EXISTING_FILL))
    if not p.driven:
        ensure_class(footClass, FOOTING_FILL, dashed=True)
    ensure_class(markClass, hollow=True)

    # The object goes in its pile class when it has none, or is in another pile class
    # (its type or phase changed). A class chosen by hand stays.
    try:
        current = vs.GetClass(objH)
        # _prev_classes: the file's classes before Settings... changed them, so piles move
        ours = set(part_class(cs, k, ph) for cs in (classSet, {}, _prev_classes)
                   for k in set(PILE_PART.values()) for ph in ('Proposed', 'Existing'))
        if current != pileClass and (current in ('', 'None') or current in ours):
            _set_class(objH, pileClass)
    except Exception as e:
        _log('object class', repr(e))

    problems = p.problems()
    # Brace (braced piles): this pile's own, or one from another pile reaching its top
    myUuid = _uuid(objH)
    target, brace, braceProblems, oldTarget = None, None, [], read_link(recName, objH)[0]
    if p.type == BRACED:
        target, brace, braceProblems, oldTarget = update_brace(recName, objH, p, mm)
        if brace is None and any(not refused_top(recName, h)
                                 for h in braced_by(recName, objH, myUuid)):
            braceProblems = []          # braced from the other pile: its own handle unused
        problems += braceProblems
        if brace and brace.get('sizeNote'):
            problems.append(brace['sizeNote'])
        set_field(recName, objH, 'Brace', brace_text(brace, braceProblems) if (
            brace or braceProblems) else 'from the other pile')
    else:
        set_field(recName, objH, 'BraceTo', '')
        set_field(recName, objH, 'Brace', '')
    set_field(recName, objH, 'PileLength', fmt_mm(p.length) if p.length > 0 else '')
    set_field(recName, objH, 'FootingInfo', p.footing_info())
    set_field(recName, objH, 'Concrete', p.concrete_info())
    set_field(recName, objH, 'BracingUnits', BRACING_UNITS.get(p.type, 'none'))
    set_field(recName, objH, 'Fixing', fixing_for(p.type))
    set_field(recName, objH, 'State', 'OK' if not problems else '; '.join(problems))

    # Plan: footing outline, then the pile over it, the mark and CHECK beside
    if not p.driven:
        shape_2d(p.fshape, p.fsize * mm, footClass)
        # Settings...: ticked for the file fills every footing; a pile ticked fills its own
        if not (read_bool(recName, objH, 'FootingFill') or fs.get('FootingFill') == 'True'):
            try:
                vs.SetFPat(vs.LNewObj(), 0)     # no fill in plan (the 3D keeps the class's)
            except Exception as e:
                _log('footing plan fill', repr(e))
    shape_2d(p.shape, p.size * mm, pileClass)
    # Label at its control point (ControlPoint01, Label Point). Unset (at the pile centre, as a new
    # pile has it, or dragged back there): it goes beside the footing, and the point is
    # moved there so the handle sits on the label
    lx = read_real(recName, objH, LABEL_X)
    ly = read_real(recName, objH, LABEL_Y)
    if abs(lx) < 1e-6 and abs(ly) < 1e-6:
        reach = max(p.size, 0 if p.driven else p.fsize) * mm / 2.0
        lx, ly = reach + LABEL_GAP_MM * paper, 0.0
        set_field(recName, objH, LABEL_X, '%g' % lx)
        set_field(recName, objH, LABEL_Y, '%g' % ly)
    mark = mark_for(p.type, read_str(recName, objH, 'Label'))
    if mark:
        text(mark, lx, ly, MP, markClass)
    if problems:
        ensure_class(checkClass, hollow=True)
        text('CHECK', lx, ly - (MP * 0.3528 * 1.4) * paper if mark else ly, GP, checkClass)
    # The object's Name (Object Info, at the bottom) centred on the pile, non plot, sized to
    # fit inside it: a pile's ID for finding it and for the schedule (0.6.1, Ian)
    pileId = _object_name(objH)
    idBox = None
    if pileId:
        ensure_class(checkClass, hollow=True)
        side = p.size * mm * (1.0 if p.shape == 'Square' else 0.7)
        h = min(GP * 0.3528 * paper, side * 0.85 / (0.7 * len(pileId)), side * 0.6)
        pts = h / (0.3528 * paper) if paper > 0 else GP
        text_centred(pileId, 0.0, 0.0, pts, checkClass)
        w = len(pileId) * 0.7 * h
        idBox = (-w / 2.0, -h / 2.0, w / 2.0, h / 2.0)

    # 3D, from the object's own Z
    z0 = object_z(objH)
    if p.length > 0:
        shape_3d(p.shape, p.size * mm, p.bottom * mm - z0, p.top * mm - z0, pileClass)
    if not p.driven:
        shape_3d(p.fshape, p.fsize * mm, p.footing_bottom * mm - z0,
                 p.footing_top * mm - z0, footClass)
        if p.footing_top < p.ground - 1:
            # Footing buried under backfill: a ground line round the pile in 3D
            ground_ring(p.shape, p.size * mm, p.ground * mm - z0, footClass)

    # Brace: drawn when linked and not refused; otherwise a guide line to the Brace End
    if p.type == BRACED:
        braceClass = part_class(classSet, 'brace', phase)
        if brace is not None and not braceProblems:
            planClass = part_class(classSet, 'brace_plan', phase)
            # The 3D brace's class is made filled in the braced pile's colour (0.12.0, Ian:
            # it was made hollow from when plan drew the brace's outline in it; plan has had
            # its own Brace Plan class since 0.5.x)
            ensure_class(braceClass, CLASS_FILL.get(pileClass, EXISTING_FILL))
            ensure_class(planClass, hollow=True, dashed=True)
            # LOW and HIGH keep clear of this pile's label (and CHECK) and the other pile's
            avoid = []
            if mark:
                avoid.append(text_box(mark, lx, ly, MP, paper))
            if problems:
                avoid.append(text_box('CHECK', lx, ly - (MP * 0.3528 * 1.4) * paper
                                      if mark else ly, GP, paper))
            if idBox:
                avoid.append(idBox)
            if target is not None:
                box = other_label_box(recName, objH, target, mm, paper)
                if box:
                    avoid.append(box)
                try:
                    tp = read_pile(recName, target, mm)
                    brace['reach2'] = max(tp.size, 0 if tp.driven else tp.fsize) / 2.0
                except Exception as e:
                    _log('other footing', repr(e))
            try:
                ensure_class(checkClass, hollow=True)
                draw_brace(p, brace, mm, z0, braceClass, planClass, markClass, paper, avoid,
                           checkClass)
            except Exception as e:
                _log('brace', repr(e))
        elif braceProblems:
            ensure_class(checkClass, hollow=True)
            brace_guide(read_real(recName, objH, BRACE_X), read_real(recName, objH, BRACE_Y),
                        checkClass, paper, GP, hint=target is None)
    # Handles: Label Point only with a label, Brace End only on braced piles
    show_cp(objH, 1, LABEL_X, LABEL_Y, bool(mark))
    show_cp(objH, 2, BRACE_X, BRACE_Y, p.type == BRACED)
    redraw_linked(recName, objH, myUuid, oldTarget, read_link(recName, objH)[0])


def show_cp(h, index, fx, fy, show):
    """Show or hide a control point's handle on the drawing (as Planting Tool)."""
    try:
        vs.SetCntrlPtVis(h, index, show)
    except Exception as e:
        _log('SetCntrlPtVis', repr(e))
    for f in (fx, fy):
        try:
            vs.SetParameterVisibility(h, f, show)
        except Exception:
            pass


# --------------------------------------------------------------------------
# Braces: braced piles linked pile to pile (as HTB links its points)
# --------------------------------------------------------------------------
# A braced pile's Brace End (ControlPoint02) is dragged onto another braced pile. The link is
# kept in BraceTo as 'uuid|x|y' (x, y: where the tool last put the point, in the object's
# own coordinates), so the brace follows the other pile when either moves; dragging the point
# away from where it was put looks for a pile under it again. The brace runs from this pile's
# lower bolt to the other pile's upper bolt, beside the piles.

BRACE_X, BRACE_Y = 'ControlPoint02X', 'ControlPoint02Y'
BRACE_LOWER_BOLT = 200.0        # above ground (200 to 300); 3 x this = BRACED_HEIGHT_MIN
BRACE_UPPER_BOLT = 100.0        # below the pile top (90 to 150)
BRACE_SLOPE = (10.0, 45.0)      # degrees
BRACE_MAX_LENGTH = 5000.0
BRACE_SIZES = ((3000.0, (100.0, 75.0)), (5000.0, (100.0, 100.0)))   # up to length: depth x thick
BRACE_START_GAP = 600.0
BRACE_PAST_BOLT = 0.5           # past each bolt in plan by this x the pile's width: the
                                # plumb cut is flush with the post's far face (0.9.0, Ian)

_state = {'propagating': False}


def _uuid(h):
    try:
        r = vs.GetObjectUuid(h)
    except Exception:
        return ''
    if isinstance(r, (tuple, list)):
        r = next((x for x in r if isinstance(x, str)), '')
    return str(r or '')


def _by_uuid(u):
    if not u:
        return None
    try:
        h = vs.GetObjectByUuid(u)
        return h or None
    except Exception:
        return None


def _all_piles(recName):
    out = []
    vs.ForEachObject(lambda h: out.append(h), "(PON='%s')" % recName.replace("'", "''"))
    return out


def _rot(h):
    try:
        return math.radians(vs.GetSymRot(h))
    except Exception:
        return 0.0


def _to_world(objH, lx, ly):
    ox, oy = vs.GetSymLoc(objH)
    a = _rot(objH)
    return ox + lx * math.cos(a) - ly * math.sin(a), oy + lx * math.sin(a) + ly * math.cos(a)


def _to_local(objH, wx, wy):
    ox, oy = vs.GetSymLoc(objH)
    a = _rot(objH)
    dx, dy = wx - ox, wy - oy
    return dx * math.cos(a) + dy * math.sin(a), -dx * math.sin(a) + dy * math.cos(a)


def read_link(recName, objH):
    parts = read_str(recName, objH, 'BraceTo').split('|')
    try:
        return parts[0], float(parts[1]), float(parts[2])
    except Exception:
        return '', None, None


def refused_top(recName, objH):
    """True if this pile's brace was refused because the other pile's top was taken."""
    return read_str(recName, objH, 'BraceTo').endswith('|R')


def braced_by(recName, objH, myUuid):
    """Other piles whose brace links to this one (its top)."""
    if not myUuid:
        return []
    return [h for h in _all_piles(recName)
            if h != objH and read_link(recName, h)[0] == myUuid]


def pile_under(recName, objH, wx, wy, mm):
    """The pile (other than this one, on its layer) under a world point, or None."""
    best, bestD = None, None
    layer = vs.GetLayer(objH)
    for h in _all_piles(recName):
        if h == objH or vs.GetLayer(h) != layer:
            continue
        px, py = vs.GetSymLoc(h)
        reach = max(read_real(recName, h, 'PileSize'), read_real(recName, h, 'FootingSize'),
                    300.0 * mm) / 2.0
        d = math.hypot(wx - px, wy - py)
        if d <= reach and (bestD is None or d < bestD):
            best, bestD = h, d
    return best


def brace_size(length):
    for most, size in BRACE_SIZES:
        if length <= most:
            return size
    return BRACE_SIZES[-1][1]


TO_PILE, TO_MEMBER = 'Pile', 'Bearer or Joist'
BRACE_SLOPE_MEMBER = (6.0, 45.0)    # 6.8: a brace to a bearer or joist may be flatter
BRACE_SIZE_CHOICES = ('Auto', '100 x 75', '100 x 100')


def brace_target(txt):
    return pick(txt, (TO_PILE, TO_MEMBER), TO_PILE)


def brace_size_choice(txt):
    """(depth, thick) of a chosen Brace Size, or None for Auto."""
    c = pick(txt, BRACE_SIZE_CHOICES, 'Auto')
    if c == 'Auto':
        return None
    a, b = c.split(' x ')
    return float(a), float(b)


def update_brace(recName, objH, p, mm):
    """Work out this pile's brace. Returns (target handle or None, brace dict or None,
    problems, old target uuid). Writes BraceTo and the Brace End point."""
    problems = []
    oldUuid, lx, ly = read_link(recName, objH)
    cx, cy = read_real(recName, objH, BRACE_X), read_real(recName, objH, BRACE_Y)
    toMember = brace_target(read_str(recName, objH, 'BraceTarget')) == TO_MEMBER
    if abs(cx) < 1e-6 and abs(cy) < 1e-6 and (toMember or not oldUuid):
        # A new pile: the handle goes beside the footing, ready to drag
        cy = (max(p.size, p.fsize) / 2.0 + BRACE_START_GAP) * mm
        set_field(recName, objH, BRACE_X, '0')
        set_field(recName, objH, BRACE_Y, '%g' % cy)
        set_field(recName, objH, 'BraceTo', '')
        if not toMember:
            return None, None, ['no brace: drag Brace End onto another braced pile'], oldUuid
    if toMember:
        # To a bearer or joist: not linked; the brace top is where Brace End is, Brace Top
        # above this pile's top (the bolt through the member)
        set_field(recName, objH, 'BraceTo', '')
        z2 = p.top + read_real(recName, objH, 'BraceTop') / mm
        past = p.size * BRACE_PAST_BOLT
        brace = brace_geometry(recName, objH, p, mm, cx, cy, z2, past, BRACE_SLOPE_MEMBER,
                               problems)
        brace['member'] = True
        return None, brace, problems, oldUuid
    dragged = (lx is None or abs(cx - lx) > 0.5 * mm or abs(cy - ly) > 0.5 * mm)
    target = None if dragged else _by_uuid(oldUuid)
    if target is None:
        target = pile_under(recName, objH, *_to_world(objH, cx, cy), mm=mm)
    if target is None:
        set_field(recName, objH, 'BraceTo', '')
        return None, None, ['no brace: drag Brace End onto another braced pile'], oldUuid
    # Linked: the point sits on the other pile's centre
    tu = _uuid(target)
    tx, ty = _to_local(objH, *vs.GetSymLoc(target))
    set_field(recName, objH, BRACE_X, '%g' % tx)
    set_field(recName, objH, BRACE_Y, '%g' % ty)
    if pile_type(read_str(recName, target, 'PileType')) != BRACED:
        # Just dropped there: offer to make it braced (asked once: the link is written
        # below, so the next draw isn't a drop)
        if not (dragged and not _state['propagating'] and convert_to_braced(recName, target)):
            problems.append('Brace End is on a pile that is not braced')
    # One brace per pile top: the brace already holding it keeps it (first come); a later
    # one is refused and marked R, and takes over if the holder lets go
    held = any(not refused_top(recName, h) for h in braced_by(recName, target, tu)
               if h != objH)
    if held:
        problems.append('the other pile already has a brace at its top')
    set_field(recName, objH, 'BraceTo', '%s|%g|%g%s' % (tu, tx, ty, '|R' if held else ''))
    z2 = read_real(recName, target, 'TopHeight') / mm - BRACE_UPPER_BOLT
    past2 = read_real(recName, target, 'PileSize') / mm * BRACE_PAST_BOLT
    brace = brace_geometry(recName, objH, p, mm, tx, ty, z2, past2, BRACE_SLOPE, problems)
    brace['top2'] = read_real(recName, target, 'TopHeight') / mm     # trimmed to it in 3D
    return target, brace, problems, oldUuid


def convert_to_braced(recName, target):
    """Brace End dropped on a pile that isn't braced: ask to make it braced (0.9.0, Ian).
    True if it was; its own draw (from redraw_linked) then fills in the braced minimums."""
    name = _object_name(target)
    ptype = pile_type(read_str(recName, target, 'PileType'))
    what = '%s pile %s' % ('an' if ptype[0] in 'AEIOU' else 'a', ptype.lower())
    try:
        yes = vs.YNDialog('Pile Tool: the brace is on %s%s. Make it a braced pile?' % (
            what, ' (%s)' % name if name else ''))
    except Exception as e:
        _log('convert ask', repr(e))
        return False
    if yes:
        set_field(recName, target, 'PileType', BRACED)
    return bool(yes)


def brace_geometry(recName, objH, p, mm, tx, ty, z2, past2, slopes, problems):
    """The brace from this pile's lower bolt to (tx, ty) (file units, this pile's
    coordinates) at height z2 (mm); its size, Auto or the one chosen. Adds to problems."""
    run = math.hypot(tx, ty) / mm
    z1 = p.ground + BRACE_LOWER_BOLT
    rise = z2 - z1
    length = math.hypot(run, rise)
    slope = math.degrees(math.atan2(rise, run)) if run > 0 else 90.0
    if not (slopes[0] - 0.05 <= slope <= slopes[1] + 0.05):
        problems.append('brace at %.0f deg: %g to %g' % (slope, slopes[0], slopes[1]))
    if length > BRACE_MAX_LENGTH:
        problems.append('brace %s long: %s max' % (fmt_mm(length), fmt_mm(BRACE_MAX_LENGTH)))
    auto = brace_size(length)
    chosen = brace_size_choice(read_str(recName, objH, 'BraceSize'))
    depth, thick = chosen or auto
    # A Brace Size smaller than the length needs: CHECK, but the brace is still drawn
    sizeNote = ('brace %s long: %s x %s needed' % (fmt_mm(length), fmt_mm(auto[0]),
                                                    fmt_mm(auto[1]))
                if chosen and chosen[1] < auto[1] else '')
    # Past each bolt in plan to the far face of the post (the bolt is at the pile centre),
    # both ends cut plumb: the long edges are the plan length over cos(slope). Until 0.9.0
    # the brace ran a pile's width past each bolt along its slope and stuck up through
    # the subfloor framing (Ian)
    past1 = p.size * BRACE_PAST_BOLT
    past2 = past2 or past1
    cut = (run + past1 + past2) / max(math.cos(math.radians(slope)), 1e-6)
    return {'tx': tx, 'ty': ty, 'z1': z1, 'z2': z2, 'run': run, 'length': length,
            'slope': slope, 'depth': depth, 'thick': thick, 'past1': past1,
            'past2': past2, 'cut': cut, 'sizeNote': sizeNote,
            'flip': read_bool(recName, objH, 'BraceFlip')}


def brace_text(brace, problems):
    if brace is None:
        return problems[0] if problems else ''
    text = '%s x %s, %s long (%s between bolts), %.0f deg%s' % (
        fmt_mm(brace['depth']), fmt_mm(brace['thick']), fmt_mm(brace['cut']),
        fmt_mm(brace['length']), brace['slope'],
        ', to bearer or joist' if brace.get('member') else '')
    return text + (' (refused)' if problems else '')


def text_box(txt, x, y, points, paper):
    """Rough box (left, bottom, right, top) of left-justified, vertically centred text."""
    h = points * 0.3528 * paper
    w = len(txt) * 0.7 * h
    return (x, y - h / 2.0, x + w, y + h / 2.0)


def _boxes_meet(a, b, margin):
    return not (a[2] + margin < b[0] or b[2] + margin < a[0] or
                a[3] + margin < b[1] or b[3] + margin < a[1])


def other_label_box(recName, objH, target, mm, paper):
    """The other pile's label box, in this pile's coordinates, or None when it has none."""
    try:
        tp = read_pile(recName, target, mm)
        mark = mark_for(tp.type, read_str(recName, target, 'Label'))
        if not mark:
            return None
        lx = read_real(recName, target, LABEL_X)
        ly = read_real(recName, target, LABEL_Y)
        if abs(lx) < 1e-6 and abs(ly) < 1e-6:
            lx = max(tp.size, 0 if tp.driven else tp.fsize) * mm / 2.0 + LABEL_GAP_MM * paper
        wx, wy = _to_world(target, lx, ly)
        x, y = _to_local(objH, wx, wy)
        return text_box(mark, x, y, text_settings(recName, target)['mark'], paper)
    except Exception as e:
        _log('other label', repr(e))
        return None


ARROW_MM = 3.0      # brace arrow head length, mm on the printed sheet


def draw_brace(p, brace, mm, z0, cls, planClass, noteClass, paper, avoid=None, wordClass=None):
    """Plan: the brace's centre line beside the piles, past each bolt, in planClass (dashed),
    an arrow head at the middle pointing up to the high end (noteClass: it plots), and LOW
    and HIGH over the line between the piles in wordClass (the non-plot guides class from
    0.6.1, Ian: the arrow says which end is high), clear of the labels.
    3D: the member, run past the bolts, in cls (solid)."""
    tx, ty = brace['tx'], brace['ty']
    run = math.hypot(tx, ty)
    if run <= 0:
        return
    avoid = avoid or []
    ux, uy = tx / run, ty / run                 # along, in plan
    sign = -1.0 if brace['flip'] else 1.0       # beside: left of the brace, or right
    nx, ny = -uy * sign, ux * sign
    side = (p.size / 2.0 + brace['thick'] / 2.0) * mm
    half = brace['thick'] / 2.0 * mm
    cos_s = math.cos(math.radians(brace['slope']))
    sin_s = math.sin(math.radians(brace['slope']))
    a = -brace['past1'] * mm                    # plan distance along, from this pile's bolt
    b = run + brace['past2'] * mm
    sx, sy = nx * side, ny * side

    def at(d, off):
        return sx + ux * d + nx * off, sy + uy * d + ny * off
    vs.MoveTo(*at(a, 0))
    vs.LineTo(*at(b, 0))
    finish(vs.LNewObj(), planClass)
    # Arrow head at the middle, pointing up the brace to the high end (in the label class:
    # solid, and it plots)
    L = ARROW_MM * paper
    mx, my = at(run / 2.0, 0)
    tip = (mx + ux * L / 2.0, my + uy * L / 2.0)
    for s in (1, -1):
        vs.MoveTo(tip[0], tip[1])
        vs.LineTo(mx - ux * L / 2.0 + nx * s * L * 0.4, my - uy * L / 2.0 + ny * s * L * 0.4)
        finish(vs.LNewObj(), noteClass)
    # LOW and HIGH over the line between the piles, just clear of the footings; else under
    # it, else past the ends; the first place clear of the labels
    gap = 1.5 * paper
    reach1 = max(p.size, 0 if p.driven else p.fsize) / 2.0 * mm
    reach2 = brace.get('reach2', p.size / 2.0) * mm
    for word, d, along, inner in (('LOW', a, -1.0, reach1), ('HIGH', b, 1.0, run - reach2)):
        x0, y0, x1, y1 = text_box(word, 0, 0, _text['guide'], paper)
        w, h = x1 - x0, y1 - y0
        ru = w / 2.0 * abs(ux) + h / 2.0 * abs(uy)      # half the box along the brace
        rn = w / 2.0 * abs(nx) + h / 2.0 * abs(ny)      # and across it
        di = inner - along * (gap + ru)                 # between the piles
        centres = []
        for s in (1, -1):
            ix, iy = at(di, s * (gap / 2.0 + rn))
            centres.append((ix, iy))
        ex, ey = at(d, 0)
        centres.append((ex + ux * along * (gap + ru), ey + uy * along * (gap + ru)))
        for s in (1, -1):
            off = gap + rn
            centres.append((ex + nx * s * off, ey + ny * s * off))
        choice = centres[0]
        for cx, cy in centres:
            box = text_box(word, cx - w / 2.0, cy, _text['guide'], paper)
            if not any(_boxes_meet(box, o, gap / 2.0) for o in avoid):
                choice = (cx, cy)
                break
        text(word, choice[0] - w / 2.0, choice[1], _text['guide'], wordClass or noteClass)
    # 3D: the side view (along the brace in plan, up) with both ends plumb, a parallelogram,
    # extruded the brace's thickness, stood up and turned to the plan direction
    t2 = brace['thick'] / 2.0 * mm
    hv = brace['depth'] / max(cos_s, 1e-6) / 2.0 * mm      # half the depth, measured plumb
    tan_s = sin_s / max(cos_s, 1e-6)

    def zc(d):
        return brace['z1'] * mm - z0 + d * tan_s            # centre line height at d
    pts = [(a, zc(a) - hv), (b, zc(b) - hv), (b, zc(b) + hv), (a, zc(a) + hv)]
    # The high corner trimmed level with the other pile's top, so it stays under the bearer
    # (a steep brace's plumb cut rises past it)
    if brace.get('top2') is not None and tan_s > 1e-6:
        ztop = brace['top2'] * mm - z0
        if zc(b) + hv > ztop > zc(b) - hv:
            uc = max(a, (ztop - hv - (brace['z1'] * mm - z0)) / tan_s)
            pts[2:3] = [(b, ztop), (uc, ztop)]
    vs.BeginXtrd(-t2, t2)
    vs.ClosePoly()          # closed, or the extrude has no sides (0.9.1: see-through braces)
    vs.BeginPoly()
    for x, y in pts:
        vs.AddPoint(x, y)
    vs.EndPoly()
    vs.EndXtrd()
    h = vs.LNewObj()
    vs.Set3DRot(h, 90.0, 0, 0, 0, 0, 0)                     # side view's up to Z
    vs.Set3DRot(h, 0, 0, math.degrees(math.atan2(uy, ux)), 0, 0, 0)
    vs.Move3DObj(h, sx, sy, 0)
    finish(h, cls)


BRACE_HINT = 'drag onto a braced pile'


def brace_guide(x, y, cls, paper, points=None, hint=True):
    """A Brace End not linked (or refused): a line from the pile to it, a ring round it and
    what to do with it, in the guides class (0.9.0: Ian found nothing said the point is to
    be dragged)."""
    vs.MoveTo(0, 0)
    vs.LineTo(x, y)
    finish(vs.LNewObj(), cls)
    r = 1.5 * paper
    oval(x - r, y + r, x + r, y - r)
    finish(vs.LNewObj(), cls)
    if hint:
        text(BRACE_HINT, x + 2.0 * r, y, points or CHECK_POINTS, cls)


_link_sigs = {}         # pile uuid: what its linked piles last read of it (link_sig)
LINK_FIELDS = ('TopHeight', 'PileSize', 'FootingSize', 'PileType', 'Label', 'LabelSize', 'BraceTo')


def link_sig(recName, objH):
    """What a linked pile reads of this one: where it is, its top, size, footing, type and
    label (the brace and its LOW / HIGH), and its own link (refused or holding a top)."""
    try:
        x, y = vs.GetSymLoc(objH)
        loc = (round(x, 3), round(y, 3), round(vs.GetSymRot(objH), 4))
    except Exception:
        loc = None
    return (loc,) + tuple(read_str(recName, objH, f) for f in LINK_FIELDS + (LABEL_X, LABEL_Y))


def redraw_linked(recName, objH, myUuid, oldTarget, newTarget):
    """Redraw the piles bracing to this one, the piles this one braces to now and did
    before, and the other piles bracing to those (a refused one may take over a top let go).
    Those draws don't redraw in turn. Skipped when nothing they read of this pile has
    changed since its last draw (0.9.0: a Shape change on 5 braced piles drew about 20
    times each, at some 30 ms a run in Vectorworks)."""
    if _state['propagating']:
        # Not remembered: a redraw from another pile may change this one's link (a
        # refused brace taking over), so its own next draw still tells its partners
        return
    sig = link_sig(recName, objH)
    same = bool(myUuid) and _link_sigs.get(myUuid) == sig and oldTarget == newTarget
    if myUuid:
        _link_sigs[myUuid] = sig
    if same:
        return
    _state['propagating'] = True
    try:
        hs = braced_by(recName, objH, myUuid)
        for u in {oldTarget, newTarget} - {'', None}:
            t = _by_uuid(u)
            if not t or t == objH:
                continue
            for h in [t] + braced_by(recName, t, u):
                if h != objH and h not in hs:
                    hs.append(h)
        for h in hs:
            vs.ResetObject(h)
    finally:
        _state['propagating'] = False


def refresh(pluginName, selected_only):
    def reset_one(h):
        vs.ResetObject(h)
    crit = "(PON='" + pluginName + "')"
    if selected_only:
        crit = "(%s & (SEL=TRUE))" % crit
    vs.ForEachObject(reset_one, crit)


# --------------------------------------------------------------------------
# Heights from the model: Ground from Surface, Bearer from Member
# --------------------------------------------------------------------------
# A point object's control points have no Z, so heights can't be dragged in 3D. These
# buttons set them once from what is drawn (a pile isn't told when the surface changes):
# - Ground: the highest surface under the pile that is below its bearer (site model,
#   3D polygon, mesh, roof face, floor, slab)
# - Bearer: the lowest framing member underside over the pile that is above its ground
#   (structural member, framing member, extrude)
# Each surface is read as 3D polygons (ConvertTo3DPolys on anything that isn't one),
# and the height of the polygon's plane at the pile's insertion point is taken.

T_POLY3D, T_EXTRUDE, T_GROUP, T_FLOOR, T_MESH, T_ROOFFACE, T_ROOF, T_PIO = \
    25, 24, 11, 38, 40, 71, 83, 86
GROUND_TYPES = (T_POLY3D, T_MESH, T_ROOFFACE, T_ROOF, T_FLOOR, T_EXTRUDE)
GROUND_PIOS = ('site model', 'dtm', 'slab')
MEMBER_TYPES = (T_EXTRUDE,)
MEMBER_PIOS = ('structural member', 'framing member', 'beam', 'joist')


def _pio_name(h):
    try:
        rec = vs.GetParametricRecord(h)
        return str(vs.GetName(rec)) if rec else ''
    except Exception:
        return ''


def _layer_base(layerH):
    try:
        r = vs.GetLayerElevation(layerH)
        return float(r[0] if isinstance(r, (tuple, list)) else r)
    except Exception:
        return 0.0


def _visible_design_layers():
    out = []
    try:
        lyr = vs.FLayer()
    except Exception:
        return out
    while lyr:
        try:
            design = vs.GetObjectVariableInt(lyr, 154) == 1
            shown = vs.GetLVis(lyr) != -1
        except Exception:
            design, shown = True, True
        if design and shown:
            out.append(lyr)
        lyr = vs.NextLayer(lyr)
    return out


def _walk(h, out):
    """Objects in a list, into groups (not into plug-in objects)."""
    while h:
        if vs.GetTypeN(h) == T_GROUP:
            _walk(vs.FInGroup(h), out)
        else:
            out.append(h)
        h = vs.NextObj(h)


def _squash(s):
    return ''.join(str(s or '').lower().split())


def _class_shown(h):
    """False for an object in an invisible class (0.6.1: replaced members hidden by class
    were still found)."""
    try:
        return vs.GetCVis(vs.GetClass(h)) != -1
    except Exception:
        return True


def _surfaces(kinds, pios, skip=None):
    """(handle, layer base) of the visible objects of these types or plug-in names. Plug-in
    names are compared without spaces: Vectorworks' own are 'FramingMember' and
    'StructuralMember' (0.6.1: Bearer from Member found none of them)."""
    out = []
    want = [_squash(p) for p in pios]
    skip = _squash(skip)
    for lyr in _visible_design_layers():
        found = []
        _walk(vs.FInLayer(lyr), found)
        base = _layer_base(lyr)
        for h in found:
            t = vs.GetTypeN(h)
            if t not in kinds and t != T_PIO:
                continue
            if not _class_shown(h):
                continue
            if t in kinds:
                out.append((h, base))
            else:
                name = _squash(_pio_name(h))
                if name != skip and any(p in name for p in want):
                    out.append((h, base))
    return out


def _bbox_has(h, x, y):
    """A quick test that (x, y) may be over the object, before the exact one. GetBBox gives
    the box as seen on screen, which in a 3D view isn't the plan (Ian, 0.6.0: a floor and an
    extrude missed in 3D), so the 3D centre and size come first, generously."""
    try:
        c = vs.Get3DCntr(h)
        cx, cy = (c[0][0], c[0][1]) if isinstance(c[0], (tuple, list)) else (c[0], c[1])
        reach = max(float(v) for v in vs.Get3DInfo(h)[:3]) / 2.0
        if reach > 0:
            return abs(x - cx) <= reach + 1e-6 and abs(y - cy) <= reach + 1e-6
    except Exception:
        pass
    try:
        (x1, y1), (x2, y2) = vs.GetBBox(h)
        return min(x1, x2) - 1e-6 <= x <= max(x1, x2) + 1e-6 and \
            min(y1, y2) - 1e-6 <= y <= max(y1, y2) + 1e-6
    except Exception:
        return True


def _poly3d_points(h):
    pts = []
    try:
        for i in range(1, vs.GetVertNum(h) + 1):
            pts.append(tuple(float(c) for c in vs.GetPolyPt3D(h, i - 1)[:3]))
    except Exception:
        return []
    return pts


def plane_z_at(pts, x, y):
    """Height of a 3D polygon's plane at (x, y), or None if (x, y) isn't inside it in plan
    (or it is vertical)."""
    n = len(pts)
    if n < 3:
        return None
    inside = False
    j = n - 1
    for i in range(n):
        xi, yi = pts[i][0], pts[i][1]
        xj, yj = pts[j][0], pts[j][1]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    if not inside:
        return None
    # Newell normal
    nx = ny = nz = 0.0
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        nx += (a[1] - b[1]) * (a[2] + b[2])
        ny += (a[2] - b[2]) * (a[0] + b[0])
        nz += (a[0] - b[0]) * (a[1] + b[1])
    size = math.sqrt(nx * nx + ny * ny + nz * nz)
    if size < 1e-12 or abs(nz) / size < 1e-6:
        return None
    cx = sum(p[0] for p in pts) / n
    cy = sum(p[1] for p in pts) / n
    cz = sum(p[2] for p in pts) / n
    return cz - (nx * (x - cx) + ny * (y - cy)) / nz


def _polys_of(h):
    """3D polygons of an object: its own points for a 3D polygon, else a converted copy
    (returned so it can be deleted). ConvertTo3DPolys replaces the object it is given (it
    deleted a test extrude in 0.4.0's first run), so it only ever gets a duplicate."""
    if vs.GetTypeN(h) == T_POLY3D:
        return [_poly3d_points(h)], None
    dup = None
    try:
        dup = vs.HDuplicate(h, 0, 0)
        made = vs.ConvertTo3DPolys(dup) if dup else None
    except Exception as e:
        _log('ConvertTo3DPolys', repr(e))
        made = None
    if not made:
        if dup:
            try:
                vs.DelObject(dup)       # not converted: the copy is still there
            except Exception:
                pass
        return [], None
    if made == h:
        return [], None
    found = []
    if vs.GetTypeN(made) == T_GROUP:
        _walk(vs.FInGroup(made), found)
    else:
        found = [made]
    return [_poly3d_points(p) for p in found if vs.GetTypeN(p) == T_POLY3D], made


def heights_at(surfaces, points):
    """For each (x, y) in points, the list of absolute surface heights under it.
    GetPolyPt3D already gives a 3D polygon's Z with its layer's elevation in it (tried in
    Vectorworks 2027 in HTB 0.6.0: a polygon drawn at -500 on a layer at -2700 reads -3200),
    and so do the converted copies of other objects, which stay on the object's layer. So
    the surface's layer base is not added (0.11.0 added it, putting heights out by the
    surface layer's elevation); the callers take off only the pile's own layer base, as
    GetSymLoc3D gives a pile's Z above its layer."""
    hits = [[] for _ in points]
    for h, _base in surfaces:
        near = [i for i, (x, y) in enumerate(points) if _bbox_has(h, x, y)]
        if not near:
            continue
        polys, made = _polys_of(h)
        try:
            for i in near:
                x, y = points[i]
                for pts in polys:
                    z = plane_z_at(pts, x, y)
                    if z is not None:
                        hits[i].append(z)
        finally:
            if made:
                try:
                    vs.DelObject(made)
                except Exception:
                    pass
    return hits


def _selected_piles(pluginName):
    out = []
    vs.ForEachObject(lambda h: out.append(h),
                     "((PON='%s') & (SEL=TRUE))" % pluginName.replace("'", "''"))
    return out


def _pile_xy(h):
    try:
        x, y = vs.GetSymLoc(h)
        return float(x), float(y)
    except Exception:
        return None


def set_heights_from_model(pluginName, which):
    """which: 'ground' (Ground from Surface) or 'bearer' (Bearer from Member)."""
    piles = [h for h in _selected_piles(pluginName) if _pile_xy(h)]
    if not piles:
        return
    if which == 'ground':
        surfaces = _surfaces(GROUND_TYPES, GROUND_PIOS, pluginName)
        what = 'surface (site model, 3D polygon, mesh, roof face, floor or slab) under it, below its bearer'
    else:
        surfaces = _surfaces(MEMBER_TYPES, MEMBER_PIOS, pluginName)
        what = 'framing member (structural member, framing member or extrude) over it, above its ground'
    points = [_pile_xy(h) for h in piles]
    if which == 'ground':
        hits = heights_at(surfaces, points)
    else:
        # The whole pile top, not just its centre: a pile half under a joist (BC9 in Ian's
        # test floor, 4.5 off the joist edge) still finds it (0.6.1)
        spots, owner = [], []
        for i, (h, (x, y)) in enumerate(zip(piles, points)):
            r = max(read_real(pluginName, h, 'PileSize'), 0.0) * 0.45     # file units
            for dx, dy in ((0, 0), (-r, -r), (r, -r), (r, r), (-r, r)):
                spots.append((x + dx, y + dy))
                owner.append(i)
        hits = [[] for _ in piles]
        for i, found in zip(owner, heights_at(surfaces, spots)):
            hits[i] += found
    missed = above = 0
    for h, found in zip(piles, hits):
        base = _layer_base(vs.GetLayer(h))
        top = read_real(pluginName, h, 'TopHeight')
        ground = read_real(pluginName, h, 'GroundHeight')
        found = [z - base for z in found]       # above this pile's layer elevation
        if which == 'ground':
            if found and all(z >= top - 1e-6 for z in found):
                above += 1                      # only surfaces over the bearer
            found = [z for z in found if z < top - 1e-6]
            field, value = 'GroundHeight', max(found) if found else None
            if value is not None:
                # To the nearest 10 mm (Ian, 0.6.1): -1892 reads as -1890
                mm = _mm()
                value = round(value / mm / GROUND_ROUND_MM) * GROUND_ROUND_MM * mm
        else:
            if found and all(z <= ground + 1e-6 for z in found):
                above += 1                      # members only below the ground typed
            found = [z for z in found if z > ground + 1e-6]
            field, value = 'TopHeight', min(found) if found else None
        if value is None:
            missed += 1
            continue
        set_field(pluginName, h, field, '%g' % round(value, 6))
        vs.ResetObject(h)
    if missed:
        vs.AlrtDialog('%s: %d of %d selected pile%s had no %s, and %s left as %s.'
                      % (TOOL_FOLDER, missed, len(piles), '' if len(piles) == 1 else 's', what,
                         'was' if missed == 1 else 'were', 'it was' if missed == 1 else 'they were')
                      + ('' if not above else
                         (' %d had a surface only above the bearer: it looks below the bearer '
                          'only (so a floor above is passed over); lower the site model or raise '
                          'the bearer, or type the Ground.' % above) if which == 'ground' else
                         (' %d had members over it, but only below its Ground (a new pile\'s '
                          'Ground is 0): click Ground from Surface first, or type the Ground.'
                          % above)))


def brace_top_from_model(pluginName):
    """Brace Top on each selected braced pile bracing to a bearer or joist: the middle of the
    lowest framing member at its Brace End (where the bolt goes), above its top."""
    piles = [h for h in _selected_piles(pluginName)
             if pile_type(read_str(pluginName, h, 'PileType')) == BRACED and
             brace_target(read_str(pluginName, h, 'BraceTarget')) == TO_MEMBER]
    if not piles:
        return
    surfaces = _surfaces(MEMBER_TYPES, MEMBER_PIOS, pluginName)
    points = [_to_world(h, read_real(pluginName, h, BRACE_X), read_real(pluginName, h, BRACE_Y))
              for h in piles]
    hits = heights_at(surfaces, points)
    missed = 0
    for h, found in zip(piles, hits):
        base = _layer_base(vs.GetLayer(h))
        top = read_real(pluginName, h, 'TopHeight')
        ground = read_real(pluginName, h, 'GroundHeight')
        found = sorted(z - base for z in found if z - base > ground + 1e-6)
        if not found:
            missed += 1
            continue
        bottom = found[0]
        over = [z for z in found if z > bottom + 1e-6]
        middle = (bottom + over[0]) / 2.0 if over else bottom
        set_field(pluginName, h, 'BraceTop', '%g' % round(middle - top, 6))
        vs.ResetObject(h)
    if missed:
        vs.AlrtDialog('%s: %d of %d selected pile%s had no framing member (structural member, '
                      'framing member or extrude) at its Brace End, and %s left as %s.'
                      % (TOOL_FOLDER, missed, len(piles), '' if len(piles) == 1 else 's',
                         'was' if missed == 1 else 'were', 'it was' if missed == 1 else 'they were'))


def _document_classes():
    out = []
    try:
        for i in range(1, vs.ClassNum() + 1):
            name = vs.ClassList(i)
            if name:
                out.append(name)
    except Exception as e:
        _log('class list', repr(e))
    return sorted(set(out), key=lambda s: s.lower())


def class_picker(title, current, defaults, note):
    """The class of each part: a dict part -> class (only the parts picked), or None on
    Cancel. defaults: part -> what the first choice ('Default (...)') stands for."""
    names = _document_classes()
    n = len(CLASS_PARTS)
    dlg = vs.CreateLayout(title, False, 'OK', 'Cancel')
    for i, (key, label, _t) in enumerate(CLASS_PARTS):
        vs.CreateStaticText(dlg, 100 + i, label + ':', 32)
        vs.CreatePullDownMenu(dlg, 200 + i, 40)
    vs.CreateStaticText(dlg, 99, note, -1)
    vs.SetFirstLayoutItem(dlg, 100)
    for i in range(n):
        vs.SetRightItem(dlg, 100 + i, 200 + i, 0, 0)
        if i:
            vs.SetBelowItem(dlg, 99 + i, 100 + i, 0, 0)
    vs.SetBelowItem(dlg, 99 + n, 99, 0, 1)
    result = {}

    def options(key):
        return [defaults[key]] + [c for c in names]

    def handler(item, data):
        if item == 12255:
            for i, (key, _label, _t) in enumerate(CLASS_PARTS):
                opts = options(key)
                for j, o in enumerate(opts):
                    vs.AddChoice(dlg, 200 + i, o, j)
                cur = current.get(key, '')
                vs.SelectChoice(dlg, 200 + i, (1 + names.index(cur)) if cur in names else 0, True)
        elif item == 1:
            for i, (key, _label, _t) in enumerate(CLASS_PARTS):
                r = vs.GetSelectedChoiceInfo(dlg, 200 + i, 0)
                idx = r[0] if isinstance(r, tuple) else r
                if isinstance(idx, int) and 1 <= idx <= len(names):
                    result[key] = names[idx - 1]
        return item

    if vs.RunLayoutDialog(dlg, handler) != 1:
        return None
    return result


# Site footing depth: one minimum for every pile in the file (a geotech report saying
# all footings 900 deep). Kept as the default value of a small record format in the
# file, so it travels with the drawing. Blank or 0: none (0.6.1, Ian)
SITE_REC = 'Pile Tool Settings'
SITE_FIELD = 'MinFootingDepth'


def site_min_depth():
    """The file's minimum footing depth in mm, or 0."""
    try:
        h = vs.GetObject(SITE_REC)
        if not h:
            return 0.0
        txt = str(vs.GetRField(h, SITE_REC, SITE_FIELD) or '').strip()
        v = float(txt) if txt else 0.0
        return v if v > 0 else 0.0
    except Exception:
        return 0.0


def _setting(field):
    """A field of the file's 'Pile Tool Settings' record format, as text ('' if none)."""
    try:
        h = vs.GetObject(SITE_REC)
        return str(vs.GetRField(h, SITE_REC, field) or '').strip() if h else ''
    except Exception:
        return ''


def _set_setting(field, txt):
    h = vs.GetObject(SITE_REC)
    has = False
    if h:
        try:
            has = any(vs.GetFldName(h, i) == field for i in range(1, vs.NumFields(h) + 1))
        except Exception:
            has = field == SITE_FIELD
    if not has:
        vs.NewField(SITE_REC, field, txt, 4, 0)             # 4 = text
        h = vs.GetObject(SITE_REC)
    if h:
        vs.SetRField(h, SITE_REC, field, txt)


def set_site_min_depth(value_mm):
    _set_setting(SITE_FIELD, '%g' % value_mm if value_mm > 0 else '')


# File settings (0.11.0, Ian): Text and Classes for every pile in the file, kept in the same
# record as the site depth. A pile's own Font, sizes and classes override them (blank: the
# file's), set for the selected piles in the lower half of Settings...
FILE_CLASSES = 'ClassSet'
FILE_FIELDS = TEXT_PARAMS + (FILE_CLASSES, 'FootingFill')
# The results shown in Settings... for the selected piles (Object Info keeps Checks), and the
# types each is shown for (None: all)
RESULT_ROWS = (('PileLength', 'Pile Length', None),
               ('FootingInfo', 'Footing', (ORDINARY, BRACED, ANCHOR)),
               ('Concrete', 'Concrete m³ (total)', (ORDINARY, BRACED, ANCHOR)),
               ('BracingUnits', 'Bracing Units', (BRACED, ANCHOR, CANTILEVER)),
               ('Brace', 'Brace', (BRACED,)),
               ('Fixing', 'Fixing', (BRACED, ANCHOR, CANTILEVER)))   # the rest: ordinary fixing
VARIES = '(varies)'
# The file's classes before Settings... last changed them: a pile still in one of those
# moves to the new class on its redraw (draw_object)
_prev_classes = {}


def file_settings():
    """The file's Settings... values as text ('' for none)."""
    return {f: _setting(f) for f in FILE_FIELDS}


def _size_text(txt):
    v = _size(txt)
    return '%g' % v if v else ''


def _common(pluginName, piles, field, clean):
    """The selected piles' value of field, cleaned, or VARIES when they differ."""
    vals = {clean(read_str(pluginName, h, field)) for h in piles}
    if len(vals) > 1:
        return VARIES
    return vals.pop() if vals else ''


def _results(pluginName, piles):
    """(label, value) for Settings...' Results: the rows the selected piles' types have, each
    the piles' common value or VARIES; the concrete added up."""
    types = {pile_type(read_str(pluginName, h, 'PileType')) for h in piles}
    out = []
    for field, label, only in RESULT_ROWS:
        if only is not None and not (types & set(only)):
            continue
        if field == 'Concrete':
            total = 0.0
            for h in piles:
                try:
                    total += float(read_str(pluginName, h, field) or 0)
                except ValueError:
                    pass
            out.append((label, '%.3f' % total))
        else:
            out.append((label, _common(pluginName, piles, field, lambda t: str(t or '').strip())))
    return out


def _item_text(dlg, item):
    r = vs.GetItemText(dlg, item)
    return str(r[-1] if isinstance(r, tuple) else r).strip()


def settings_dialog(pluginName):
    """Settings...: what is set once for the file (site footing depth, text, classes), and the
    selected piles' own text and classes over it. OK redraws every pile."""
    piles = _selected_piles(pluginName)
    fs = file_settings()
    site = site_min_depth()
    has_text = set(TEXT_PARAMS) <= param_names(pluginName)
    own = {}
    if piles:
        own = {'FontName': _common(pluginName, piles, 'FontName', font_name),
               'LabelSize': _common(pluginName, piles, 'LabelSize', _size_text),
               'GuideSize': _common(pluginName, piles, 'GuideSize', _size_text),
               'ClassSet': _common(pluginName, piles, 'ClassSet',
                                   lambda t: format_class_set(parse_class_set(t)))}
    file_cs = parse_class_set(fs.get(FILE_CLASSES, ''))
    state = {}

    dlg = vs.CreateLayout('Pile Tool Settings', False, 'OK', 'Cancel')
    vs.CreateGroupBox(dlg, 50, 'This file: every pile', True)
    rows = ((10, 'Site Footing Depth (mm):', 11, '%g' % site if site else ''),
            (12, 'Font:', 13, font_name(fs.get('FontName'))),
            (14, 'Label Size (pt):', 15, _size_text(fs.get('LabelSize'))),
            (16, 'Guide Size (pt):', 17, _size_text(fs.get('GuideSize'))))
    for lid, label, eid, value in rows:
        vs.CreateStaticText(dlg, lid, label, 24)
        vs.CreateEditText(dlg, eid, value, 24)
    vs.CreatePushButton(dlg, 18, 'Classes...')
    vs.CreateCheckBox(dlg, 20, 'Fill footings in plan (3D always takes the class fill)')
    vs.CreateStaticText(dlg, 19, 'Site depth: the least footing depth for every pile (a geotech '
                        'report). Blank: none, the file\'s font, 8 and 6 pt, the office classes.', 60)
    has_fill = 'FootingFill' in param_names(pluginName)
    own_fill = bool(piles) and all(read_bool(pluginName, h, 'FootingFill') for h in piles)
    results = _results(pluginName, piles) if piles else []
    if piles:
        vs.CreateGroupBox(dlg, 60, 'Selected piles (%d): their own, over the file\'s' % len(piles),
                          True)
        prow = ((30, 'Font:', 31, own['FontName']),
                (32, 'Label Size (pt):', 33, own['LabelSize']),
                (34, 'Guide Size (pt):', 35, own['GuideSize']))
        for lid, label, eid, value in prow:
            vs.CreateStaticText(dlg, lid, label, 24)
            vs.CreateEditText(dlg, eid, value, 24)
        vs.CreatePushButton(dlg, 36, 'Classes...')
        vs.CreateCheckBox(dlg, 38, 'Fill their footings in plan, whatever the file says')
        vs.CreateStaticText(dlg, 37, 'Blank: the file\'s. %s: the piles differ; left as each '
                            'has it unless you change it.' % VARIES, 60)
        if results:
            vs.CreateGroupBox(dlg, 70, 'Results: selected piles', True)
            for i, (label, value) in enumerate(results):
                vs.CreateStaticText(dlg, 71 + 2 * i, label + ':', 24)
                vs.CreateStaticText(dlg, 72 + 2 * i, value, 40)

    vs.SetFirstLayoutItem(dlg, 50)
    vs.SetFirstGroupItem(dlg, 50, 10)
    above = 10
    for lid, _label, eid, _v in rows:
        if lid != 10:
            vs.SetBelowItem(dlg, above, lid, 0, 0)
        vs.SetRightItem(dlg, lid, eid, 0, 0)
        above = lid
    vs.SetBelowItem(dlg, above, 18, 0, 0)
    vs.SetBelowItem(dlg, 18, 20, 0, 0)
    vs.SetBelowItem(dlg, 20, 19, 0, 0)
    if piles:
        vs.SetBelowItem(dlg, 50, 60, 0, 1)
        vs.SetFirstGroupItem(dlg, 60, 30)
        above = 30
        for lid, _label, eid, _v in prow:
            if lid != 30:
                vs.SetBelowItem(dlg, above, lid, 0, 0)
            vs.SetRightItem(dlg, lid, eid, 0, 0)
            above = lid
        vs.SetBelowItem(dlg, above, 36, 0, 0)
        vs.SetBelowItem(dlg, 36, 38, 0, 0)
        vs.SetBelowItem(dlg, 38, 37, 0, 0)
        vs.AlignItemEdge(dlg, 50, 1, 800, 0)
        vs.AlignItemEdge(dlg, 60, 1, 800, 0)
        if results:
            vs.SetBelowItem(dlg, 60, 70, 0, 1)
            vs.SetFirstGroupItem(dlg, 70, 71)
            for i in range(len(results)):
                if i:
                    vs.SetBelowItem(dlg, 69 + 2 * i, 71 + 2 * i, 0, 0)
                vs.SetRightItem(dlg, 71 + 2 * i, 72 + 2 * i, 0, 0)
            vs.AlignItemEdge(dlg, 70, 1, 800, 0)

    office = {k: t for k, _l, t in CLASS_PARTS}

    def file_classes():
        got = class_picker('Pile Tool Classes: this file', state.get('file_cs', file_cs),
                           {k: 'Office (%s)' % office[k] for k in office},
                           'Office: the office class, Proposed or Existing as each pile\'s '
                           'Status says. A class picked here is used as it is.')
        if got is not None:
            state['file_cs'] = got

    def pile_classes():
        base = state.get('file_cs', file_cs)
        cur = state.get('pile_cs')
        if cur is None:
            cur = parse_class_set(own['ClassSet']) if own['ClassSet'] != VARIES else {}
        got = class_picker('Pile Tool Classes: selected piles', cur,
                           {k: 'As the file (%s)' % (base.get(k) or office[k]) for k in office},
                           'As the file: the class Settings sets for this file. A class '
                           'picked here is used for the selected piles only.')
        if got is not None:
            state['pile_cs'] = got

    def handler(item, data):
        if item == 12255:
            vs.SetBooleanItem(dlg, 20, fs.get('FootingFill') == 'True')
            if piles:
                vs.SetBooleanItem(dlg, 38, own_fill)
                if not has_fill:
                    vs.EnableItem(dlg, 38, False)
            if piles and not has_text:
                for e in (31, 33, 35):
                    vs.EnableItem(dlg, e, False)
        elif item == 18:
            file_classes()
        elif item == 36:
            pile_classes()
        elif item == 1:
            for e in (11, 13, 15, 17) + ((31, 33, 35) if piles else ()):
                state[e] = _item_text(dlg, e)
            state[20] = bool(vs.GetBooleanItem(dlg, 20))
            if piles:
                state[38] = bool(vs.GetBooleanItem(dlg, 38))
        return item

    if vs.RunLayoutDialog(dlg, handler) != 1:
        return
    bad = []
    try:
        depth = max(float(state[11]), 0.0) if state[11] else 0.0
    except ValueError:
        bad.append(state[11])
    for e in (15, 17, 33, 35):
        t = state.get(e, '')
        if t and t != VARIES:
            try:
                float(t)
            except ValueError:
                bad.append(t)
    if bad:
        vs.AlrtDialog('%s: "%s" is not a number; nothing changed.' % (TOOL_FOLDER, bad[0]))
        return

    set_site_min_depth(depth)
    _set_setting('FontName', font_name(state[13]))
    _set_setting('LabelSize', _size_text(state[15]))
    _set_setting('GuideSize', _size_text(state[17]))
    _set_setting('FootingFill', 'True' if state.get(20) else '')
    if 'file_cs' in state:
        _prev_classes.clear()
        _prev_classes.update(file_cs)
        _set_setting(FILE_CLASSES, format_class_set(state['file_cs']))
    if piles:
        changes = {}
        if has_text:
            for field, e, clean in (('FontName', 31, font_name), ('LabelSize', 33, _size_text),
                                    ('GuideSize', 35, _size_text)):
                t = state.get(e, '')
                if t != VARIES and clean(t) != own[field]:
                    changes[field] = clean(t) if field == 'FontName' else (clean(t) or '0')
        if 'pile_cs' in state:
            changes['ClassSet'] = format_class_set(state['pile_cs'])
        # changed only when ticked or unticked: unticked can mean the piles differ
        if has_fill and state.get(38, own_fill) != own_fill:
            changes['FootingFill'] = 'True' if state[38] else 'False'
        for h in piles:
            for field, value in changes.items():
                set_field(pluginName, h, field, value)
    for h in _all_piles(pluginName):
        vs.ResetObject(h)


# Number Piles...: names the selected piles, by grid (A1, A2 ... B1: rows lettered from the
# top, columns numbered from the left) or in order (P1, P2 ... row by row from the top
# left). The name is the object's Name, so it shows on the pile and in a worksheet (0.7.0)
NUMBER_GRID, NUMBER_ORDER = 'Grid', 'Order'
NUMBER_TOL_MM = 300.0           # piles closer than this across (up and down) share a row (column)
ROW_LETTERS = 'ABCDEFGHJKLMNPQRSTUVWXYZ'        # no I or O, as drawing grids
NUMBER_DEFAULT_PREFIX = {NUMBER_GRID: '', NUMBER_ORDER: 'P'}


def row_letter(i):
    """0 A, 1 B ... 23 Z, 24 AA, 25 AB ..."""
    n = len(ROW_LETTERS)
    out = ''
    i += 1
    while i > 0:
        i, r = divmod(i - 1, n)
        out = ROW_LETTERS[r] + out
    return out


def _clusters(values, tol):
    """Each value's group index: sorted values a gap of more than tol apart start a new
    group; group 0 holds the smallest."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    out = [0] * len(values)
    group, last = -1, None
    for i in order:
        if last is None or values[i] - last > tol:
            group += 1
        out[i] = group
        last = values[i]
    return out


def pile_order(points, tol):
    """Indices row by row from the top (largest Y), left to right in each row, and each
    point's row."""
    rows = _clusters([-y for _x, y in points], tol)
    return sorted(range(len(points)), key=lambda i: (rows[i], points[i][0])), rows


def pile_names(points, scheme, prefix='', start=1, tol=300.0):
    """Names for piles at points (x, y): Grid gives row letter + column number (A1, B3 ...),
    columns shared by every row; Order gives prefix + number, row by row."""
    order, rows = pile_order(points, tol)
    names = [''] * len(points)
    if scheme == NUMBER_GRID:
        cols = _clusters([x for x, _y in points], tol)
        for i in range(len(points)):
            names[i] = '%s%s%d' % (prefix, row_letter(rows[i]), start + cols[i])
    else:
        for k, i in enumerate(order):
            names[i] = '%s%d' % (prefix, start + k)
    return names


def _next_number(names, prefix):
    """1 more than the highest prefix+number among names (prefix P: P12 gives 13), or 1."""
    high = 0
    for n in names:
        if n.startswith(prefix) and n[len(prefix):].isdigit():
            high = max(high, int(n[len(prefix):]))
    return high + 1


def _dialog_text(dlg, item):
    r = vs.GetItemText(dlg, item)
    return str(r[-1] if isinstance(r, tuple) else r).strip()


def number_piles_dialog(pluginName):
    piles = [h for h in _selected_piles(pluginName) if _pile_xy(h)]
    if not piles:
        return
    scheme = _setting('NumberScheme')
    scheme = scheme if scheme in (NUMBER_GRID, NUMBER_ORDER) else NUMBER_GRID
    prefix = _setting('NumberPrefix') if _setting('NumberScheme') else NUMBER_DEFAULT_PREFIX[scheme]
    schemes = [(NUMBER_GRID, 'Grid: A1, A2 ... B1 (rows from the top, columns from the left)'),
               (NUMBER_ORDER, 'In order: P1, P2 ... (row by row from the top left)')]
    dlg = vs.CreateLayout('Number Piles', False, 'OK', 'Cancel')
    vs.CreateStaticText(dlg, 10, 'Number:', 10)
    vs.CreatePullDownMenu(dlg, 11, 56)
    vs.CreateStaticText(dlg, 12, 'Prefix:', 10)
    vs.CreateEditText(dlg, 13, prefix, 10)
    vs.CreateStaticText(dlg, 14, 'Start at:', 10)
    vs.CreateEditText(dlg, 15, '1', 10)
    vs.CreateCheckBox(dlg, 16, 'Leave piles already named as they are')
    vs.CreateStaticText(dlg, 17, '%d pile%s selected. Piles within %g of each other share a row '
                        '(or column); rows skip I and O.'
                        % (len(piles), '' if len(piles) == 1 else 's', NUMBER_TOL_MM), -1)
    vs.SetFirstLayoutItem(dlg, 10)
    vs.SetRightItem(dlg, 10, 11, 0, 0)
    vs.SetBelowItem(dlg, 10, 12, 0, 0)
    vs.SetRightItem(dlg, 12, 13, 0, 0)
    vs.SetBelowItem(dlg, 12, 14, 0, 0)
    vs.SetRightItem(dlg, 14, 15, 0, 0)
    vs.SetBelowItem(dlg, 14, 16, 0, 0)
    vs.SetBelowItem(dlg, 16, 17, 0, 1)
    result = {}

    def picked():
        r = vs.GetSelectedChoiceInfo(dlg, 11, 0)
        idx = r[0] if isinstance(r, tuple) else r
        return schemes[idx][0] if isinstance(idx, int) and 0 <= idx < len(schemes) else NUMBER_GRID

    def handler(item, data):
        if item == 12255:
            for j, (_key, text) in enumerate(schemes):
                vs.AddChoice(dlg, 11, text, j)
            vs.SelectChoice(dlg, 11, [k for k, _t in schemes].index(scheme), True)
        elif item == 11:
            # A prefix still at the other scheme's default follows the scheme
            now = picked()
            if _dialog_text(dlg, 13) in NUMBER_DEFAULT_PREFIX.values():
                vs.SetItemText(dlg, 13, NUMBER_DEFAULT_PREFIX[now])
        elif item == 1:
            result['scheme'] = picked()
            result['prefix'] = _dialog_text(dlg, 13)
            result['start'] = _dialog_text(dlg, 15)
            r = vs.GetBooleanItem(dlg, 16)
            result['keep'] = bool(r[-1] if isinstance(r, tuple) else r)
        return item

    if vs.RunLayoutDialog(dlg, handler) != 1:
        return
    try:
        start = int(float(result.get('start') or 1))
    except ValueError:
        vs.AlrtDialog('%s: "%s" is not a number; nothing changed.' % (TOOL_FOLDER, result['start']))
        return
    number_piles(pluginName, piles, result['scheme'], result['prefix'], start, result['keep'])
    _set_setting('NumberScheme', result['scheme'])
    _set_setting('NumberPrefix', result['prefix'])


def number_piles(pluginName, piles, scheme, prefix, start, keep):
    points = [_pile_xy(h) for h in piles]
    tol = NUMBER_TOL_MM * _mm()
    current = [_object_name(h) for h in piles]
    if keep and scheme == NUMBER_ORDER:
        # The unnamed piles carry on after the highest number already used
        todo = [i for i in pile_order(points, tol)[0] if not current[i]]
        first = max(start, _next_number([_object_name(h) for h in _all_piles(pluginName)], prefix))
        names = {i: '%s%d' % (prefix, first + k) for k, i in enumerate(todo)}
    else:
        allNames = pile_names(points, scheme, prefix, start, tol)
        names = {i: allNames[i] for i in range(len(piles)) if not (keep and current[i])}
        for i in names:
            if current[i]:
                vs.SetName(piles[i], '')        # free the old names first (A1 to A2 ...)
    taken = []
    for i in sorted(names):
        h, name = piles[i], names[i]
        other = vs.GetObject(name)
        if other and other != h:
            taken.append(name)
            continue
        vs.SetName(h, name)
        vs.ResetObject(h)
    for i in range(len(piles)):
        if i not in names or names[i] in taken:
            vs.ResetObject(piles[i])
    if taken:
        vs.AlrtDialog('%s: %d name%s already used by something else in the file, so %s left '
                      'unnamed: %s.' % (TOOL_FOLDER, len(taken), '' if len(taken) == 1 else 's',
                                        'that pile was' if len(taken) == 1 else 'those piles were',
                                        ', '.join(taken[:12]) + (' ...' if len(taken) > 12 else '')))


# --------------------------------------------------------------------------
# Object Info palette layout (as the other tools: headings, labels, About)
# --------------------------------------------------------------------------

# Vectorworks plug-in events and Object Info properties
kWidgetButton = 12
kWidgetSeparator = 100
kEvInit = 5
kEvButton = 35
kEvReset = 3
kEvWidgetPrep = 41
kEvAddState = 44
kEvEditPluginStyle = 60
kObjXPropAcceptStates = 18
kObjectEventHandled = -8
kObjectEditPluginStyleByDefault = -10   # reply: use the default style dialog
kObjXPropHasUIOverride = 8
kObjXHasCustomWidgetVisibilities = 12
kObjXSupportsStyles = 49
kObjPropWidgetGroupMode = 81
kWidgetGroupAutomatic = 2
kRefreshID = 1001                       # Refresh Selected
REFRESH_ALL_ID = 3001
ABOUT_WEB_ID = 3002
ABOUT_UPDATE_ID = 3101
GROUND_FROM_ID = 3201                   # Ground from Surface
BEARER_FROM_ID = 3202                   # Bearer from Member
BRACE_TOP_FROM_ID = 3203                # Brace Top from Member
# 3204 was Classes... and 3205 Site Footing Depth...: both in Settings... from 0.11.0
NUMBER_ID = 3206                        # Number Piles... (names the selected piles)
# 3207 was Pile Schedule (0.8.0): the worksheet now comes in the template (0.10.0, Ian)
SETTINGS_ID = 3208                      # Settings... (file text, classes, site depth; 0.11.0)

# 0.11.0 (Ian, after the UI review): Text off Object Info into Settings...; Checks first in
# Results; the brace's result moved to Results; Number Piles... beside Refresh (it works on
# the selection, not this pile); labels kept short so the column doesn't jump
LAYOUT = [
    ('Pile', ['PileType', 'Classes', 'Label', 'Shape', 'PileSize']),
    ('Heights', ['TopHeight', 'GroundHeight']),
    ('Brace', ['BraceTarget', 'BraceTop', 'BraceSize', 'BraceFlip']),
    ('Footing', ['FootingShape', 'FootingSize', 'Buried', 'FootingThickness', 'FootingDepth']),
    ('Driven', ['Soil', 'DrivenDepth']),
    # The other results and Fill in Plan show in Settings... (Ian, 0.11.0); worksheets read
    # them as before
    ('Results', ['State']),
    ('About', ['Version']),
]
# Classes is shown as Status (Proposed / Existing), as Truss: it was beside a Classes... button
LABELS = {'PileType': 'Pile Type', 'Classes': 'Status', 'Label': 'Label',
          'Shape': 'Pile Shape', 'PileSize': 'Pile Size',
          'TopHeight': 'Bearer', 'GroundHeight': 'Ground',
          'FootingShape': 'Footing Shape', 'FootingSize': 'Footing Size',
          'Buried': 'Buried Footing', 'FootingThickness': 'Thickness',
          'FootingDepth': 'Footing Depth', 'Soil': 'Soil',
          'DrivenDepth': 'Driven Depth', 'PileLength': 'Pile Length',
          'FootingInfo': 'Footing', 'BracingUnits': 'Bracing Units', 'Fixing': 'Fixing',
          'State': 'Checks', 'Version': 'Version', 'Concrete': 'Concrete m³',
          'Brace': 'Brace', 'BraceFlip': 'Other Side', 'BraceTarget': 'Brace To',
          'BraceTop': 'Brace Top', 'BraceSize': 'Brace Size',
          'FontName': 'Font', 'LabelSize': 'Label Size (pt)', 'GuideSize': 'Guide Size (pt)',
          'FootingFill': 'Fill in Plan'}
READ_ONLY = ('PileLength', 'FootingInfo', 'Concrete', 'BracingUnits', 'Brace', 'Fixing',
             'State', 'Version')

WIDGET_BASE = 1100      # 1001 is Refresh Selected
HEADING_BASE = 2000
# Fixed widget IDs: only ever add to the end of these lists
WIDGET_IDS = ['PileType', 'Classes', 'Label', 'Shape', 'PileSize', 'TopHeight', 'GroundHeight',
              'FootingThickness', 'FootingShape', 'FootingSize', 'FootingDepth', 'Soil', 'DrivenDepth',
              'PileLength', 'FootingInfo', 'BracingUnits', 'Fixing', 'State', 'Version',
              'Buried', 'Concrete', 'Brace', 'BraceFlip', 'BraceTarget', 'BraceTop', 'BraceSize',
              'FontName', 'LabelSize', 'GuideSize', 'FootingFill']
HEADING_IDS = ['Pile', 'Heights', 'Footing', 'Driven', 'Results', 'About', 'Brace', 'Text']


def _widget_ids():
    out = []
    for heading, names in LAYOUT:
        hid = HEADING_BASE + HEADING_IDS.index(heading)
        out.append((hid, heading, [(WIDGET_BASE + WIDGET_IDS.index(n), n) for n in names]))
    return out


def init_layout():
    vs.SetObjPropVS(kObjXPropHasUIOverride, True)
    vs.SetObjPropVS(kObjXHasCustomWidgetVisibilities, True)
    vs.SetObjPropCharVS(kObjPropWidgetGroupMode, chr(kWidgetGroupAutomatic))
    for hid, heading, params in _widget_ids():
        vs.vsoAddWidget(hid, kWidgetSeparator, heading)
        vs.vsoWidgetSetIndLvl(hid, 0)
        for wid, name in params:
            if vs.vsoAddParamWidget(wid, name, LABELS.get(name, '')):
                vs.vsoWidgetSetIndLvl(wid, 1)
        if heading == 'Pile':
            vs.vsoAddWidget(SETTINGS_ID, kWidgetButton, 'Settings...')
            vs.vsoWidgetSetIndLvl(SETTINGS_ID, 1)
        if heading == 'Brace':
            vs.vsoAddWidget(BRACE_TOP_FROM_ID, kWidgetButton, 'Brace Top from Member')
            vs.vsoWidgetSetIndLvl(BRACE_TOP_FROM_ID, 1)
        if heading == 'Heights':
            vs.vsoAddWidget(BEARER_FROM_ID, kWidgetButton, 'Bearer from Member')
            vs.vsoWidgetSetIndLvl(BEARER_FROM_ID, 1)
            vs.vsoAddWidget(GROUND_FROM_ID, kWidgetButton, 'Ground from Surface')
            vs.vsoWidgetSetIndLvl(GROUND_FROM_ID, 1)
        if heading == 'Results':
            # One refresh (0.11.0, Ian): piles redraw themselves; this is for after an update
            vs.vsoAddWidget(REFRESH_ALL_ID, kWidgetButton, 'Refresh All')
            vs.vsoWidgetSetIndLvl(REFRESH_ALL_ID, 1)
            vs.vsoAddWidget(NUMBER_ID, kWidgetButton, 'Number Piles...')
            vs.vsoWidgetSetIndLvl(NUMBER_ID, 1)
        if heading == 'About':
            vs.vsoAddWidget(ABOUT_WEB_ID, kWidgetButton, WEBSITE)
            vs.vsoWidgetSetIndLvl(ABOUT_WEB_ID, 1)
            vs.vsoAddWidget(ABOUT_UPDATE_ID, kWidgetButton, 'Check for updates...')
            vs.vsoWidgetSetIndLvl(ABOUT_UPDATE_ID, 1)
    vs.SetObjPropVS(kObjXSupportsStyles, True)
    try:
        # State events: a moved pile is redrawn, so a brace to or from it follows (as HTB)
        vs.SetObjPropVS(kObjXPropAcceptStates, True)
    except Exception as e:
        _log('state events', repr(e))


BRACE_FIELDS = {'Brace', 'BraceFlip', 'BraceTarget', 'BraceTop', 'BraceSize'}


def hidden_widgets(ptype, buried=False, toMember=False):
    """Fields a Pile Type doesn't use: driven piles have no footing, the rest aren't driven;
    the thickness shows only with Footing Below Ground (otherwise it is the depth); Brace
    Top only for a brace to a bearer or joist."""
    if ptype != BRACED:
        brace = set(BRACE_FIELDS)
    else:
        brace = set() if toMember else {'BraceTop'}
    if ptype in DRIVEN_TYPES:
        return {'FootingShape', 'FootingSize', 'Buried', 'FootingThickness', 'FootingDepth',
                'FootingFill',
                'Concrete'} | brace
    return {'Soil', 'DrivenDepth'} | (set() if buried else {'FootingThickness'}) | brace


_params = {}


def param_names(rec):
    """The parameters the plug-in has (the optional Text ones may not be there yet)."""
    if rec not in _params:
        try:
            fmt = vs.GetObject(rec)
            _params[rec] = {vs.GetFldName(fmt, i) for i in range(1, vs.NumFields(fmt) + 1)}
        except Exception:
            _params[rec] = set(REQUIRED) | set(OPTIONAL_PARAMS)
    return _params[rec]


def widget_prep(h, rec):
    ptype = pile_type(read_str(rec, h, 'PileType'))
    toMember = brace_target(read_str(rec, h, 'BraceTarget')) == TO_MEMBER
    hidden = hidden_widgets(ptype, read_bool(rec, h, 'Buried'), toMember)
    hidden |= set(OPTIONAL_PARAMS) - param_names(rec)
    for hid, heading, params in _widget_ids():
        names = [n for _w, n in params]
        vs.vsoWidgetSetVisible(hid, any(n not in hidden for n in names))
        for wid, name in params:
            vs.vsoWidgetSetVisible(wid, name not in hidden)
            vs.vsoWidgetSetEnable(wid, name not in READ_ONLY)
    vs.vsoWidgetSetVisible(BRACE_TOP_FROM_ID, ptype == BRACED and toMember)
    vs.vsoSetEventResult(kObjectEventHandled)


# Plug-in styles: a style is a pile specification (P1, P2 ...: type, size, footing, mark),
# By Style. Heights, Classes and the results stay with each pile (By Instance).
STYLE_PARAMS = ('PileType', 'Shape', 'PileSize', 'Label', 'FootingShape', 'FootingSize',
                'Buried', 'FootingThickness', 'FootingDepth', 'Soil', 'DrivenDepth', 'ClassSet',
                'FootingFill')
kByInstance, kByStyle = 0, 1


def _style_def(h):
    try:
        name = vs.GetPluginStyle(h)
    except Exception:
        return None
    if not name:
        return None
    return vs.GetObject(name) or None


def ensure_style_map(h):
    """First use of a style: STYLE_PARAMS By Style, the rest By Instance. A style whose
    TopHeight is already By Instance has been set up: left alone."""
    sd = _style_def(h)
    if not sd:
        return
    try:
        if vs.GetParamStyleType(sd, 'TopHeight') == kByInstance:
            return
        vs.SetAllStyleParams(sd, kByInstance)
        for name in STYLE_PARAMS:
            try:
                vs.SetParamStyleType(sd, name, kByStyle)
            except Exception:
                pass
    except Exception:
        pass


# shared begin common
# --- Common helpers ---------------------------------------------------------
# Logging, units, classes, and the About buttons (website, updates). Uses the
# tool's DEBUG_LOG, TOOL_FOLDER, VERSION and WEBSITE, set at the top of the file.


def _log(*parts):
    """With DEBUG_LOG on, a line in tool_debug.log next to this file (testing)."""
    if not DEBUG_LOG:
        return
    try:
        import os
        import time
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tool_debug.log')
        with open(path, 'a', encoding='utf-8') as f:
            f.write('%s %s\n' % (time.strftime('%H:%M:%S'), ' '.join(str(p) for p in parts)))
    except Exception:
        pass


# A redraw that fails: logged, the object marked, and one alert per session.
_reset_errors = []


def _reset_failed(label):
    """Call from an except block round a redraw. With DEBUG_LOG on the error is
    raised so Vectorworks shows it (testing). Otherwise the object gets a
    locus at its insertion point (shows on screen, does not print) so it can
    still be found and selected, and the first failure in a session says so,
    instead of a Python error for every object in a mass reset."""
    import traceback
    _log('reset failed on', label, traceback.format_exc())
    if DEBUG_LOG:
        raise
    try:
        vs.Locus(0, 0)
    except Exception:
        pass
    _reset_errors.append(label)
    if len(_reset_errors) == 1:
        vs.AlrtDialog('%s %s: an object could not be drawn and is marked with a locus. '
                      'Please report it at %s/issues, with what you were doing.'
                      % (TOOL_FOLDER, VERSION, WEBSITE))


def _mm():
    """Document units per millimetre (1.0 in a mm file, 1/25.4 in an inch file)."""
    try:
        upi = vs.GetPrefReal(152)
    except Exception:
        upi = 0
    return upi / 25.4 if upi and upi > 0 else 1.0


# Classes share Vectorworks' one list of names with layers, symbols, styles
# and other named objects: a class can't be made with a name already in use.
def _class_name_taken(name):
    """True if a layer, symbol, style or other object that isn't a class has
    this name, so no class can be made with it and nothing should go in it."""
    try:
        if not name or vs.Name2Index(name) == 0:
            return False
        o = vs.GetObject(name)
        return bool(o) and vs.GetTypeN(o) != 94
    except Exception:
        return False


def _new_class(name):
    """Make the class, putting the user's active class back even on an error.
    False, and nothing made, if the name is taken by something else."""
    if _class_name_taken(name):
        _log('class name taken by another object', repr(name))
        return False
    active = vs.ActiveClass()
    try:
        vs.NameClass(name)
    finally:
        vs.NameClass(active)
    return True


def _set_class(h, name):
    """vs.SetClass, skipped when the name belongs to something that isn't a class."""
    if not _class_name_taken(name):
        vs.SetClass(h, name)


def _close_rgb(got, want):
    try:
        got = tuple(int(x) for x in got)[:3]
    except Exception:
        return False
    return len(got) == 3 and all(abs(g - w) <= 257 for g, w in zip(got, want))


def _set_class_colour(fn, get_fn, name, rgb):
    """Class pen / fill colour (rgb 0-65535), checked by reading it back:
    the Python call form varies, and a wrong one can set another colour
    without an error (Planting Tool 0.3.1 made a class white). Falls back
    to a colour index."""
    for args in ((name, rgb), (name,) + rgb):
        try:
            getattr(vs, fn)(*args)
            if _close_rgb(getattr(vs, get_fn)(name), rgb):
                return True
        except Exception:
            continue
    try:
        index = vs.RGBToColorIndex(rgb)
        index = index[-1] if isinstance(index, (tuple, list)) else index
        getattr(vs, fn)(name, index)
        return _close_rgb(getattr(vs, get_fn)(name), rgb)
    except Exception as e:
        _log(fn, name, 'colour not set', repr(e))
        return False


def open_url(url):
    """Windows' own opener first, the browser module only if that fails, the
    address in an alert as a last resort. (Trying the browser module first,
    then Windows when it said it hadn't, could open the page twice.)"""
    try:
        import os
        os.startfile(url)               # Windows
        return
    except Exception:
        pass
    try:
        import webbrowser
        if webbrowser.open(url):
            return
    except Exception:
        pass
    vs.AlrtDialog(url)


_web_opened = [0.0]


def open_website():
    """About button: the repo, opened once. A second click within 3 seconds is
    ignored, in case Vectorworks sends the click twice."""
    import time
    now = time.time()
    if now - _web_opened[0] < 3.0:
        return
    _web_opened[0] = now
    open_url('https://' + WEBSITE)


# About: check GitHub for a newer version.
# versions.json at the repo root lists each tool's latest version:
# {"Comment Tool": {"version": "0.22.4", "date": "2026-11-08"}, ...}
VERSIONS_URL = 'https://raw.githubusercontent.com/itchyNZL/parallel-tools/main/versions.json'
RELEASES_URL = 'https://github.com/itchyNZL/parallel-tools/releases'


def _version_tuple(v):
    out = []
    for part in str(v).strip().split('.'):
        digits = ''.join(ch for ch in part if ch.isdigit())
        out.append(int(digits) if digits else 0)
    return tuple(out)


def latest_version():
    """(version, date) of this tool on GitHub, or None if it can't be read
    (no internet, or the tool isn't listed yet)."""
    try:
        import json
        import urllib.request
        req = urllib.request.Request(VERSIONS_URL, headers={'User-Agent': 'parallel-tools'})
        with urllib.request.urlopen(req, timeout=3) as r:
            data = json.loads(r.read().decode('utf-8'))
        entry = data.get(TOOL_FOLDER) or {}
        if entry.get('version'):
            return str(entry['version']), str(entry.get('date', ''))
    except Exception:
        pass
    return None


def check_updates():
    """Check for updates button: compares VERSION with GitHub's versions.json."""
    found = latest_version()
    if found is None:
        vs.AlrtDialog('%s %s: could not check for updates (no internet connection, or '
                      'the tool is not on GitHub yet).' % (TOOL_FOLDER, VERSION))
        return
    latest, date = found
    if _version_tuple(latest) <= _version_tuple(VERSION):
        vs.AlrtDialog('%s %s is up to date.' % (TOOL_FOLDER, VERSION))
        return
    when = ' (%s)' % date if date else ''
    if vs.YNDialog('%s %s%s is available. You have %s.\n\nOpen the download page?'
                   % (TOOL_FOLDER, latest, when, VERSION)):
        open_url(RELEASES_URL)
# shared end common


kMovedReset, kRotatedReset = 1, 2      # object states (vsoStateGet, from 0: 0 created, 3 parameter changed)


def moved_or_turned(objH):
    """True if the object's states say it was moved or rotated (True if they can't be read,
    so a move still redraws)."""
    try:
        return bool(vs.vsoStateGet(objH, kMovedReset) or vs.vsoStateGet(objH, kRotatedReset))
    except Exception as e:
        _log('state get', repr(e))
        return True


def run():
    try:
        theEvent, theData = vs.vsoGetEventInfo()
    except Exception:
        theEvent, theData = 0, 0

    if theEvent == kEvInit:
        init_layout()
    elif theEvent == kEvAddState:
        # Moved, rotated ...: Vectorworks doesn't redraw a moved point object, so it is
        # redrawn here, and its draw redraws the piles its braces link (as HTB)
        ok, objName, objH, _rec, _wall = vs.GetCustomObjectInfo()
        if ok and objH:
            try:
                vs.vsoSetEventResult(vs.vsoStateAddCurrent(objH, theData))
            except Exception as e:
                _log('add state', repr(e))
            # Only for a move or turn: Vectorworks redraws after a parameter change itself, and
            # this reset drew every changed pile twice (0.9.0)
            if moved_or_turned(objH):
                try:
                    vs.ResetObject(objH)
                except Exception as e:
                    _log('reset after state', repr(e))
    elif theEvent in (kEvReset, 0):
        # 0: the shell isn't event-based; it still draws (no custom Object Info)
        try:
            draw_object()
        except Exception:
            _reset_failed('')
        # The states are for this draw only: cleared, or a pile once moved reads as moved
        # at every later change
        try:
            ok, _n, objH, _r, _w = vs.GetCustomObjectInfo()
            if ok and objH:
                vs.vsoStateClear(objH)
        except Exception as e:
            _log('state clear', repr(e))
    else:
        ok, objName, objH, _rec, _wall = vs.GetCustomObjectInfo()
        if not ok or not objH:
            return
        pluginName = get_plugin_name(objName)
        if theEvent == kEvWidgetPrep:
            widget_prep(objH, pluginName)
        elif theEvent == kEvEditPluginStyle:
            vs.vsoSetEventResult(kObjectEditPluginStyleByDefault)
        elif theEvent == kEvButton:
            if theData == kRefreshID:
                refresh(pluginName, True)
            elif theData == REFRESH_ALL_ID:
                refresh(pluginName, False)
            elif theData == GROUND_FROM_ID:
                set_heights_from_model(pluginName, 'ground')
            elif theData == BEARER_FROM_ID:
                set_heights_from_model(pluginName, 'bearer')
            elif theData == BRACE_TOP_FROM_ID:
                brace_top_from_model(pluginName)
            elif theData == SETTINGS_ID:
                settings_dialog(pluginName)
            elif theData == NUMBER_ID:
                number_piles_dialog(pluginName)
            elif theData == ABOUT_WEB_ID:
                open_website()
            elif theData == ABOUT_UPDATE_ID:
                check_updates()



# --- Pile tool (the .vst): what its clicks make ----------------------------
# 0.11.0: the object's own tool showed Vectorworks' default spanner with every parameter
# (AutoFor, BraceTo, ClassSet ...); this tool places piles with a Style pull-down, as the
# other tools
TOOL_OBJECT = 'Pile Tool'
TOOL_NAME = 'Pile'
# vstSetPtBehavior 2: two clicks (as HTB)
TOOL_MODES = (('', 2, 'Click the pile centre, then a point along the bearer (the same point: square to the page)'),)
# tool bar pull-down: (label, field, choices; the first until one is picked)
TOOL_PULLDOWNS = (('Type:', 'PileType', PILE_TYPES),)
# the spanner: (field, label, 'num' / 'text' / choices)
TOOL_DEFAULTS = tuple((f, LABELS[f], kind) for f, kind in (
    ('Shape', ('Square', 'Round')),
    ('PileSize', 'num'),
    ('TopHeight', 'num'),
    ('GroundHeight', 'num'),
    ('FootingShape', ('Square', 'Round')),
    ('FootingSize', 'num'),
    ('Classes', ('Proposed', 'Existing')),
))


def tool_complete(mode, pts, h):
    """A pile at the first click, turned towards the second (unturned if they are the same
    point). Its first draw fills in the type's footing (autofill)."""
    if not pts:
        return
    (x0, y0), (x1, y1) = pts[0], pts[-1]
    rot = math.degrees(math.atan2(y1 - y0, x1 - x0)) if math.hypot(x1 - x0, y1 - y0) > 1e-6 else 0.0
    styled_new(new_point_object(x0, y0, rot))


# shared begin drawing-tool
# --- Drawing tool (the .vst) ----------------------------------------------
# The object's own tool shows only the spanner, never a Style list, so this
# tool places the object instead, with a Style pull-down on the tool bar (as
# Comment and Revision). Vectorworks collects the clicks and draws the preview
# (vstSetPtBehavior); the tool turns them into an object and gives it the
# chosen style. The spanner sets the values new objects start with; the tool's
# own pull-downs (e.g. HTB's Side) set one of them from the tool bar.
#
# Set up for each tool above this block:
#   TOOL_OBJECT     the object's name (its plug-in and record name)
#   TOOL_NAME       the drawing tool's name, for messages
#   TOOL_MODES      ((icon, vstSetPtBehavior, help text), ...); radio buttons if more than one
#   TOOL_PULLDOWNS  ((label, field, choices), ...): tool bar pull-downs that set a field
#   TOOL_DEFAULTS   ((field, label, 'num' / 'text' / choices), ...): the spanner's
#                   Default Settings window; () for none
#   tool_complete(mode, pts, h)  makes the object from the clicks; the block
#                   deletes the tool's own object h afterwards
# and optionally:
#   TOOL_FIRST_MODE the mode before one has been picked (default 1)
#   tool_spanner()  the tool's own spanner dialog, instead of Default Settings
# The tool's choices are kept in <tool object>_prefs.json beside Vectorworks'
# own settings; saving merges into the file, so a tool's own preferences can
# share it. Event numbers: Vectorworks SDK. Logs with _log (common block).

kToolSetUp = 3
kToolMode = 7
kToolComplete = 104
UNSTYLED = '<Unstyled>'
PREFS_ICON = 'Vectorworks/ModeViewBar/Options.svg'
AS_PLUGIN = '(as the plug-in)'

# Kept while Vectorworks has this module loaded (the loader stub caches it).
# A tool may keep its own entries here too.
_tool = {'mode': 1, 'styles': [UNSTYLED]}

def _tool_prefs_path():
    import os
    base = os.environ.get('APPDATA') or os.path.expanduser('~')
    name = TOOL_OBJECT.lower().replace(' ', '_') + '_prefs.json'
    return os.path.join(base, 'Nemetschek', 'Vectorworks', name)


def load_tool_prefs():
    """{'Style': '', 'Mode': 0, 'Defaults': {field: value}}, remembered per
    user between sessions. Mode 0: none picked yet."""
    import json
    prefs = {'Style': '', 'Mode': 0, 'Defaults': {}}
    try:
        with open(_tool_prefs_path(), encoding='utf-8') as f:
            saved = json.load(f)
        for k in prefs:
            if k in saved:
                prefs[k] = saved[k]
    except Exception:
        pass
    if not isinstance(prefs.get('Defaults'), dict):
        prefs['Defaults'] = {}
    return prefs


def save_tool_prefs(prefs):
    """Merged into the file, keeping anything else in it (Comment and
    Revision keep their own preferences in the same file)."""
    import json
    import os
    path = _tool_prefs_path()
    try:
        with open(path, encoding='utf-8') as f:
            saved = json.load(f)
        if not isinstance(saved, dict):
            saved = {}
    except Exception:
        saved = {}
    saved.update(prefs)
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(saved, f, indent=1)
    except Exception:
        pass


def plugin_styles():
    """Names of this object's plug-in styles in the file: symbol definitions
    whose object is a TOOL_OBJECT."""
    names = []
    try:
        list_id, n = vs.BuildResourceList(16, 0, '')
    except Exception:
        return names
    for i in range(1, n + 1):
        try:
            name = vs.GetNameFromResourceList(list_id, i)
            sd = vs.GetObject(name)
            obj = vs.FInSymDef(sd) if sd else None
            while obj:
                if vs.GetTypeN(obj) == 86:
                    rec = vs.GetParametricRecord(obj)
                    if rec and vs.GetName(rec) == TOOL_OBJECT:
                        names.append(name)
                    break
                obj = vs.NextObj(obj)
        except Exception:
            continue
    return sorted(names, key=str.lower)


def _style_group():
    # mode groups are numbered in the order added: the radio modes, Style, the
    # tool's own pull-downs (TOOL_PULLDOWNS), then the spanner
    return 2 if len(TOOL_MODES) > 1 else 1


def _pulldown_group(k):
    return _style_group() + 1 + k


def _prefs_group():
    return _style_group() + 1 + len(TOOL_PULLDOWNS)


def menu_pick(msg2, n):
    """The item picked in a tool bar pull-down, counted from 0, or None.
    Vectorworks sends (item shown before << 16) | item picked, both counted
    from 0, and vstSetPDMenuSel counts from 0 too (HTB tool log, 2026-11-08:
    North, the first item, came as 0 and was ignored, and every other pick
    saved the item above it)."""
    if isinstance(msg2, int) and msg2 >= 0:
        i = msg2 & 0xFFFF
        if i < n:
            return i
    return None


def _style_menu():
    styles = [UNSTYLED] + plugin_styles()
    _tool['styles'] = styles
    current = str(load_tool_prefs().get('Style', '')).strip() or UNSTYLED
    vs.vstAddPDMenuMode('Style:')
    for name in styles:
        vs.vstAddPDMenuItem(_style_group(), name)
    vs.vstSetPDMenuSel(_style_group(), styles.index(current) if current in styles else 0)


def _style_chosen(msg2):
    styles = _tool.get('styles') or [UNSTYLED]
    if len(styles) < 2:
        # A new release of this file reloads it mid-session and the list
        # is lost, while Vectorworks keeps the menu: rebuild it as
        # _style_menu did.
        styles = [UNSTYLED] + plugin_styles()
    i = menu_pick(msg2, len(styles))
    if i is not None:
        name = styles[i]
        prefs = load_tool_prefs()
        prefs['Style'] = '' if name == UNSTYLED else name
        save_tool_prefs(prefs)
        _log('style', repr(name))


def tool_defaults():
    """The values new objects start with: the spanner's, and each tool bar
    pull-down's (its first choice until one is picked)."""
    d = dict(load_tool_prefs()['Defaults'])
    for _label, field, choices in TOOL_PULLDOWNS:
        if d.get(field) not in choices:
            d[field] = choices[0]
    return d


def _save_defaults(changes):
    prefs = load_tool_prefs()
    d = dict(prefs['Defaults'])
    for field, value in changes.items():
        if value == '':
            d.pop(field, None)
        else:
            d[field] = value
    prefs['Defaults'] = d
    save_tool_prefs(prefs)


def _pulldown_menus():
    current = tool_defaults()
    for k, (label, field, choices) in enumerate(TOOL_PULLDOWNS):
        g = _pulldown_group(k)
        vs.vstAddPDMenuMode(label)
        for c in choices:
            vs.vstAddPDMenuItem(g, c)
        vs.vstSetPDMenuSel(g, choices.index(current[field]))


def _pulldown_chosen(k, msg2):
    _label, field, choices = TOOL_PULLDOWNS[k]
    i = menu_pick(msg2, len(choices))
    if i is not None:
        _save_defaults({field: choices[i]})
        _log('pull-down', field, '=', choices[i])


def _spanner():
    """What the spanner opens: the tool's own tool_spanner() if it has one,
    otherwise Default Settings when TOOL_DEFAULTS is set, otherwise None (no
    spanner)."""
    own = globals().get('tool_spanner')
    if callable(own):
        return own
    return defaults_dialog if TOOL_DEFAULTS else None


def defaults_dialog():
    """The spanner: what new objects start with. Blank or AS_PLUGIN leaves the
    plug-in's own default; a style's own values still win."""
    if not TOOL_DEFAULTS:
        return
    d = dict(load_tool_prefs()['Defaults'])
    dlg = vs.CreateLayout('%s Default Settings' % TOOL_NAME, False, 'OK', 'Cancel')
    n = len(TOOL_DEFAULTS)
    for i, (field, label, kind) in enumerate(TOOL_DEFAULTS):
        vs.CreateStaticText(dlg, 100 + i, label + ':', 24)
        if isinstance(kind, (tuple, list)):
            vs.CreatePullDownMenu(dlg, 200 + i, 18)
        else:
            vs.CreateEditText(dlg, 200 + i, str(d.get(field, '')), 18)
    vs.CreateStaticText(dlg, 99, "Blank: the plug-in's own default. A style's own values still win.", -1)
    vs.SetFirstLayoutItem(dlg, 100)
    for i in range(n):
        vs.SetRightItem(dlg, 100 + i, 200 + i, 0, 0)
        if i:
            vs.SetBelowItem(dlg, 99 + i, 100 + i, 0, 0)
    vs.SetBelowItem(dlg, 99 + n, 99, 0, 1)
    result = {}

    def options(kind):
        return [AS_PLUGIN] + list(kind)

    def handler(item, data):
        if item == 12255:
            for i, (field, _label, kind) in enumerate(TOOL_DEFAULTS):
                if isinstance(kind, (tuple, list)):
                    opts = options(kind)
                    for j, o in enumerate(opts):
                        vs.AddChoice(dlg, 200 + i, o, j)
                    cur = str(d.get(field, ''))
                    vs.SelectChoice(dlg, 200 + i, opts.index(cur) if cur in opts else 0, True)
        elif item == 1:
            for i, (field, _label, kind) in enumerate(TOOL_DEFAULTS):
                if isinstance(kind, (tuple, list)):
                    opts = options(kind)
                    r = vs.GetSelectedChoiceInfo(dlg, 200 + i, 0)
                    idx = r[0] if isinstance(r, tuple) else r
                    v = opts[idx] if isinstance(idx, int) and 0 <= idx < len(opts) else AS_PLUGIN
                    result[field] = '' if v == AS_PLUGIN else v
                else:
                    txt = vs.GetItemText(dlg, 200 + i).strip()
                    if txt and kind == 'num':
                        ok, num = vs.ValidNumStr(txt)
                        txt = ('%.6f' % num).rstrip('0').rstrip('.') if ok else ''
                    result[field] = txt
        return item

    if vs.RunLayoutDialog(dlg, handler) == 1:
        _save_defaults(result)
        _log('defaults', load_tool_prefs()['Defaults'])


def _tool_mode():
    try:
        v = int(vs.vstGetModeValue(1))
        if 1 <= v <= len(TOOL_MODES):
            _tool['mode'] = v
    except Exception:
        pass
    return _tool['mode']


def _apply_mode(mode):
    _icon, behaviour, help_text = TOOL_MODES[mode - 1]
    vs.vstSetPtBehavior(behaviour)
    vs.vstSetHelpString(help_text)


def _origin_shift():
    """On a sheet layer Vectorworks places what a script creates shifted by
    the file's user origin less the sheet layer's own origin (Comment Tool
    0.20.8); (0, 0) on a design layer."""
    try:
        r = vs.GetSheetLayerUserOrigin(vs.ActLayer())
    except Exception:
        r = None
    if not (r and r[0]):
        return 0.0, 0.0
    dx = dy = 0.0
    for fn in ('GetOriginInDocUnits', 'GetOrigin'):
        try:
            x, y = getattr(vs, fn)()[:2]
            dx, dy = float(x), float(y)
            break
        except Exception:
            continue
    return dx - float(r[1]), dy - float(r[2])


def _clicked_points():
    """Every point clicked with the tool, shifted back by _origin_shift, with
    repeats (a double-click) dropped."""
    pts = []
    try:
        n = int(vs.vstNumPts())
    except Exception:
        n = 0
    sx, sy = _origin_shift()
    for i in range(n):
        try:
            r = vs.vstGetPt2D(i, True)
        except Exception:
            continue
        nums = [v for v in (r if isinstance(r, tuple) else ()) if isinstance(v, float)]
        if len(nums) >= 2:
            q = (nums[0] - sx, nums[1] - sy)
            if not pts or math.hypot(q[0] - pts[-1][0], q[1] - pts[-1][1]) > 1e-9:
                pts.append(q)
    return pts


def _tool_object_points(h):
    """Outline points of the object Vectorworks drew for the tool (freehand)."""
    pts = []
    tmp = None
    try:
        tmp = vs.ConvertToPolygon(h, 32)            # a new polygon; h is kept
        if tmp:
            pts = [tuple(vs.GetPolyPt(tmp, i)) for i in range(1, vs.GetVertNum(tmp) + 1)]
    except Exception:
        pass
    finally:
        if tmp and tmp != h:
            try:
                vs.DelObject(tmp)
            except Exception:
                pass
    if len(pts) > 2 and math.hypot(pts[0][0] - pts[-1][0], pts[0][1] - pts[-1][1]) < 1e-9:
        pts.pop()
    return pts


def styled_new(obj):
    """The tool's defaults and chosen style onto a new object, then its first
    reset. The style comes second, so its own values win."""
    if not obj:
        return obj
    for field, value in tool_defaults().items():
        try:
            vs.SetRField(obj, TOOL_OBJECT, field, str(value))
        except Exception:
            pass
    apply_tool_style(obj, str(load_tool_prefs().get('Style', '')).strip())
    vs.ResetObject(obj)
    return obj


def apply_tool_style(obj, style):
    """The style onto a new object: named, its By Style list set on first
    use, then its By Style values copied across. SetPluginStyle only names
    the style: the object keeps the plug-in's defaults until the style is
    chosen again in Object Info (Planting 0.11.0: a Plants style drew a
    Band), so the values are copied before the first redraw."""
    if not (obj and style):
        return
    try:
        ok = vs.SetPluginStyle(obj, style)
        _log('style', repr(style), ok)
        if ok is False:
            return
        ensure_style_map(obj)
        _copy_style_values(obj, style)
    except Exception:
        import traceback
        _log(traceback.format_exc())


def _style_object(style):
    """The style's symbol definition and the plug-in object inside it."""
    sd = vs.GetObject(style)
    obj = vs.FInSymDef(sd) if sd else None
    while obj:
        if vs.GetTypeN(obj) == 86:
            return sd, obj
        obj = vs.NextObj(obj)
    return sd, None


def _copy_style_values(obj, style):
    """The style's By Style values onto obj."""
    sd, src = _style_object(style)
    if not src:
        _log('style', repr(style), 'has no plug-in object')
        return
    fmt = vs.GetObject(TOOL_OBJECT)
    copied = 0
    for i in range(1, vs.NumFields(fmt) + 1):
        name = vs.GetFldName(fmt, i)
        try:
            if vs.GetParamStyleType(sd, name) != 1:     # 1: By Style
                continue
            value = vs.GetRField(src, TOOL_OBJECT, name)
            if vs.GetRField(obj, TOOL_OBJECT, name) != value:
                vs.SetRField(obj, TOOL_OBJECT, name, value)
                copied += 1
        except Exception:
            continue
    _log('style', repr(style), 'values copied', copied)


def new_point_object(x, y, rot):
    """A new point or linear TOOL_OBJECT at (x, y) turned rot degrees."""
    for args in (((x, y), rot, False), (x, y, rot, False)):
        try:
            h = vs.CreateCustomObjectN(TOOL_OBJECT, *args)
            _log('CreateCustomObjectN', TOOL_OBJECT, args, '->', h)
            if h:
                return h
        except Exception as e:
            _log('CreateCustomObjectN', args, 'failed', repr(e))
            continue
    return None


def new_path_object(pts, closed):
    """A new path TOOL_OBJECT on the polyline (open) or polygon (closed) pts."""
    if closed:
        vs.ClosePoly()
    else:
        vs.OpenPoly()
    vs.BeginPoly()
    for x, y in pts:
        vs.AddPoint(x, y)
    vs.EndPoly()
    poly = vs.LNewObj()
    obj = None
    for nil in (None, vs.Handle(0) if hasattr(vs, 'Handle') else None):
        try:
            obj = vs.CreateCustomObjectPath(TOOL_OBJECT, poly, nil)
            break
        except Exception:
            continue
    # the drawn shape: removed if it was copied rather than used as the path
    try:
        parent = vs.GetParent(poly)
        used = obj and vs.GetCustomObjectPath(obj) == poly
        if parent and vs.GetTypeN(parent) == 31 and not used:
            vs.DelObject(poly)
    except Exception:
        pass
    return obj


def _complete():
    mode = _tool_mode()
    h = None
    try:
        h = vs.vstGetToolObject()
    except Exception:
        pass
    pts = _clicked_points()
    _log('complete mode', mode, 'tool object', h, 'clicked', pts)
    try:
        tool_complete(mode, pts, h)
    except Exception:
        import traceback
        _log(traceback.format_exc())
    finally:
        if h:
            try:
                vs.DelObject(h)
            except Exception:
                pass


def run_tool():
    try:
        info = vs.vstGetEventInfo()
        event, msg1, msg2 = info
    except Exception as e:
        info, event, msg1, msg2 = repr(e), 0, 0, 0
    _log('event', info)
    try:
        _run_tool(event, msg1, msg2)
    except Exception:
        import traceback
        _log(traceback.format_exc())


def _run_tool(event, msg1, msg2):
    if event == 0:
        vs.AlrtDialog('The %s tool needs to be event-enabled.\r\r'
                      'Tools > Plug-ins > Plug-in Manager, select %s, Edit... > '
                      'Properties, tick the event-enabled / event-based option, OK, '
                      'then restart Vectorworks.' % (TOOL_NAME, TOOL_NAME))
        return
    if event == kToolSetUp:
        try:
            m = int(load_tool_prefs().get('Mode', 0))
        except Exception:
            m = 0
        _tool['mode'] = m if 1 <= m <= len(TOOL_MODES) else globals().get('TOOL_FIRST_MODE', 1)
        if len(TOOL_MODES) > 1:
            icons = [icon for icon, _b, _h in TOOL_MODES]
            vs.AddRadioMode(_tool['mode'], len(icons), *(icons + [''] * (6 - len(icons))))
        try:
            _style_menu()
            _pulldown_menus()
        except Exception:
            import traceback
            _log(traceback.format_exc())
        if _spanner():
            vs.AddButtonMode(PREFS_ICON)
        _apply_mode(_tool['mode'])
        _log('setup done, mode', _tool['mode'], 'styles', _tool.get('styles'))
    elif event == kToolMode:
        if msg1 == _style_group():
            _style_chosen(msg2)
        elif msg1 == _prefs_group() and _spanner():
            _spanner()()
        elif _style_group() < msg1 < _prefs_group():
            _pulldown_chosen(msg1 - _style_group() - 1, msg2)
        else:
            mode = _tool_mode()
            _apply_mode(mode)
            prefs = load_tool_prefs()
            prefs['Mode'] = mode
            save_tool_prefs(prefs)
    elif event == kToolComplete:
        _complete()
# shared end drawing-tool
