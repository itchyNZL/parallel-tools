# Pile Tool: design brief

The first brief, 2026-12-06; built to 0.6.0 the same day (see Decisions at the end, and DEVLOG).
Based on NZS 3604:2011 section 6, BRANZ Bulletin 560
(Pile foundations) and the MiTek NZ On-site Guide 2024 (Lumberlok pile fixings, pages
42 to 45), plus the office's current pile details and plan.

## What it is

One point object per pile (the ground is rarely flat under timber piles, so every pile
has its own ground level and length). It draws the pile, its footing and, for a braced
pile, the brace, in 2D and 3D, all from two heights:

- **Bearer** (TopHeight): top of pile, above the layer elevation (what the bearer sits on).
- **Ground** (GroundHeight): cleared ground level at the pile, above the layer elevation.
  One ground level is enough (finished ground is taken as the same).

Heights work like a wall's top and bottom bounds rather than with 3D handles (a point
object's control points are plan only: the Plug-in Manager's Control Point type has X and Y,
no Z, checked 2026-12-06; a structural member's 3D handles come from it
being a built-in linear object). A 3D move is folded into both heights (0.12.0): the
pile's Z is added to Top and Ground and the object goes back to Z 0. Top is an offset from the layer elevation. Ground is either
typed, or taken from a surface below the pile: a site model, 3D polygon, roof face or
floor. Taking it from a surface is a one-off button (the pile stores the height it found),
because a pile is not told when the surface under it changes. The plan: duplicate the
surface, convert the copy to 3D polygons, find the polygon under the pile and read the
height of its plane at the pile, take the highest, delete the copy. To be tested on each
object type.

Everything else follows: footing bottom = CGL less Footing Depth; footing top = bottom plus
Footing Thickness (0.2.0: thickness and depth are separate, as NZS 3604 6.4.5.3 and 6.4.5.4
are); pile bottom = footing bottom plus 100 (concrete under the pile); pile length = top less pile bottom. Changing
the ground leaves the top where it is, so "send to surface, then check the top" works.

The bearer stays a framing member on top (a separate object). Joists, jack studs and
concrete piles are out of scope.

## Parameters (first cut)

| Group | Parameter | Notes |
|---|---|---|
| Pile | Pile Type | Ordinary, Braced, Anchor, Driven, Cantilever (driven) |
| | Classes | Proposed or Existing (sets the class names only; not called Phase, as Vectorworks has its own phasing) |
| | Material | Timber for now; Screw Pile later |
| | Shape | Square or Round |
| | Size | 125 default; 150, 200 (laminated) or any value |
| | Label | the tag. Blank = automatic: none for ordinary, BP for braced, AP for anchor. Anything typed (P1, P2 ... from an engineer) overrides it |
| Heights | Top Height | above layer elevation |
| | Ground Height | CGL, above layer elevation; typed, or set by Ground from Surface |
| Footing | Footing Shape | Square (default) or Round |
| | Footing Size | 400 default |
| | Footing Thickness | the concrete. Defaults by type: Ordinary 200, Braced 450, Anchor 900 |
| | Footing Depth | bottom below CGL; default the thickness (not under 200); deeper for good ground (the office P1 is 1000) |
| Driven | Soil | Gravel or Other (sets minimum driven depth 900 / 1200) |
| | Driven Depth | below CGL; no footing drawn |
| Brace (braced only) | Brace To | Pile (linked), Bearer, Joist |
| | Brace end | control point: drag onto another braced pile to link, or place under the bearer or joist |
| | Brace Size | Auto (100 x 75 to 3 m, 100 x 100 to 5 m) or fixed |
| Read only | Pile Length, Bracing Units (wind / EQ), Fixing, State (OK or what fails) | written to the record so a worksheet or Data Tag can use them later |

Buttons in Object Info (built 0.4.0; a mixed selection of piles and a surface shows no
Object Info buttons, so the surfaces are found, not selected):
- **Ground from Surface**: each selected pile's Ground from the highest surface under it
  below its bearer (site model, 3D polygon, mesh, roof face, floor, slab). Piles with no
  surface under them are left as they were and counted.
- **Bearer from Member**: each selected pile's Bearer from the lowest member underside over
  it above its ground (structural or framing member, extrude).
- **Refresh Selected / Refresh All**, as in HTB.

## Braced pile linking (like HTB)

Built 0.5.0: Brace End is ControlPoint02; lower bolt 200, upper bolt 100 below the top;
refusals as below except the right-angle rule for a second brace at a bottom (a pile has
one Brace End, so it owns one brace). One brace per top: first come keeps it.


Each braced pile has a lower bolt (200 to 300 above CGL) and an upper bolt (90 to 150 below
the top). Drag the Brace end control point onto another braced pile: on reset the object
finds the braced pile under the control point, stores its UUID, and draws the brace from
its own lower bolt to the other pile's upper bolt. Moving or re-heighting either pile
redraws the other, as HTB redraws its Side.

The link is refused (no brace drawn, a warning in plan and in State) when:
- the brace slope is outside 10 to 45 degrees,
- the brace is longer than 5 m,
- the other pile already has a brace at its top (only one brace per pile top),
- a second brace at the bottom is not at right angles to the first,
- the pile's height above CGL is less than 3 x the lower bolt height.

Brace To Bearer or Joist is unlinked: the control point gives the brace top in plan, the
upper bolt height is the pile top plus a typed offset, the slope minimum drops to 6
degrees, and the top must be within 200 of the pile (along the bearer or joist); for a joist,
within 150 of the brace line in plan.

## Checks (State field, and a warning beside the pile in plan)

- Pile top at least 150 above ground (300 needs a DPC under that, not modelled: Ian, 0.2.0).
- Height above CGL no more than: Ordinary and Braced 3.0 m (timber); Anchor 600 to the
  highest fixing; Cantilever 1.2 m; Driven 2.7 m gravel, 2.4 m other soils.
- Driven pile length no more than 3.6 m; driven depth at least 900 / 1200.
- Footing thickness at least the type minimum (200 / 450 / 900); depth at least the thickness
  and 200; braced and anchor footing at least 350 square or 400 round.
- Minimum pile size 125 square or 140 round.
- Cantilever piles: no pile within a 6 m strip more than twice the height of another
  (a later check: needs all the piles).

## Fixings (MiTek, filled into the Fixing field; from 0.8.0 the capacity only, see Decisions)

- Ordinary: Lumberlok Ordinary Pile Fixing (OPF): 2 wire dogs and 2 skew nails, stainless.
- Cantilever: 6 kN pile fixing pack (6KN, or 6KNH stainless).
- Braced and Anchor: 12 kN pile fixing pack (12KN, or 12KNH stainless). Joists over 150
  deep need solid blocking over the pile.
- Stainless within 600 of the ground; the State can say which pack follows from the heights.

## Graphics and classes

| Part | Class | Plan | 3D |
|---|---|---|---|
| Ordinary, driven, cantilever pile | Framing-Proposed-Pile Ordinary | filled square or circle (orange) | extrude |
| Braced pile | Framing-Proposed-Pile Braced | filled square or circle (red) | extrude |
| Anchor pile | Framing-Proposed-Pile Anchor (new) | filled square or circle (own colour) | extrude |
| Footing | Structural-Proposed-Pile Footing | dashed square or circle | box or cylinder |
| Brace | Framing-Proposed-Brace | line between the fixings | 100 x 75 / 100 x 100 member, bolt to bolt |
| Mark, brace arrow, warnings | Notes-Foundations | mark beside the pile; a BRACE arrow pointing up the brace (as on the current plans) | none |

Existing piles use the same names with Existing for Proposed (Framing-Existing-Pile
Ordinary ...). Classes are made if the file hasn't got them; the look comes from the class.

## Build order

1. 0.1.0: Ordinary pile, square or round, footing, heights, checks, mark, 2D and 3D.
2. 0.2.0: Anchor and driven / cantilever piles, Ground from Surface.
3. 0.3.0: Braced piles linked pile to pile.
4. 0.4.0: Brace to bearer or joist.
5. Later: screw piles and steel braces (Material and Brace Material settings; the rules and
   sizes come from the supplier, not NZS 3604). Keep the code so a material is a table of
   sizes and checks, not a rewrite.

Files, following the other tools: `Pile Tool\pile_tool.py`, `Pile Tool.vso` (point object,
loader stub, made in the Plug-in Manager by Ian), README, CHANGELOG, DEVLOG.

## Decisions (Ian, 2026-12-06, 0.6.0)

- Two braces at a pile bottom don't happen: the right-angle rule is dropped (a pile has one Brace End).
- Cantilever group check (6 m strip, twice the height): dropped; the office doesn't normally use cantilever piles.
- DPC under 300: not checked or noted.
- Joist blocking: the tool can't see the joists, so the Fixing field carries a note and the designer draws the blocking with the joists.
- Brace to bearer or joist: Brace To pop-up; the top bolt is Brace Top above this pile's top (typed, or Brace Top from Member at the Brace End); 6 to 45 degrees; the "within 200 of the pile along the bearer" rule isn't checked (the tool can't tell which way the bearer runs).
- Brace size: Auto, with an override; an override too small for the length gives CHECK but the brace is still drawn.
- LOW / HIGH are part of the foundation notes and plot (Notes-Foundations); CHECK and guide lines are Non Plot (Notes-Foundations Guides, as Planting Tool's Landscape-Plant Guides).
- Classes...: each part's class can be changed per object (or style), like a window's Attributes but by class only.
- Still to come: a pile schedule (worksheet), a styles / spanner / UX review against the other tools.

## Decisions (Ian, 2026-12-06, 0.6.1, after the test floor)

- Footing defaults: Ordinary 200 thick, 450 deep (buried); Braced 450 / 450; Anchor 900 / 900. The NZS 3604 minimums stay the checks.
- Ground from Surface rounds to the nearest 10.
- Pile ID: the object's Name, centred on the pile and sized to fit, non plot. The tool doesn't number piles (yet).
- LOW / HIGH are non plot (Ian corrected 0.6.0): the arrow says which end is high, and it plots.
- Site Footing Depth... (built 0.6.1): one minimum footing depth per file, kept as the default value of a 'Pile Tool Settings' record format in the drawing. It raises each footing's depth (not its thickness when buried), CHECK when a depth is under it, and clearing it puts depths still at the site value back to the type default.
- Pile numbering (0.7.0): a Number Piles... button names the selected piles, Grid (A1 ..., rows from the top, no I or O) or In order (P1 ...), with prefix, start and keep-named options. Still the object's Name, so typing one stays possible.
- Fixing (0.8.0): capacity only (Ordinary pile fixing, 6 kN, 12 kN pile fixing). No product, stainless or blocking note: picking the fixing is the designer's, not the tool's.
- Pile schedule (0.8.0): a Pile Schedule button makes a live database worksheet (one row per pile, sorted by Name, count and total concrete under it).
- Speed (0.9.0): a parameter change draws a pile once (the move handler redraws only a move or turn), and linked piles are redrawn only when something they read of this one changes.
- Brace ends (0.9.0, Ian): cut plumb, flush with the far face of each post; the high end trimmed level with the other pile's top.
- Convert on attach (0.9.0, Ian): a Brace End dropped on a pile that isn't braced asks to make it braced.
- Text (0.9.0, Ian): Font, Label Size and Guide Size, optional parameters as in Revision and Comment.
- Pile schedule (0.10.0, Ian): no button; the worksheet comes with the office template so it can be customised per job.
- Pile tool (0.11.0, Ian): a .vst like the other tools, with Style and Type on the tool bar and a Default Settings spanner, so the internal parameters never show.
- Settings... (0.11.0, Ian): Site Footing Depth, text and classes are set once for the file, and a pile can override text and classes (blank: the file's). Object Info keeps what changes pile to pile.
- Footing fill (0.10.0, Ian): one class, made with a fill so footings are solid in 3D; Fill Footing in Plan (off by default) decides whether plan shows that fill.
