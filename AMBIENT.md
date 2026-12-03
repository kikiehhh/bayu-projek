# Ambient flora/fauna (BT-55, t849u)
- `drama_ambient.py`: 88 variants / 17 types, each with idle + move (+ special) states, same Cv rig style.
- `drama_ambient_spawn.py`: `spawn(place, seed, night, chars, avoid, focus, recent)` picks fitting creatures per place; `validate()` enforces physics
  (fish/ducks/lotus on water only, fish jumps start+end in water, land animals on walkable ground, birds in sky/trees/ground, nothing over faces/focus);
  `hook(id, place, target_x)` comedy hooks (`HOOKS`); `render_overlay(instances, t)`.
- Zones use the drama_zones.ZONES schema (ground/water rects); drama_zones wins if present.
- `drama_ambient_sheet.py` contact sheet, `drama_ambient_demo.py` demo clip, `test_drama_ambient.py`.
Not wired into drama_yt.py yet (separate files on purpose): call spawn() per scene and composite render_overlay() under the characters.

Wiring (BT-55 follow-up): `drama_yt.compile_episode` calls `attach_to_scenes()` so every live scene
gets `S["ambient"]`. `render_scene` composites `render_overlay(..., cam=cam)` under the characters
(after the plate, back FX and cabin windows; before characters, grade and post-cam, so night grade
applies to the creatures too). Recent variants live in `drama_auto/ambient_state.json` per channel
(`pararel` / `diamond`). Production records them after a successful `drama_yt.py --commit-ambient`
(set by `drama_auto_produce.py`). Manual / test renders do not write state unless that flag or
`DRAMA_AMBIENT_COMMIT=1` is set.
