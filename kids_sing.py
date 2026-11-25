"""DiffSinger singing for Kids Family, using the free Chiaki voicebank.

Voicebank: Chiaki (https://chiaki.ch/en/works/voicebank), free for commercial
use, credit "Vocal: Chiaki". Downloaded at run time from the official release
(not redistributed). Vocoder: chiaki_vocoder (Apache-2.0).

Pipeline per phrase (one lyric line): G2P -> linguistic+duration model ->
pitch model -> variance model (breathiness/tension) -> acoustic model (mel)
-> NSF-HiFiGAN vocoder. All ONNX on CPU via onnxruntime.
"""
from __future__ import annotations

import json
import os
import re
import urllib.request
import zipfile
from pathlib import Path

import numpy as np

SR = 44100
HOP = 512
FPS = SR / HOP
VB_URL = "https://github.com/chiakich/OpenUtau-chiaki/releases/download/voicebank-v7/Chiaki.zip"
LANG_ID = {"id": 17, "en": 3}

# ----------------------------------------------------------------- G2P (ID)
_TALING = {  # words whose e is /e/ (not schwa)
    "merah", "sehat", "bebek", "enak", "besok", "meja", "tempe", "sate", "kereta", "lele", "desa", "ember",
    "nenek", "kakek", "ekor", "elang", "monyet", "boneka", "teh", "becek", "pesta", "dewi", "dewa", "heran",
    "lebah", "leher", "kaleng", "karet", "sore", "sepeda", "pena", "mewah", "oke", "ole", "hore", "beres",
    "rewel", "seru", "ekornya", "bebeknya", "sendok", "pepaya", "kue", "toge", "beo", "enam", "tempat",
}
_ID_CONS = [("ng", "ng"), ("ny", "ny"), ("sy", "sh"), ("kh", "x"), ("c", "ch"), ("j", "dj"), ("y", "j"), ("q", "k"),
            ("v", "f")]
_VOW = "aiueoé"


def _id_units(w: str) -> list[tuple[str, str]]:
    out, i = [], 0
    while i < len(w):
        ch = w[i]
        if ch in _VOW:
            out.append(("v", ch))
            i += 1
            continue
        for g, p in _ID_CONS:
            if w.startswith(g, i):
                out.append(("c", p))
                i += len(g)
                break
        else:
            out.append(("c", {"x": "ks"}.get(ch, ch)))
            i += 1
    return out


_ID_RESPELL = {"syssi": "sisi", "family": "femili", "kids": "kids"}


def g2p_id(word: str) -> list[list[str]]:
    w = re.sub(r"[^a-zé]", "", word.lower())
    w = _ID_RESPELL.get(w, w)
    if not w:
        return []
    taling = w in _TALING
    u = _id_units(w)
    # final diphthongs
    if len(u) >= 2 and u[-1][0] == "v" and u[-2][0] == "v" and (u[-2][1] + u[-1][1]) in ("ai", "au", "oi"):
        glide = "i_" if u[-1][1] == "i" else "u_"
        u[-1] = ("c", glide)
    nuclei = [k for k, x in enumerate(u) if x[0] == "v"]
    if not nuclei:
        return [[p for _, p in u]]
    syl: list[list[str]] = []
    prev = 0
    for idx, nk in enumerate(nuclei):
        between = [p for _, p in u[prev:nk]]
        if idx and len(between) >= 2:
            syl[-1] += between[:1]
            between = between[1:]
        v = u[nk][1]
        v = "e" if v == "é" or (v == "e" and taling) else ("ax" if v == "e" else v)
        syl.append(between + [v])
        prev = nk + 1
    tail = [p for _, p in u[prev:]]
    syl[-1] += tail
    if syl[-1] and syl[-1][-1] == "k":
        syl[-1][-1] = "vf"  # final k is a glottal stop
    return [["id/" + p if p not in ("vf",) else p for p in s] for s in syl]


# ----------------------------------------------------------------- G2P (EN)
_EXTRA_EN = {
    "loki": ["L", "OW1", "K", "IY0"],
    "naila": ["N", "AY1", "L", "AH0"],
    "syssi": ["S", "IH1", "S", "IY0"],
    "yummy": ["Y", "AH1", "M", "IY0"],
    "peekaboo": ["P", "IY1", "K", "AH0", "B", "UW2"],
    "oink": ["OY1", "NG", "K"],
    "pecks": ["P", "EH1", "K", "S"],
    "pitter": ["P", "IH1", "T", "ER0"],
    "swishing": ["S", "W", "IH1", "SH", "IH0", "NG"],
    "snuggles": ["S", "N", "AH1", "G", "AH0", "L", "Z"],
    "munches": ["M", "AH1", "N", "CH", "IH0", "Z"],
    "hooting": ["HH", "UW1", "T", "IH0", "NG"],
    "whee": ["W", "IY1"],
}
_EN_V = {"AA", "AE", "AH", "AO", "AW", "AY", "EH", "ER", "EY", "IH", "IY", "OW", "OY", "UH", "UW"}
_cmu = None


def _arpa(word: str) -> list[str]:
    global _cmu
    w = re.sub(r"[^a-z']", "", word.lower())
    if w in _EXTRA_EN:
        return _EXTRA_EN[w]
    if _cmu is None:
        import cmudict
        _cmu = cmudict.dict()
    if w in _cmu:
        return _cmu[w][0]
    w2 = w.replace("'", "")
    if w2 in _cmu:
        return _cmu[w2][0]
    raise KeyError(f"no pronunciation for {word!r}")


def g2p_en(word: str) -> list[list[str]]:
    ph = _arpa(word)
    units = []
    for p in ph:
        base = re.sub(r"\d", "", p)
        if base in _EN_V:
            sym = "en/ax" if p == "AH0" else "en/" + base.lower()
            units.append(("v", sym))
        else:
            units.append(("c", "hh" if base == "HH" else "en/" + base.lower()))
    nuclei = [k for k, x in enumerate(units) if x[0] == "v"]
    if not nuclei:
        return [[p for _, p in units]]
    syl, prev = [], 0
    for idx, nk in enumerate(nuclei):
        between = [p for _, p in units[prev:nk]]
        if idx and len(between) >= 2:
            syl[-1] += between[:1]
            between = between[1:]
        syl.append(between + [units[nk][1]])
        prev = nk + 1
    syl[-1] += [p for _, p in units[prev:]]
    return syl


def syllables(word: str, lang: str) -> list[list[str]]:
    return g2p_en(word) if lang == "en" else g2p_id(word)


def _is_vowel(p: str) -> bool:
    b = p.split("/")[-1]
    return b in ("a", "ax", "e", "i", "o", "u") or b.upper() in _EN_V or b in ("aa", "ae", "ah", "ao", "aw", "ay", "eh",
                                                                               "er", "ey", "ih", "iy", "ow", "oy", "uh", "uw")


# ------------------------------------------------------------------ models

def ensure_voicebank(cache: Path) -> Path:
    vb = cache / "Chiaki"
    if (vb / "files" / "acoustic.onnx").is_file():
        return vb
    cache.mkdir(parents=True, exist_ok=True)
    z = cache / "Chiaki.zip"
    if not z.is_file():
        urllib.request.urlretrieve(VB_URL, z)
    with zipfile.ZipFile(z) as f:
        f.extractall(cache)
    z.unlink(missing_ok=True)
    return vb


class Singer:
    def __init__(self, vb: Path, threads: int | None = None):
        import onnxruntime as ort
        so = ort.SessionOptions()
        so.intra_op_num_threads = threads or len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else (os.cpu_count() or 2)
        so.log_severity_level = 3
        P = ["CPUExecutionProvider"]
        f = vb / "files"
        self.s = {k: ort.InferenceSession(str(f / n), so, providers=P) for k, n in {
            "ldur": "linguistic-dur.onnx", "dur": "dur.onnx", "lpitch": "linguistic-pitch.onnx", "pitch": "pitch.onnx",
            "lvar": "linguistic-variance.onnx", "var": "variance.onnx", "ac": "acoustic.onnx"}.items()}
        self.s["voc"] = ort.InferenceSession(str(vb / "dsvocoder" / "chiaki_vocoder_2026.11.onnx"), so, providers=P)
        self.ph = json.loads((f / "phonemes.json").read_text())
        emb = lambda p: np.fromfile(p, dtype=np.float32)
        self.e_ac = emb(vb / "embeds" / "chiaki.emb")
        self.e_dur = emb(vb / "dsdur" / "embeds" / "chiaki.emb")
        self.e_pitch = emb(vb / "dspitch" / "embeds" / "chiaki.emb")
        self.e_var = emb(vb / "dsvariance" / "embeds" / "chiaki.emb")
        self.steps_ac, self.steps_var, self.steps_pitch = 20, 20, 10
        self.gender = -0.18  # slightly younger/brighter

    def _spk(self, e, n):
        return np.tile(e[None, None, :], (1, n, 1)).astype(np.float32)

    def render_phrase(self, notes: list[dict], lang: str, head: float = 0.35, tail: float = 0.3) -> tuple[np.ndarray, float]:
        """notes: [{'ph': [phonemes], 'midi': int, 't0': s, 't1': s}] contiguous or with gaps.
        Returns (wave, start_time) where start_time is when wave[0] plays (= notes[0].t0 - head)."""
        t_start = notes[0]["t0"] - head
        fr = lambda t: int(round((t - t_start) * FPS))
        # build note list incl. rests for gaps
        seq = []  # (phonemes or None for rest, midi, f0, f1)
        cur = fr(notes[0]["t0"])
        seq.append((None, notes[0]["midi"], 0, cur))
        for i, n in enumerate(notes):
            a, b = fr(n["t0"]), fr(n["t1"])
            if a > cur:
                seq.append((None, n["midi"], cur, a))
            a = max(a, cur)
            b = max(b, a + 2)
            seq.append((n["ph"], n["midi"], a, b))
            cur = b
        end = cur + int(round(tail * FPS))
        seq.append((None, notes[-1]["midi"], cur, end))
        # words: leading consonants of a note belong to the previous word
        tokens, word_div, word_dur, ph_midi = [], [], [], []
        pend_dur = 0
        for k, (ph, midi, a, b) in enumerate(seq):
            if ph is None:
                ph_list = ["SP"]
                onset, rest = [], ph_list
            else:
                vi = next((j for j, p in enumerate(ph) if _is_vowel(p)), 0)
                onset, rest = ph[:vi], ph[vi:]
            if onset:
                if not word_div:
                    raise ValueError("onset without previous word")
                tokens.extend(onset)
                word_div[-1] += len(onset)
                ph_midi.extend([midi] * len(onset))
            tokens.extend(rest)
            ph_midi.extend([midi] * len(rest))
            word_div.append(len(rest))
            word_dur.append(b - a)
        # merge consecutive SP words is fine.
        ids = np.array([[self.ph.get(t, self.ph["SP"]) for t in tokens]], dtype=np.int64)
        langs = np.array([[LANG_ID[lang] if "/" in t else 0 for t in tokens]], dtype=np.int64)
        wd = np.array([word_div], dtype=np.int64)
        wdur = np.array([word_dur], dtype=np.int64)
        n = ids.shape[1]
        enc, mask = self.s["ldur"].run(None, {"tokens": ids, "languages": langs, "word_div": wd, "word_dur": wdur})
        pred = self.s["dur"].run(None, {"encoder_out": enc, "x_masks": mask, "ph_midi": np.array([ph_midi], dtype=np.int64),
                                        "spk_embed": self._spk(self.e_dur, n)})[0][0]
        # fit predicted durations into each word exactly
        ph_dur = np.zeros(n, dtype=np.int64)
        pos = 0
        for wi, (cnt, tot) in enumerate(zip(word_div, word_dur)):
            p = np.maximum(pred[pos:pos + cnt], 1e-3)
            if cnt == 1:
                ph_dur[pos] = tot
            else:
                # consonant tail of the word (onset of next note) keeps predicted length, capped
                d = p / p.sum() * tot
                vowel_min = max(2, int(tot * 0.35))
                d_int = np.maximum(np.round(d).astype(np.int64), 1)
                # ensure first (vowel/nucleus) gets the remainder
                d_int[0] = max(vowel_min, tot - d_int[1:].sum())
                over = d_int.sum() - tot
                k = cnt - 1
                while over > 0 and k > 0:
                    take = min(over, d_int[k] - 1)
                    d_int[k] -= take
                    over -= take
                    k -= 1
                if d_int.sum() != tot:
                    d_int[0] += tot - d_int.sum()
                ph_dur[pos:pos + cnt] = d_int
            pos += cnt
        nf = int(ph_dur.sum())
        # pitch
        note_midi = np.array([[float(m) for _, m, _, _ in seq]], dtype=np.float32)
        note_dur = np.array([[b - a for _, _, a, b in seq]], dtype=np.int64)
        base = np.concatenate([np.full(b - a, float(m)) for _, m, a, b in seq]).astype(np.float32)[None, :nf]
        if base.shape[1] < nf:
            base = np.pad(base, ((0, 0), (0, nf - base.shape[1])), mode="edge")
        phd = ph_dur[None, :]
        enc_p, _ = self.s["lpitch"].run(None, {"tokens": ids, "languages": langs, "ph_dur": phd})
        pitch = self.s["pitch"].run(None, {
            "encoder_out": enc_p, "ph_dur": phd, "note_midi": note_midi, "note_dur": note_dur, "pitch": base,
            "expr": np.full((1, nf), 0.8, dtype=np.float32), "retake": np.ones((1, nf), dtype=bool),
            "spk_embed": self._spk(self.e_pitch, nf), "steps": np.array(self.steps_pitch, dtype=np.int64)})[0]
        enc_v, _ = self.s["lvar"].run(None, {"tokens": ids, "languages": langs, "ph_dur": phd})
        br, ten = self.s["var"].run(None, {
            "encoder_out": enc_v, "ph_dur": phd, "pitch": pitch, "breathiness": np.zeros((1, nf), np.float32),
            "tension": np.zeros((1, nf), np.float32), "retake": np.ones((1, nf, 2), dtype=bool),
            "spk_embed": self._spk(self.e_var, nf), "steps": np.array(self.steps_var, dtype=np.int64)})
        f0 = (440.0 * 2 ** ((pitch - 69) / 12)).astype(np.float32)
        mel = self.s["ac"].run(None, {
            "tokens": ids, "languages": langs, "durations": phd, "f0": f0, "tension": ten, "breathiness": br,
            "gender": np.full((1, nf), self.gender, np.float32), "velocity": np.ones((1, nf), np.float32),
            "spk_embed": self._spk(self.e_ac, nf), "depth": np.array(0.3, dtype=np.float32),
            "steps": np.array(self.steps_ac, dtype=np.int64)})[0]
        wav = self.s["voc"].run(None, {"mel": mel, "f0": f0})[0][0]
        return wav.astype(np.float32), t_start
