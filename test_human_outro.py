#!/usr/bin/env python3
"""Guards for the owner's real handheld long-form outro (Pararel Story). No network, no secrets."""
from __future__ import annotations

import inspect
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

import drama_auto_produce as produce
import drama_auto_writer as writer
import human_outro
import title_pool


def _clip(dest: Path, w: int, h: int, seconds: float, color: str = "red", freq: int = 440, fps: int = 25) -> Path:
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-i", f"color=c={color}:s={w}x{h}:r={fps}:d={seconds:.3f}",
            "-f", "lavfi", "-i", f"sine=frequency={freq}:sample_rate=44100:duration={seconds:.3f}",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "96k",
            "-shortest", str(dest),
        ],
        check=True,
    )
    return dest


def _frame(src: Path, dest: Path, t: float) -> None:
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-ss", f"{t:.3f}", "-i", str(src), "-frames:v", "1", str(dest),
        ],
        check=True,
    )


class AssetTests(unittest.TestCase):
    def test_real_clip_lives_in_drama_assets(self):
        path = human_outro.find_outro(Path(__file__).resolve().parent)
        self.assertTrue(str(path).endswith("drama_assets/human_outro.mp4") or path.name == "human_outro.mp4")
        self.assertGreater(path.stat().st_size, 100_000)
        self.assertAlmostEqual(human_outro.duration(path), 7.13, delta=0.2)


class FitAndConcatTests(unittest.TestCase):
    def test_1920x1080_blur_fill(self):
        from PIL import Image

        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            src = _clip(tmp / "src.mp4", 478, 850, 1.0, color="red")
            dest = tmp / "fit.mp4"
            human_outro.render_fitted(src, dest, 1920, 1080, 24, fade=0.1)
            self.assertEqual(human_outro.video_params(dest)[:2], (1920, 1080))
            frame = tmp / "f.jpg"
            _frame(dest, frame, 0.4)
            im = Image.open(frame).convert("RGB")
            cx = im.getpixel((960, 540))[0]
            lx = im.getpixel((40, 540))[0]
            self.assertGreater(cx - lx, 40)

    def test_append_on_short_body(self):
        outro = human_outro.find_outro()
        extra = human_outro.duration(outro)
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            body = _clip(tmp / "body.mp4", 1920, 1080, 2.2, color="navy", freq=200, fps=24)
            dest = tmp / "joined.mp4"
            human_outro.append_outro(body, dest, outro=outro)
            dur = human_outro.duration(dest)
            self.assertGreater(dur, 2.2 + extra - 0.5)
            self.assertLess(dur, 2.2 + extra + 0.8)


class WiringTests(unittest.TestCase):
    def test_produce_appends_after_qa_not_on_shorts(self):
        src = inspect.getsource(produce.finish_episode)
        self.assertIn("human_outro.append_outro", src)
        # Short cut happens around short_file; outro must target the long mp4 only.
        self.assertIn("append_outro(mp4", src.replace(" ", ""))
        thumb_src = inspect.getsource(produce.thumbnail)
        self.assertIn("choose_layout", thumb_src)
        writer_src = inspect.getsource(writer.sanitize)
        self.assertIn("diversify_drama_title", writer_src)

    def test_diversify_used(self):
        recent = [
            "Token Listrik Bunyi Terus, Ternyata Pak Karto Biangnya!",
            "Kos Sepi, Ternyata Pak Gondo Biangnya!",
        ]
        out = title_pool.diversify_drama_title("Es Lilin Laris, Ternyata Resep Bu Darmi!", recent)
        self.assertNotEqual(title_pool.classify_shape(out), "ternyata")


if __name__ == "__main__":
    unittest.main()
