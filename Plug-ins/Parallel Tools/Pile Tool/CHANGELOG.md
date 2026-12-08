# Changelog

## 0.12.0 (2026-12-08)

- Fix (urgent): Ground from Surface, Bearer from Member and Brace Top from Member were out by the elevation of the surface's or member's layer when that layer wasn't at 0 ([#17](https://github.com/itchyNZL/parallel-tools/issues/17)).
- New: moving a pile in 3D (Move 3D, or Z in Object Info) now moves it: the move goes into Bearer and Ground and the pile goes back to Z 0. A pile placed below the ground can be lifted up.
- The 3D brace class is now made with a solid fill in the pile's colour (red Proposed, grey Existing). An existing class is left as it is.
- Code only: no change to the `.vso` or `.vst`.

## 0.11.0 (2026-12-07)

- Issued for testing.
