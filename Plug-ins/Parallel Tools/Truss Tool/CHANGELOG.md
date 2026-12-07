# Changelog

## 0.16.1 (2026-12-06)

- Fix: **Fly Rafter**: no intermediate block, and the eave member has plumb faces with the outside one on the fascia line.

## 0.16.0 (2026-12-06)

- Girder and truncated diagonals now run from the top of each vertical down towards the centre, as fabricators draw them ([#12](https://github.com/itchyNZL/parallel-tools/issues/12)).
- New: **5 Web** pattern on the Rafter Truss: a king post with a vertical at each quarter point ([#13](https://github.com/itchyNZL/parallel-tools/issues/13)).
- New: **Flatwise** and **Nogs** on the Gable End Truss: members laid flat, with rows of nogs between the studs ([#14](https://github.com/itchyNZL/parallel-tools/issues/14)).
- New: **Fly Rafter** (1 Ply or 2 Ply) on a Gable End with Outriggers, with blocking at the eave ([#15](https://github.com/itchyNZL/parallel-tools/issues/15)).
- New: **ID Prefix**: type your fabricator's code (ET, GT ...) in place of the MiTek code ([#16](https://github.com/itchyNZL/parallel-tools/issues/16)).
- The plug-in object has new parameters (`Flatwise`, `Nogs`, `FlyRafter`, `IDPrefix`, and 5 Web on `WebPattern`): replace `Truss Tool.vso` as well as the code.

## 0.15.4 (2026-12-06)

- Fix: on a Gable End Truss with Outriggers the top chord stepped up at the eave; the whole chord, tail included, now drops by the outrigger depth. Outriggers are 45 wide instead of taking Thickness ([#11](https://github.com/itchyNZL/parallel-tools/issues/11)).

## 0.15.3 (2026-11-17)

- Fix: **Override Auto** was missing from Object Info, so Setback, Web Centres, Cove Length, Attic Width and Ceiling Pitch could not be changed. Tick it to type your own values; 0 is automatic ([#5](https://github.com/itchyNZL/parallel-tools/issues/5)).
- Fix: Two Overhangs with a negative Soffit Bearer Drop drew a spike past the right-hand tail. Each tail is now cut level with its own soffit bearer ([#6](https://github.com/itchyNZL/parallel-tools/issues/6)).
- The plug-in object has a new parameter (`AutoOverride`): replace `Truss Tool.vso` as well as the code.

## 0.15.1 (2026-11-09)

- Issued for testing.
