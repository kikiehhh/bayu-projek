# Ambient flora/fauna (BT-55, t849u)
- `drama_ambient.py`: 88 variants / 17 types, each with idle + move (+ special) states, same Cv rig style.
- `drama_ambient_spawn.py`: `spawn(place, seed, night, chars, avoid, focus, recent)` picks fitting creatures per place; `validate()` enforces physics
  (fish/ducks/lotus on water only, fish jumps start+end in water, land animals on walkable ground, birds in sky/trees/ground, nothing over faces/focus);
  `hook(id, place, target_x)` comedy hooks (`HOOKS`); `render_overlay(instances, t)`.
- Zones use the drama_zones.ZONES schema (ground/water rects); drama_zones wins if present.
- `drama_ambient_sheet.py` contact sheet, `drama_ambient_demo.py` demo clip, `test_drama_ambient.py`.
Not wired into drama_yt.py yet (separate files on purpose): call spawn() per scene and composite render_overlay() under the characters.
