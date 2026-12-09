"""Series branding for the shared drama pipeline (t869u/t871u).

bayu-projek and nicolas-projek run the SAME producer/publisher/short/gates code; only drama_auto/config.json
differs. Everything public-facing that names the series (in-video logo, title card, YouTube title/description/
tags, Short title/CTA, thumbnail badge, queue release) comes from here, so titles and thumbnails differ per series.
Defaults = Bayu Vlog (unchanged behaviour for bayu-projek)."""
from __future__ import annotations

import json
import os
from pathlib import Path

A = Path(__file__).resolve().parent / "drama_auto"

BAYU = dict(
    series="Bayu Vlog",
    logo="BAYU VLOG",
    host="bayu",
    host_prop="phone_rec",
    about=("Bayu Vlog adalah serial kartun komedi orisinal tentang Bayu, vlogger anak kos, bersama ibu kos galak "
           "Bu Darmi, Pak Karto, Mbak Dewi dan warga sekitar. Episode baru tiap hari di Pararel Story."),
    short_about="Bayu Vlog: serial kartun komedi orisinal di Pararel Story. Episode baru tiap hari!",
    hashtags="#BayuVlog #KosBuDarmi",
    series_tags=["Bayu Vlog", "Kos Bu Darmi"],
    short_playlist="Bayu Vlog Shorts",
    badge_fill=[255, 214, 70],
    badge_text=[200, 40, 50],
    queue_tag="drama-queue",
)


def info(cfg: dict | None = None) -> dict:
    if cfg is None:
        p = A / "config.json"
        try:
            cfg = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
        except Exception:  # noqa
            cfg = {}
    b = dict(cfg.get("branding") or {})
    out = dict(BAYU)
    out["series"] = cfg.get("series") or BAYU["series"]
    out.update({k: v for k, v in b.items() if v is not None and (v != "" or k == "host_prop")})
    if "logo" not in b:
        out["logo"] = out["series"].upper() if out["series"] != BAYU["series"] else BAYU["logo"]
    if "short_playlist" not in b and out["series"] != BAYU["series"]:
        out["short_playlist"] = f"{out['series']} Shorts"
    out["queue_tag"] = os.environ.get("DRAMA_QUEUE_TAG") or b.get("queue_tag") or BAYU["queue_tag"]
    out["host"] = b.get("host") or cfg.get("protagonist") or BAYU["host"]
    return out


def queue_tag() -> str:
    return info()["queue_tag"]
