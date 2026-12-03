"""Demo clip: ambient spawner over real set plates (day/night), 6 places x 3s."""
import subprocess, sys, importlib
from PIL import Image, ImageDraw
import drama_sets as S0
for m in ("drama_sets_places2", "drama_sets_komplek", "drama_sets_more", "drama_sets_extra", "drama_sets_angkot"):
    importlib.import_module(m)
import drama_ambient_spawn as AS
import drama_ambient as A

SCENES = [("danau_diamond", False, [(520, 1000, 1.0)]), ("warung", False, [(700, 1000, 1.0), (1150, 1000, 1.0)]),
          ("kos_teras", True, [(800, 1000, 1.0)]), ("taman", False, [(900, 1000, 1.0)]),
          ("pemancingan", False, [(400, 1000, 1.0)]), ("sawah", False, [(1000, 1000, 1.0)])]
SC, FPS, SECS = 0.5, 24, 3

def main(out):
    size = (int(1920 * SC), int(1080 * SC))
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{size[0]}x{size[1]}", "-r", str(FPS),
           "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "22", out]
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for place, night, chars in SCENES:
        bg = S0.plate(place, SC, night).convert("RGB")
        insts = AS.spawn(place, 7, night, chars=chars)
        # stand-in characters (silhouettes) so the keep-off rule is visible
        if place == "kos_teras":
            insts += [AS.hook("kecoa_kaget_rara", place, 800, 1000, t_start=1.0, chars=chars)[0]]
        print(place, dict(AS.describe(insts)))
        for f in range(FPS * SECS):
            t = f / FPS
            fr = bg.copy().convert("RGBA")
            fr.alpha_composite(AS.render_overlay(insts, t, size))
            d = ImageDraw.Draw(fr)
            for x, y, s in chars:
                d.rectangle([(x - 60 * s) * SC, (y - 600 * s) * SC, (x + 60 * s) * SC, y * SC], outline=(255, 0, 0, 255), width=2)
            d.text((10, 8), f"{place} {'malam' if night else 'siang'}  " + ", ".join(f"{k}:{v}" for k, v in AS.describe(insts).items()), fill=(255, 255, 255, 255))
            pr.stdin.write(fr.convert("RGB").tobytes())
    pr.stdin.close(); pr.wait()

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "/workspace/bt55/props_demo.mp4")
