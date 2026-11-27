# Drama channel assets (channel name TBD, working series: "Gang Kenari")

Everything visual is drawn procedurally and is original to this project:

- `drama_rig.py` – cut-out rig: legs (walk cycle / sitting), torso, two-bone IK
  arms with gesture targets, hands, head (turn, tilt, blink, 7 expressions,
  6 lip-sync mouth levels), props (phone, cup, COD box).
- `drama_sets.py` – sets: `ruang_tamu`, `warung`, `kamar`, `jalan`.
- `drama_episode1.py` – original script "Paket Misterius – Part 1".
- `drama_yt.py` – compile beats -> TTS -> timeline -> render -> mix.

Cast (original): Pak Harjo, Bu Ningsih, Bayu, Kang Ujang, Mbak Dewi.
Inspired only by the *genre* of Indonesian 2D comedy-drama channels; no
characters, art, audio, scripts or logos from any other channel are used.

Voices: free Microsoft Edge neural TTS (id-ID Ardi/Gadis, jv-ID Dimas,
su-ID Jajang/Tuti) with per-character pitch/rate. No voice cloning.

v2 voice pipeline (`drama_voice.py`):
- pronunciation normaliser: acronyms spelled Indonesian-style (COD -> "ce o de",
  HP -> "ha pe", RT -> "er te", WA, ...), Rp/numbers -> words, loanwords
  (online -> onlen), stretched shouts collapsed, Javanese-voice final "a" fix;
- each line is split into phrases with natural pauses; per-phrase emotion
  prosody (rate/pitch/volume) + small seeded variation;
- silence trim, EQ, gentle compression, room reverb per set (indoor/outdoor,
  muffled for off-screen voices).

v2 motion (`drama_yt.actor_state`, `drama_rig.draw_character`), 30 fps:
ease in/out + arcs + anticipation/overshoot on gestures, breathing, weight-shift
sway, head tilt/nods on speech stresses (listeners nod too), eyes lead head
turns, blink timing (incl. double blinks, blink on head turn), auto open-palm
talk gestures, shock "takes", ponytail follow-through, walk with eased
start/stop, foot lift + body bob + arm swing only on free hands, props ride the
hands, eased camera moves (near-identical framings glide instead of jump
cutting), motion blur on fast moves.

QA (`drama_qa.py`, needs faster-whisper): `lines` = Whisper ASR per line,
`mix FILE` = ASR of a render + EBU R128 levels, `jank FILE` = frame-diff spike
detector for snaps inside shots.

`music/` – CC0 1.0 tracks from the FreePD catalogue (mirror
https://github.com/0lhi/FreePD, branch `stream`), re-encoded to 112 kbps:
Busybody, Silly Boy, Managing Mischief, Happy Whistling Ukulele,
Fright Night Twist, Monsters in Hotel (Kevin MacLeod / FreePD, CC0).

`fonts/` – Luckiest Guy and Poppins (SIL Open Font License 1.1, Google Fonts).

SFX are synthesised in `drama_yt.make_sfx` (no samples).

Render: `python drama_yt.py --out drama_sample.mp4` (needs ffmpeg, edge-tts,
pillow, numpy; ~3.3 min on 7 cores for ~95 s at 30 fps; `--start/--end` for excerpts). No upload code: channel undecided.
