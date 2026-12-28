# Selective visual rerender (review / explicit opt-in)

Set `DRAMA_SCENE_CACHE_DIR` to an owner-controlled **private persistent local**
directory outside the checkout (not a publicly accessible Actions cache or
artifact). Example on a trusted private production computer:

```sh
export DRAMA_SCENE_CACHE_DIR=/path/to/private/bayu-visual-scene-cache
python drama_yt.py --episode drama_auto_build.auto_ep25 --strict --out /private/review.mp4
```

The normal renderer still compiles every scene and verifies locked speech.
The caller still performs full Satpam/producer/reviewer checks; **this cache
is not QA approval**, does not publish, and does not alter the audio or subtitles.
Audio is rebuilt for each attempt from the current compiled episode.

The first render populates independently encoded, silent visual clips. Later
renders check exact compiled scene and absolute frame range, transition wipe
timing, metadata, effective cast, renderer and visual asset checksums, runtime
and codec versions. Only exact matching scenes are reused. Each clip's manifest
and checksum, decoded frame count and codec are verified. The stitched silent
video receives another exact frame-count, complete decode and timestamp check.
No cache objects are deserialized. A cache/encode validation failure falls back
to the existing full visual renderer; a full encoder failure is explicit.

Change of a line may change downstream absolute times. Those scenes are not
identical, because global time drives walking, blinking and effects; their
keys correctly miss. A renderer/asset change conservatively invalidates all
entries. A timing-neutral scene-local edit can hit every other scene. Caches
cannot import arbitrary old previews without exact segment receipts. Cache
contains pre-release private pictures, so do not send to external services,
upload as public Actions cache/artifact, or restore from untrusted refs.
The checksum catches damage, not malicious replacement of both files; the
directory must be controlled by the owner/trusted render processes.
Default GitHub workflow intentionally remains unchanged. This feature needs
a private persistent render store to save work across ephemeral runners.
