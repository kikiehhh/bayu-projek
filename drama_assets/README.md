# Drama channel assets (channel name TBD, working series: "Gang Kenari")

Everything visual is drawn procedurally and is original to this project:

- `drama_rig.py` – cut-out rig: legs (walk cycle / sitting), torso, two-bone IK
  arms with gesture targets, hands, head (turn, tilt, blink, 7 expressions,
  4 lip-sync mouth shapes), props (phone, cup, COD box).
- `drama_sets.py` – sets: `ruang_tamu`, `warung`, `kamar`, `jalan`.
- `drama_episode1.py` – original script "Paket Misterius – Part 1".
- `drama_yt.py` – compile beats -> TTS -> timeline -> render -> mix.

Cast (original): Pak Harjo, Bu Ningsih, Bayu, Kang Ujang, Mbak Dewi.
Inspired only by the *genre* of Indonesian 2D comedy-drama channels; no
characters, art, audio, scripts or logos from any other channel are used.

Voices: free Microsoft Edge neural TTS (id-ID Ardi/Gadis, jv-ID Dimas,
su-ID Jajang/Tuti) with per-character pitch/rate. No voice cloning.

`music/` – CC0 1.0 tracks from the FreePD catalogue (mirror
https://github.com/0lhi/FreePD, branch `stream`), re-encoded to 112 kbps:
Busybody, Silly Boy, Managing Mischief, Happy Whistling Ukulele,
Fright Night Twist, Monsters in Hotel (Kevin MacLeod / FreePD, CC0).

`fonts/` – Luckiest Guy and Poppins (SIL Open Font License 1.1, Google Fonts).

SFX are synthesised in `drama_yt.make_sfx` (no samples).

Render: `python drama_yt.py --out drama_sample.mp4` (needs ffmpeg, edge-tts,
pillow, numpy; ~2 min on 7 cores for ~100 s). No upload code: channel undecided.
