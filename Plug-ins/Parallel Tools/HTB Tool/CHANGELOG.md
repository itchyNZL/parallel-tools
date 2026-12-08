# Changelog

## 0.6.2 (2026-12-08)

- New: **Ground from Surface** button (Object Info, under Point): sets each selected point's Z to the ground under it, to the nearest 10 mm, then redraws its Elevation. Ground is a site model, mesh or 3D polygon on a visible layer; floors and slabs where there's nothing else ([#18](https://github.com/itchyNZL/parallel-tools/issues/18)).
- New: **Ground on placing** in the tool's spanner: each new point drops onto the ground as it's placed.
- New: **Ground RL** and **Ground RL (m)** fields for Data Tags and worksheets: the point's absolute height (its layer's elevation + Z), in mm and as metres to 2 decimals. Use `#HTB Tool#.#Ground RL m#` in a tag instead of `#IPZL#`, which is only the height above the layer. The examples file has a tag for each.
- The plug-in object has two new parameters (`Ground RL`, `Ground RL m`): replace `HTB Tool.vso` as well as the code. Existing points fill them in at their next redraw (Tools > Utilities > Reset All Plug-ins).

## 0.5.4 (2026-11-23)

- Fix: points on different layers linked to each other and shared numbers. Points now link and number only within their own layer ([#10](https://github.com/itchyNZL/parallel-tools/issues/10)).

## 0.5.3 (2026-11-20)

- New: **Unlink (no plane)** tick box: the point draws its marker and profile but no plane, and its neighbours link past it ([#9](https://github.com/itchyNZL/parallel-tools/issues/9)).
- The plug-in object has a new parameter (`Unlink`): replace `HTB Tool.vso` as well as the code.

## 0.5.2 (2026-11-17)

- Fix: Object Info showed N after another side was picked on the tool bar. The field is now **Elevation**, with full names (North, North East ...) ([#4](https://github.com/itchyNZL/parallel-tools/issues/4)).
- Fix: heights are read correctly in a file that shows unit marks, or is in feet and inches.
- The plug-in object's pop-up has changed: replace `HTB Tool.vso` as well as the code. Existing objects take the full names at their next redraw.

## 0.5.1 (2026-11-09)

- Issued for testing.
