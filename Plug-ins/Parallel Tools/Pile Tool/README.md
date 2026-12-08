# Pile Tool

One timber pile and its footing for Vectorworks, as one point object, after NZS 3604:2011 section 6. Set the bearer and ground levels at the pile, and the footing, pile length, checks, bracing units and fixing follow.

By Ian Thrush / Parallel Architecture NZ. MIT licence, see [LICENSE.md](LICENSE.md). Installing: see the [main README](https://github.com/itchyNZL/parallel-tools#installing).

Why it works the way it does: [DESIGN.md](DESIGN.md).

## What it does

- **One object per pile,** because the ground is rarely flat under timber piles.
- **Two heights, both above the layer elevation:** Bearer (the top of the pile, what the bearer sits on) and Ground (cleared ground level at the pile). The footing bottom is the ground less Footing Depth, the concrete is Footing Thickness up from there, the pile stands on 100 of concrete, and the pile length follows. Changing the ground leaves the bearer where it is. Moving a pile in 3D (Move 3D, or Z in Object Info) moves both heights with it, and the pile goes back to Z 0.
- **Pile types:** Ordinary, Braced, Anchor, Driven, Cantilever (driven). The type sets the class, the label, the footing thickness minimum, the height limits, the bracing units and the fixing.
- **Checks:** a pile that breaks a rule shows CHECK beside it, and Checks in Object Info says why.
- **Plan and 3D:** the pile filled, the footing outline, the label; in 3D the pile and footing, and a ground line round the pile when the footing is buried below the ground.

## Placing piles

Use the **Pile** tool. Click the pile centre, then a point along the bearer to turn the pile to it (click the same point twice to leave it square to the page).

| Tool bar | What it does |
|---|---|
| **Style** | The pile style (P1, P2 ...) for new piles, or `<Unstyled>`. |
| **Type** | Pile Type for new piles (a chosen style's type still wins). The footing fills in for the type. |
| **Spanner** | Default Settings for new piles: Pile Shape, Pile Size, Bearer, Ground, Footing Shape, Footing Size and Status. Blank or `(as the plug-in)` keeps the plug-in's own default, and a chosen style's values still win. Remembered for each user. |

## Settings

### Pile

| Setting | What it does |
|---|---|
| Pile Type | Ordinary, Braced, Anchor, Driven or Cantilever. |
| Status | Proposed or Existing: picks the class names only. Vectorworks' own phasing is separate and works on the object as usual. |
| Label | Blank shows BP for braced, AP for anchor, nothing for the rest. Type a label (P1, P2 ... from the engineer) to override it. Drag the label's control point to move it (it shows only when there is a label); drag the point back onto the pile centre to put the label beside the footing again. |
| Pile Shape, Pile Size | Square or round; 125 default (150, 200 for laminated, or any size). |
| Name (bottom of Object Info) | The pile's ID, shown centred on the pile (sized to fit) in the non-plot guides class, for finding a pile (A1, B12 ...). Type it, or use Number Piles. |
| Settings... | Site Footing Depth, text and classes for the whole file, and the selected piles' own text and classes: see Settings below. |

**Number Piles...** (under Results) names the selected piles (select them all first). Grid gives A1, A2 ... B1: rows lettered from the top (I and O skipped), columns numbered from the left, the same columns for every row, so a row with a gap reads A1, A3. In order gives P1, P2 ... row by row from the top left. Both take a Prefix and Start at. Piles within 300 of each other across (or up and down) share a row (or column), so a pile between rows gets a letter of its own and the rows below move on one: rename it by hand. Tick Leave piles already named to name only the new ones; in order, they carry on from the highest number. A name used by something else in the file is skipped, and you're told which. The file remembers the scheme and prefix.

### Heights

| Setting | What it does |
|---|---|
| Bearer | Top of the pile (underside of the bearer) above the layer elevation. |
| Ground | Cleared ground level at the pile, above the layer elevation. |
| Bearer from Member | Sets Bearer on each selected pile to the underside of the framing member over it (structural member, framing member or extrude): the lowest one above its ground, so joists over the bearer are passed over. |
| Ground from Surface | Sets Ground on each selected pile from the surface under it (site model, 3D polygon, mesh, roof, roof face, floor, slab or extrude): the highest one below its bearer, so a floor above is passed over. Rounded to the nearest 10. |

Bearer from Member looks over the whole top of the pile, so a pile partly under a joist still finds it. On new piles click Ground from Surface first: a new pile's Ground is 0, and a bearer below that is passed over. Both buttons set the height once: move the member or reshape the site model and click again. They work in plan and 3D views. A pile with nothing over or under it is left as it was, and you're told how many. Ground from Surface looks below the bearer only: where the ground is above the bearer it finds nothing and says so (type the Ground, or fix the model). Only visible layers are looked at. Changing the object's Z doesn't move a pile: its heights come from Bearer and Ground.

### Footing (not for driven piles)

| Setting | What it does |
|---|---|
| Footing Shape, Footing Size | Square or round, 400 default. |
| Buried Footing | Off: the concrete comes up to the ground, and Footing Depth is all you set. On: the footing is buried, and Thickness shows as well (a 200 thick footing 450 deep has backfill over it, and a ground line is drawn round the pile in 3D). |
| Thickness | The concrete (Buried Footing only). Filled in with the type's minimum (NZS 3604 6.4.5.4): Ordinary 200, Braced 450, Anchor 900. |
| Footing Depth | Bottom of the footing below ground: at least the thickness, and 200 (6.4.5.3). Filled in with the office default: Ordinary 450, Braced 450, Anchor 900. |

**Site Footing Depth** (in Settings...) sets a minimum footing depth for every pile in the file, for when a geotech report says, say, all footings 900 deep. Each footing goes to at least that depth (a buried ordinary footing stays 200 thick, deeper down; a braced or anchor footing's concrete comes up to the ground as before), a depth under it gives CHECK, and the file keeps the setting. Clear it and the footings go back to their own defaults; a depth you typed deeper stays.

A new pile gets the office defaults: Ordinary 200 thick, 450 deep (Buried Footing on); Braced 450 / 450; Anchor 900 / 900. Changing the Pile Type moves a value still at the old type's default to the new one, and sets Buried Footing to suit; a value you typed deeper stays. A value typed under the minimum stays too, and CHECK says so.

### Driven (driven and cantilever piles only)

| Setting | What it does |
|---|---|
| Soil | Gravel or Other. |
| Driven Depth | Below CGL. Filled in with the minimum: 900 in gravel, 1200 in other soils. |

### Results (read only, in Settings...)

Object Info shows **Checks**: OK, or what breaks a rule. The rest show in Settings... for the selected piles (the same value, (varies), or for Concrete the total), only the rows their types have. Worksheets read them all as before.

| Result | What it shows |
|---|---|
| Pile Length | Top to the pile bottom. |
| Footing | Size, thickness (min when it is the type minimum) and depth. |
| Concrete m³ | The footing's concrete less the pile standing in it. A plain number, so a worksheet can add it up. |
| Bracing Units | Braced: 160 wind / 120 EQ per braced pair. Anchor: 160 / 120. Cantilever: 70 / 30. |
| Brace | Braced piles: the brace's size, length and slope, "(refused)" if it breaks a rule, or "from the other pile" when another pile's brace reaches this one. |
| Fixing | The bearer to pile fixing capacity NZS 3604 asks for: Ordinary pile fixing (ordinary and driven), 6 kN pile fixing (cantilever), 12 kN pile fixing (braced and anchor). Capacity only: the product, stainless near the ground and any blocking over the pile are for the designer to specify. |

**Refresh All** (under Results) redraws every pile: piles redraw themselves when changed, so it is for after a new version of the tool, or if something looks out of date. **Number Piles...** is beside it.

### Settings

**Settings...** (under Pile) has two halves.

| This file: every pile | |
|---|---|
| Site Footing Depth (mm) | The least footing depth for every pile, from a geotech report: see Footing. Blank: none. |
| Font | The font of the piles' text. Blank: the file's own. |
| Label Size (pt) | The label (BP, AP or what Label says). Blank: 8 pt. |
| Guide Size (pt) | CHECK, LOW / HIGH, the Brace End hint and the most the pile ID grows to. Blank: 6 pt. |
| Classes... | Another class for any part (piles, footings, braces, notes, guides): see Classes. |
| Fill footings in plan | Off (default): footing outlines in plan have no fill, whatever their class. On: plan takes the footing class's fill. 3D always takes the class's fill. |

| Selected piles: their own, over the file's | |
|---|---|
| Font, Label Size, Guide Size | Blank: the file's. Fill one in for piles that need their own. |
| Classes... | Each part As the file, or a class for these piles only. |
| Fill their footings in plan | Fills these piles' footings in plan whatever the file says. |

Under them, **Results** for the selected piles (see Results).

When the selected piles differ, a box shows (varies) and each keeps its own unless you change it. OK redraws every pile. The file keeps its settings, so they travel with the drawing (set them up in your template). The selected piles' text needs the FontName, LabelSize and GuideSize parameters (see the setup below); without them those boxes are greyed.

**Pile schedule:** a worksheet you keep in your template, so it can be changed to suit the job. To make one: a database row with criteria `(PON='Pile Tool')`, sorted by the first column, with Pile (`=N`), Type, Size, Bearer, Ground, Length, Footing, Concrete m³, Bracing Units, Fixing and Checks (the Pile Tool fields), and a row under it with the pile count and total concrete. The examples file (`parallel-tools examples v27.vwx`, see the main README) has one to copy. It keeps itself up to date (Recalculate if it looks stale); a placed copy hides Vectorworks' own column sums unless Show Database Headers is ticked.

## Braces

A braced pile has a Brace End handle beside it (other pile types don't). Drag it onto another braced pile: the brace is drawn from this pile's lower bolt (200 above its ground) to the other pile's upper bolt (100 below its top), beside the piles, in plan and 3D. Both ends are cut plumb, flush with the far face of each post, and the high end's top corner is trimmed level with the other pile's top, so the brace stays clear of the bearer. Tick Other Side to put it on the other side of the piles. In plan it is a dashed line, with an arrow head at its middle pointing up to the high end (it plots, with the label); in 3D a solid member. LOW and HIGH show over the line between the piles (or elsewhere near the ends, clear of the pile labels) on screen only, in the non-plot guides class: the arrow says which end is high. Move or re-height either pile and the brace follows; drag the handle off to unlink it.

A Brace End not yet on a pile has a ring round it, a line back to its pile and "drag onto a braced pile" beside it (non-plot guides class). Drop it on a pile that isn't braced and the tool asks whether to make that pile braced; No leaves the brace refused.

| Setting | What it does |
|---|---|
| Brace To | Pile (above) or Bearer or Joist. |
| Brace Top | Bearer or Joist only: the top bolt's height above this pile's top, 50 default (the middle of a 100 deep bearer). Drag Brace End to where the bolt goes through the bearer or joist. |
| Brace Top from Member | Bearer or Joist only: sets Brace Top to the middle of the lowest framing member at Brace End (structural member, framing member or extrude). |
| Brace Size | Auto (100 x 75 up to 3 m between bolts, 100 x 100 up to 5 m), or 100 x 75 or 100 x 100. A size smaller than the length needs gives CHECK. |
| Other Side | The brace on the other side of the piles. |

A brace is refused (not drawn; CHECK, and a line to the handle) when it slopes outside 10 to 45 degrees (6 to 45 to a bearer or joist), is longer than 5 m, ends on a pile that isn't braced, or the other pile already has a brace at its top (the first one keeps it; the refused one takes over if that one is unlinked). A pile has one Brace End, so one brace starts at its bottom. Every braced pile needs a brace of its own or one reaching it. After deleting a braced pile, Refresh All.

## Checks

- Top above ground: 150 min (6.4.1.1 (a)).
- Top above ground, max: ordinary and braced 3.0 m, anchor 600, cantilever 1.2 m, driven 2.7 m in gravel or 2.4 m in other soils.
- Braced pile at least 600 above ground (3 x the lower brace bolt at 200).
- Pile at least 125 square or 140 round.
- Footing at least the type's thickness, and at least that thickness (and 200) deep; braced and anchor footings at least 350 square or 400 round; footing wider than the pile; the pile bottom below ground.
- Driven: at least the soil's depth; no longer than 3.6 m.

## Classes

Made if the file hasn't got them, set to Use at Creation (a new pile class gets a fill colour, the footing class light grey so footings are solid in 3D (plan stays unfilled unless Settings... says to fill it), the notes classes no fill; an existing class is left as it is: give an older file's footing class a fill for solid footings in 3D). Everything the tool draws takes its line and fill from its class. {Phase} is Proposed or Existing.

| Part | Class |
|---|---|
| Ordinary, driven and cantilever piles | `Framing-{Phase}-Pile Ordinary` |
| Braced piles | `Framing-{Phase}-Pile Braced` |
| Anchor piles | `Framing-{Phase}-Pile Anchor` |
| Footings | `Structural-{Phase}-Pile Footing`: made dashed (the file's own dash, or Vectorworks' ISO-02 Dashed brought in) |
| Braces, 3D | `Framing-{Phase}-Brace`: made filled in the braced pile's colour (an older file's hollow one: give it a fill by hand) |
| Braces, plan line | `Framing-{Phase}-Brace Plan`: made dashed |
| Label, brace arrow head | `Notes-Foundations` |
| CHECK, guide lines, LOW / HIGH and the pile's Name | `Notes-Foundations Guides`: tick Non Plot so they show on screen only |

The object itself goes in its pile class unless you have put it in another class.

Settings... > Classes... picks another class for any of these parts: for the whole file (each part Office, the class above, or a class in the file), and for the selected piles (each part As the file, or a class). A class picked there is used as it is (Status, Proposed or Existing, then changes only the office classes). A style can carry the piles' choice.

## Styles

A style holds a pile specification: Pile Type, shape, size, Label, footing and driven settings (By Style). Heights and Classes stay with each pile. Make one style per engineer's pile type (P1, P2 ...).

## Plug-in Manager setup (Pile Tool.vso)

A point object, event-enabled, Python, named `Pile Tool`, with the script from [vso_stub.py](vso_stub.py). Quickest: duplicate HTB Tool in the Plug-in Manager, rename it Pile Tool, delete its parameters and add these (names exactly, no spaces):

| Name | Type | Default | Choices |
|---|---|---|---|
| PileType | Pop-up | Ordinary | Ordinary, Braced, Anchor, Driven, Cantilever |
| Classes | Pop-up | Proposed | Proposed, Existing |
| Label | Text | (blank) | |
| Shape | Pop-up | Square | Square, Round |
| PileSize | Dimension | 125 | |
| TopHeight | Dimension | 600 | |
| GroundHeight | Dimension | 0 | |
| FootingThickness | Dimension | 0 | |
| FootingShape | Pop-up | Square | Square, Round |
| FootingSize | Dimension | 400 | |
| FootingDepth | Dimension | 0 | |
| Soil | Pop-up | Other | Gravel, Other |
| DrivenDepth | Dimension | 0 | |
| PileLength | Text | (blank) | |
| FootingInfo | Text | (blank) | |
| BracingUnits | Text | (blank) | |
| Fixing | Text | (blank) | |
| Buried | Boolean | False | |
| AutoFor | Text | (blank) | (used by the tool, not shown) |
| ControlPoint01 | Control Point | 0, 0 | alternate name Label Point (makes ControlPoint01X and ControlPoint01Y) |
| Concrete | Number | 0 | |
| Brace | Text | (blank) | |
| BraceTo | Text | (blank) | (used by the tool, not shown) |
| ControlPoint02 | Control Point | 0, 0 | alternate name Brace End |
| BraceFlip | Boolean | False | alternate name Brace Other Side |
| BraceTarget | Pop-up | Pile | Pile, Bearer or Joist (alternate name Brace To) |
| BraceTop | Dimension | 50 | alternate name Brace Top Above Pile |
| BraceSize | Pop-up | Auto | Auto, 100 x 75, 100 x 100 (alternate name Brace Size) |
| ClassSet | Text | (blank) | (used by the tool, not shown) |
| State | Text | (blank) | |
| Version | Text | (blank) | |
| FontName | Text | (blank) | alternate name Font (optional, 0.9.0) |
| LabelSize | Number | 0 | alternate name Label Size (optional, 0.9.0) |
| GuideSize | Number | 0 | alternate name Guide Size (optional, 0.9.0) |
| FootingFill | Boolean | False | alternate name Fill Footing in Plan (optional, 0.10.0) |

Dimension defaults are in mm, in the Metric field only; leave Imperial blank (it shows as 0).

Pick each type with the mouse (2027 doesn't keep a type change otherwise).

## Plug-in Manager setup (Pile.vst)

A tool named `Pile`, Python, event-enabled, no parameters, with the script from [vst_stub.py](vst_stub.py). Duplicate Comment in the Plug-in Manager (a tool made with New can't be event-enabled), name it Pile, set the Tooltip Help (Properties) and paste the script. Put it in the workspace in place of Pile Tool's own tool, which shows Vectorworks' default spanner with every parameter.
