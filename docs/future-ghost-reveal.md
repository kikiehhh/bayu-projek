# Future apparition contract

Scope: Bayu internal episode ep26 onward. ep25 (including fixed/review variants)
and older episodes always use their original engine behaviour. Nicol/Diamon
must opt in with `DRAMA_GHOST_REVEALS_MIN_EP=9` or greater; held Nicol ep08
and older cannot activate even if the value is misconfigured below 9.

In new scripts, use actual `do: ghost` with an approved variant and
`reveal_mode: sudden` for a newly appearing apparition (defaults to sudden).
Choose `continuous` when it was already visible or is still chasing, and
`gentle` or `gradual` for non-startling appearances. Ara is never treated as
a jumpscare. Actor-as-ghost scenes may set `ghost_reveal_modes` by cast ID.
For a ghost whose entry is heralded by an existing audio cue, use
`silent_reveal: true`. Preserve authored voice clues; no repeated sting over
dialogue. An authored `ghost_shadow` is a clue, not a full apparition;
generic `chase` FX are speed-lines, not a substitute for depicting a ghost.

The compiler schedules a `future_ghost_reveal` only at actual screen/beam
visibility, including a real alpha/beam probe in flashlight-only scenes.
No cue if the ghost remains in darkness, the torches are off, or its appearance
is continuously visible across shots. The writer must stage a visible
reveal and actor reaction with appropriate timing, not use a sting to fake
visibility. Simultaneous group appearances get one cue. Effects rotate
through small shadow-like camera drift, mild RGB fringe, and one gentle
18% light dip when a physical torch is active. No added light, full-frame
white flashes, dropped frames, repetitive strobe, or unbounded camera shift.
Actor entry alpha fades briefly in its proper existing drawing layer.
Audio sting is generated from the existing original local SFX when no other
appropriate authored sound or dialogue covers it.

Full QA/continuity remain mandatory. Hidden and offscreen cases must not
introduce false sounds/lights. Existing V10 source/active runs are untouched.
This branch is an engineering review, not activation or release.
