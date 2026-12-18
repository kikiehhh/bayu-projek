# Bayu 21: six isolated voice takes

This review branch stores a **hash-only descriptor**, not the unpublished dialogue
or download links. Supply the exact owner-approved private handoff ZIP. Do not
copy the materialized JSON or any WAV to a public repository or release.

- Offline check: `python -m tools.bayu21_extra_guard HANDOFF.zip`
- Offline unit tests: `python -m unittest tools.test_bayu21_extra_guard`
- Private input: `umask 077; python -m tools.bayu21_extra_guard HANDOFF.zip --emit-manifest > six-private.json`
  Continue only on success. The private input is the existing engine's
  `scenes[].lines[]` schema. It is not the 34-line release candidate.
- Final audio proof: in a disposable checkout, after approved generation,
  `python -m tools.bayu21_extra_guard HANDOFF.zip --verify-audio TAKE_DIR`.
  TAKE_DIR contains only these six WAVs and their checksums, identity sidecars
  and ASR ledger. Output 6/6 means the six isolated takes passed; it never
  means that 41 dialogue lines or a video have passed publication QA.

Use an **already authorized** Gemini environment and the same locked policy,
model, voice IDs and roster styles. An isolated caller can set
`DRAMA_TTS_CACHE` before import to an empty private temp directory, point
`drama_auto_produce.AUDIO` to a separate private temp bank, and call
`voices_stage("ep23_extra", manifest, roster, cfg, budget=6)` on only this
six-line input. No calls to production CLI main, rendering, relays or
publication. Stop when quota or QA fails; do not dispatch an ordinary
production job, choose an alternate model, or redo the existing 34 takes.
Use existing CPU faster-whisper ASR. Missing ASR proof is a hold even if the
voice stage returns zero missing. The guard requires exact voice contract,
actor, text, delivery, waveform checksum, positive same-waveform ASR, and
full FFmpeg decode.

**Seventh line held:** Pocong Merah has no confirmed voice ID in the checked
voice registry, source or take proofs. Keep it outside generation until an
approved locked identity exists. Keep the approved scene-effects recipe and
`Lorong Bernapas` track; the dialogue manifest does not replace audio effects
or change the video.
