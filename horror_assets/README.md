# Pararel Story visual cache

Original 2D character sheets and background plates for the Pararel Story
YouTube pipeline (`horror_cartoon.py` / `horror_yt.py`).

These designs are original to this channel (Raka, Mira, Bu Lestari, pocong
Dedi, Nyai, Cilik, Mang Rang). They are not copies of any existing YouTube
cartoon. Do not replace them with frames, characters, or audio from other
channels.

Layout:

- `chars/{name}_{expr}.png` — chroma-keyed cutouts (transparent background).
  Expressions: `normal`, `talk`, `kaget`, `takut`, `ketawa`.
- `bg/{setting}.jpg` — empty illustrated plates (no characters, no text):
  `kos`, `lorong`, `kampung`, `rumah_tua`, `kuburan`.

Daily GitHub Actions runs should reuse these files. Runtime sprite scales
are cached in `horror_cache/` (gitignored).
