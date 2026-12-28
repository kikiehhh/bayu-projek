"""Gemini TTS helper for drama v3: PREBUILT voices only (no cloning). The API key is read from the env and never printed."""
import base64, json, os, sys, time, urllib.request, urllib.error, wave

LAST_HTTP = None
LAST_DELAY = None
REQUESTS = []   # (keyvar, ok) per HTTP request made in this process
SUCCESS = []    # keyvars of requests that returned audio (what the per-run quota budget counts)


def tts(text, voice, out_wav, model=None, keyvar="GEMINI_API_KEY_3"):
    # Same PREBUILT voice names on every Gemini TTS model; DRAMA_TTS_MODEL picks another model when
    # the default one is out of daily quota (owner deadline runs). Default unchanged.
    model = model or "gemini-2.5-flash-preview-tts"
    global LAST_HTTP, LAST_DELAY
    LAST_HTTP = LAST_DELAY = None
    key = os.environ[keyvar].strip()
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    body = {"contents": [{"parts": [{"text": text}]}],
            "generationConfig": {"responseModalities": ["AUDIO"],
                                 "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}}
    req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json", "x-goog-api-key": key})
    REQUESTS.append(keyvar)
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            d = json.load(r)
    except urllib.error.HTTPError as e:
        LAST_HTTP = e.code
        msg = e.read().decode(errors="replace")
        if e.code == 429:
            import drama_keys
            LAST_DELAY = drama_keys.quota_delay(msg, (e.headers or {}).get("Retry-After"))
        msg = msg[:400]
        print("HTTP", e.code, msg.replace(key, "***")); return False
    except Exception as e:  # network/timeout: report without the key
        print("ERR", type(e).__name__, str(e).replace(key, "***")[:200]); return False
    try:
        part = d["candidates"][0]["content"]["parts"][0]["inlineData"]
    except (KeyError, IndexError, TypeError):   # e.g. finishReason OTHER / safety: no audio in this take
        print("ERR no audio in response:", str((d.get("candidates") or [{}])[0].get("finishReason"))[:40]); return False
    pcm = base64.b64decode(part["data"])
    if pcm[:4] == b"RIFF":  # some newer TTS models return a WAV container, not raw L16
        import io
        with wave.open(io.BytesIO(pcm)) as src:
            pcm = src.readframes(src.getnframes())
    with wave.open(out_wav, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(pcm)
    SUCCESS.append(keyvar)
    print("ok", out_wav, part.get("mimeType"), round(len(pcm) / 48000, 2), "s"); return True

if __name__ == "__main__":
    tts(sys.argv[1], sys.argv[2], sys.argv[3], *(sys.argv[4:5] or []))


# ---------------------------------------------------------------- batched character lines
# One request per character (all of that character's lines, separated by pauses), then
# split on the silences. Raw responses and split lines are cached and never regenerated.
import hashlib
from pathlib import Path

import numpy as np

CACHE = Path(os.environ.get("DRAMA_TTS_CACHE") or (Path(__file__).resolve().parent / "drama_cache" / "gemini"))  # env: local QA only
SR_G = 24000


def _keep_take(p):
    """Owner rule (t831u): NEVER delete generated voice audio. Rejected takes are moved to <dir>/rejected/."""
    import shutil, time as _tm
    p = Path(p)
    if not p.exists():
        return
    rej = p.parent / "rejected"
    rej.mkdir(parents=True, exist_ok=True)
    proof = p.with_name(p.name + ".voice.json")
    if proof.is_file():
        import drama_voice_identity as VI
        VI.archive_previous(p)
    else:
        shutil.move(str(p), str(rej / f"{p.stem}.{_tm.time_ns()}{p.suffix}"))


# Pronunciation rules apply only to synthesis, never subtitles or scripts.
import re as _speech_re

_PHRASE = _speech_re.compile(r"(?<!\w)suster(?:[\s.,…\-–—]+)ngesot(?!\w)", _speech_re.I)
_CONTINUOUS = (
    "Selesaikan setiap kelompok kata yang satu makna dalam satu tarikan, tanpa jeda buatan "
    "di tengah nama, sebutan, atau bagian kalimat yang masih menyambung. "
    "Jeda dan napas wajar tetap boleh di akhir klausa atau sesuai emosi."
)


def spoken_text(text):
    def replace(m):
        phrase = m.group()
        return ("SUSTERNGESOT" if phrase.isupper() else
                "Susterngesot" if phrase[0].isupper() else "susterngesot")
    return _PHRASE.sub(replace, text)


def protected_phrase(text):
    return _PHRASE.search(text) is not None


def line_key(cid, text):
    # Retire only known broken phrase takes from the active cache, without deleting old audio.
    version = "g1-flow1" if protected_phrase(text) else "g1"
    return hashlib.sha1(f"{version}|{cid}|{text}".encode()).hexdigest()[:16]


def line_path(cid, text):
    return CACHE / f"line_{line_key(cid, text)}.wav"


def _read(p):
    with wave.open(str(p)) as w:
        return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768.0


def _write(p, x):
    with wave.open(str(p), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR_G)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())


def split_on_silence(x, n, thr_db=-38.0, min_gap=0.35):
    hop = int(0.01 * SR_G)
    e = np.array([np.sqrt(np.mean(x[i:i + hop] ** 2) + 1e-12) for i in range(0, len(x) - hop, hop)])
    db = 20 * np.log10(e + 1e-9)
    quiet = db < thr_db
    gaps, i = [], 0
    while i < len(quiet):
        if quiet[i]:
            j = i
            while j < len(quiet) and quiet[j]:
                j += 1
            if (j - i) * 0.01 >= min_gap and i > 0 and j < len(quiet):
                gaps.append((j - i, i, j))
            i = j
        else:
            i += 1
    if len(gaps) < n - 1:
        raise ValueError(f"only {len(gaps)} gaps for {n} lines")
    cuts = sorted(sorted(gaps, reverse=True)[:n - 1], key=lambda g: g[1])
    bounds, start = [], 0
    for _, a, b in cuts:
        mid = (a + b) // 2
        bounds.append((start, mid * hop))
        start = mid * hop
    bounds.append((start, len(x)))
    return [x[a:b] for a, b in bounds]


def trim(x, thr_db=-42.0):
    hop = int(0.005 * SR_G)
    db = np.array([20 * np.log10(np.sqrt(np.mean(x[i:i + hop] ** 2) + 1e-12)) for i in range(0, len(x) - hop, hop)])
    on = np.where(db > thr_db)[0]
    if not len(on):
        return x
    a = max(0, on[0] * hop - int(0.03 * SR_G))
    b = min(len(x), (on[-1] + 1) * hop + int(0.08 * SR_G))
    y = x[a:b].copy()
    f = min(len(y), int(0.01 * SR_G))
    y[:f] *= np.linspace(0, 1, f)
    y[-f:] *= np.linspace(1, 0, f)
    return y


def gen_character(cid, voice, persona, directions, lines, keyvar="GEMINI_API_KEY_2"):
    """Generate (or load) all lines of one character with a single request."""
    CACHE.mkdir(parents=True, exist_ok=True)
    if all(line_path(cid, t).exists() for t in lines):
        return "cached"
    spoken = [spoken_text(t) for t in lines]
    guide = _CONTINUOUS + (" Ucapkan susterngesot tanpa jeda di tengah." if spoken != list(lines) else "")
    if len(lines) == 1:
        prompt = f"{persona} {guide} {directions[0]} Ucapkan persis kalimat ini saja:\n{spoken[0]}"
    else:
        dirs = " ".join(f"Kalimat ke-{i + 1}: {d}" for i, d in enumerate(directions))
        prompt = (f"{persona} {guide} Bacakan {len(lines)} kalimat di bawah ini secara berurutan. {dirs} "
                  "Beri jeda hening sekitar dua detik di antara setiap kalimat. Jangan membacakan nomor atau keterangan apa pun, "
                  "ucapkan hanya kalimatnya:\n" + "\n".join(spoken))
    raw = CACHE / f"raw_{hashlib.sha1(f'{voice}|{prompt}'.encode()).hexdigest()[:16]}.wav"
    if not raw.exists():
        if not tts(prompt, voice, str(raw), keyvar=keyvar):
            return "failed"
    x = _read(raw)
    parts = [x] if len(lines) == 1 else split_on_silence(x, len(lines))
    for t, p in zip(lines, parts):
        _write(line_path(cid, t), trim(p))
    return "generated"


# ---------------------------------------------------------------- v2: chunked + ASR-verified
_NUM = {"3": "tiga", "9": "sembilan", "12": "dua belas", "60": "enam puluh", "40": "empat puluh", "50": "lima puluh"}
_WM = None


def _whisper():
    global _WM
    if _WM is None:
        from faster_whisper import WhisperModel
        _WM = WhisperModel("small", device="cpu", compute_type="float32")   # int8 is broken on this box
    return _WM


_SAT = ["", "satu", "dua", "tiga", "empat", "lima", "enam", "tujuh", "delapan", "sembilan", "sepuluh", "sebelas"]


def _terbilang(n):
    """Indonesian number words (Whisper writes '3000' for 'tiga ribu')."""
    if n < 12:
        return _SAT[n] or "nol"
    if n < 20:
        return _SAT[n - 10] + " belas"
    if n < 100:
        return _SAT[n // 10] + " puluh" + ("" if n % 10 == 0 else " " + _SAT[n % 10])
    for unit, word, se in ((10 ** 9, "miliar", None), (10 ** 6, "juta", None), (1000, "ribu", "seribu"), (100, "ratus", "seratus")):
        if n >= unit:
            q, r = divmod(n, unit)
            head = se if (q == 1 and se) else _terbilang(q) + " " + word
            return head + ("" if r == 0 else " " + _terbilang(r))
    return str(n)


_LAUGH = None


def _norm_words(s):
    import re
    global _LAUGH
    s = spoken_text(s)
    s = s.lower().replace(".", "") if re.search(r"\d\.\d{3}", s) else s.lower()
    s = re.sub(r"\d+", lambda m: " " + (_NUM.get(m.group(0)) or (_terbilang(int(m.group(0))) if len(m.group(0)) < 10 else m.group(0))) + " ", s)
    s = s.replace("-", " ")
    words = [re.sub(r"(.)\1+", r"\1", w) for w in re.findall(r"[a-z]+", s)]   # LARIII -> lari, aaargh -> argh
    _LAUGH = _LAUGH or re.compile(r"^(?:h[aeiou]){2,}h?$|^(?:wk){2,}w?$|^(?:[aeiou]h){2,}$")
    joined = []
    for w in words:   # "he he he" -> "hehehe"
        if re.fullmatch(r"h[aeiou]", w) and joined and re.fullmatch(r"(?:h[aeiou])+", joined[-1]):
            joined[-1] += w
        else:
            joined.append(w)
    out = []
    for w in joined:   # hihihi / hehehe / wkwk / hahaha all mean "laugh"
        if _LAUGH.match(w):
            if not out or out[-1] != "#laugh":
                out.append("#laugh")
        else:
            out.append(w)
    return [w.replace("#", "") for w in out]


def _to16(x):
    n = int(len(x) * 16000 / SR_G)
    return np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)


def asr(x):
    segs, _ = _whisper().transcribe(_to16(x), language="id", beam_size=5, condition_on_previous_text=False)
    return " ".join(s.text.strip() for s in segs)


def protected_pause_seconds(audio):
    """Measure confirmed Whisper word boundaries for the protected name only."""
    segments, _ = _whisper().transcribe(_to16(audio), language="id", beam_size=5,
                                         word_timestamps=True, condition_on_previous_text=False)
    words = [(str(w.word).strip().lower().strip(".,!?;…-"), w.start, w.end)
             for seg in segments for w in (seg.words or ())]
    return max((b[1] - a[2] for a, b in zip(words, words[1:])
                if a[0] == "suster" and b[0] == "ngesot"), default=0.0)


def sim(a, b, chars=True):
    """Word-level similarity of a transcript to a line. chars=True also scores the space-free letter
    string (Whisper splits/merges words: 'menunggu mu dikos', 'cocol atas'); the swap checks use
    chars=False so a neighbour line can only 'win' on real words."""
    import difflib
    wa, wb = _norm_words(a), _norm_words(b)
    if not wa or not wb:
        return 0.0
    r = difflib.SequenceMatcher(None, wa, wb).ratio()
    if chars:
        ca, cb = "".join(wa), "".join(wb)
        k = 0.9 if len(wb) <= 3 else 0.85
        r = max(r, k * difflib.SequenceMatcher(None, ca, cb, autojunk=False).ratio())
    return r


def align_split(x, lines):
    """Split a multi-line take at the line boundaries found by Whisper word timestamps."""
    import difflib
    segs, _ = _whisper().transcribe(_to16(x), language="id", beam_size=5, word_timestamps=True,
                                    condition_on_previous_text=False)
    words = []
    for sg in segs:
        for w in (sg.words or []):
            for t in _norm_words(w.word):
                words.append((t, w.start, w.end))
    tgt, owner = [], []
    for i, l in enumerate(lines):
        for t in _norm_words(l):
            tgt.append(t); owner.append(i)
    sm = difflib.SequenceMatcher(None, tgt, [w[0] for w in words], autojunk=False)
    m = {}
    for a, b, n in sm.get_matching_blocks():
        for k in range(n):
            m[a + k] = b + k
    ends, starts = {}, {}
    for ti, wi in m.items():
        li = owner[ti]
        ends[li] = max(ends.get(li, 0), words[wi][2])
        starts[li] = min(starts.get(li, 1e9), words[wi][1])
    hop = int(0.01 * SR_G)
    e = np.array([np.sqrt(np.mean(x[i:i + hop] ** 2) + 1e-12) for i in range(0, len(x) - hop, hop)])
    cuts = []
    for i in range(len(lines) - 1):
        if i not in ends or (i + 1) not in starts:
            raise ValueError("alignment incomplete")
        a, b = ends[i], starts[i + 1]
        if b < a:
            a, b = b, a
        fa, fb = int(a * 100), max(int(a * 100) + 1, int(b * 100))
        fb = min(fb, len(e))
        k = fa + int(np.argmin(e[fa:fb])) if fb > fa else fa
        cuts.append(k * hop)
    bounds = [0] + cuts + [len(x)]
    return [x[bounds[i]:bounds[i + 1]] for i in range(len(lines))]


# ---------------------------------------------------------------- delivery isolation + whisper QA
import re as _re

ACTING = ("Ini rekaman dubbing film kartun komedi: kamu MEMERANKAN tokoh ini seperti aktor pengisi suara, BUKAN membacakan teks. "
          "Bicara seperti ngobrol sungguhan: naik-turun nada yang jelas, tekan kata penting, ada napas dan jeda alami, tempo berubah "
          "mengikuti emosi tiap kalimat. Dilarang datar, monoton, intonasi membaca daftar, atau terdengar seperti robot/pembaca berita. "
          # t877u: as funny as possible, still matching the scene's emotion (scared stays scared, just comically so)
          "Main SELUCU MUNGKIN: timing komedi (jeda sebentar sebelum punchline, ngegas lalu ngerem), reaksi lebay yang khas "
          "kartun, warna suara tokoh yang kuat; takut/panik tetap terdengar takut tapi kocak, bukan ceria.")
_WHISPER_RE = _re.compile(r"bisik|whisper|lirih|desis", _re.I)


def delivery_class(direction):
    """'whisper' only when the scene direction explicitly asks for it; everything else is 'normal'."""
    return "whisper" if _WHISPER_RE.search(direction or "") else "normal"


def voicing_stats(x, sr=SR_G):
    """(voiced_fraction, active_frames). Whispered speech has no pitch -> voiced fraction near 0;
    normal speech sits around 0.5-1.0 (measured on the Eps.2 takes: whispered lines were <= 0.11)."""
    hop, win = int(sr * 0.02), int(sr * 0.04)
    n = (len(x) - win) // hop
    if n < 3:
        return 1.0, 0
    rms = np.array([np.sqrt(np.mean(x[i * hop:i * hop + win] ** 2) + 1e-12) for i in range(n)])
    thr = max(0.01, 0.15 * float(np.percentile(rms, 95)))
    act = np.where(rms > thr)[0]
    lo, hi = int(sr / 400), int(sr / 70)
    voiced = 0
    for i in act:
        f = x[i * hop:i * hop + win]
        f = f - f.mean()
        ac = np.correlate(f, f, "full")[len(f) - 1:]
        if ac[0] > 0 and ac[lo:hi].max() / ac[0] > 0.45:
            voiced += 1
    return voiced / max(1, len(act)), len(act)


WHISPER_VOICED_MAX = 0.25


def is_whispered(x):
    vf, nact = voicing_stats(x)
    return nact >= 15 and vf < WHISPER_VOICED_MAX


def delivery_ok(direction, x):
    """False when a line that was NOT asked to be whispered came out whispered."""
    return delivery_class(direction) == "whisper" or not is_whispered(x)



SPLIT_MIN = 0.6     # every piece of a multi-line take must reach this ASR similarity with its own text
SINGLE_MIN = 0.45   # a one-line take must at least roughly say its text
SWAP_MARGIN = 0.1   # a piece that matches another line of the batch this much better is a swap
REVERIFY_MIN = 0.3  # produce-time re-check floor for archived lines (weak single takes were accepted >= this)


def verify_line(x, text, others=(), hyp=None):
    """Produce-time check of one finished line wav. Returns (ok, own_score, reason).
    Rejects a wav that does not say its text, or that says ANOTHER line of the same character
    (the swapped-dialogue bug: audio of line B archived under line A's text)."""
    hyp = asr(x) if hyp is None else hyp
    own = sim(hyp, text)
    for o in others:
        if o == text:
            continue
        so = sim(hyp, o, chars=False)
        if so >= SPLIT_MIN and so > own + SWAP_MARGIN:
            return False, own, f"audio matches another line ({so:.2f} > own {own:.2f}): {o[:40]!r}"
    if own < REVERIFY_MIN:
        return False, own, f"asr {own:.2f} < {REVERIFY_MIN}"
    return True, own, ""


def split_mismatches(parts, lines, scores=None):
    """Indices of split pieces that fail the hard gate: own-text similarity < SPLIT_MIN, or the piece's
    transcript matches a different line of the same batch better (by SWAP_MARGIN) than its own line."""
    if scores is None:
        scores = [sim(asr(p), t) for p, t in zip(parts, lines)]
    bad = []
    hyps = None
    for i, v in enumerate(scores):
        if v < SPLIT_MIN:
            bad.append(i)
            continue
        if hyps is None:
            hyps = [asr(p) for p in parts]
        own = sim(hyps[i], lines[i])
        if any(j != i and sim(hyps[i], lines[j], chars=False) > own + SWAP_MARGIN for j in range(len(lines))):
            bad.append(i)
    return bad


def gen_lines(cid, voice, persona, items, keyvars=("GEMINI_API_KEY_2", "GEMINI_API_KEY_3"), max_per_req=7, log=print,
              _no_retry=False, _accept_low=False, identity_lock=False):
    """Generate only the MISSING lines of one character, in chunks of <= max_per_req lines per
    request. Each take is split by silences; if any piece does not match its text (Whisper),
    the take is re-split with Whisper word alignment. Returns list of (text, status, score)."""
    CACHE.mkdir(parents=True, exist_ok=True)
    prompt_persona = persona
    if identity_lock:
        import drama_voice_identity as VI
        prompt_persona = VI.synthesis_persona(cid, voice, persona)
        for t, d in items:
            p = line_path(cid, t)
            expected = VI.identity(cid, voice, persona, t, delivery_class(d))
            if p.is_file() and not VI.matches(p, expected):
                VI.archive_previous(p)
    todo = [(t, d) for t, d in items if not line_path(cid, t).exists()]
    out = [(t, "cached", None) for t, d in items if line_path(cid, t).exists()]
    # Delivery isolation: a whisper instruction in a shared prompt bleeds onto the following lines
    # (Eps.2 whispered to the end). So whisper lines are batched ONLY with other whisper lines and
    # normal lines ONLY with normal lines, and every prompt states the register explicitly.
    redo = []
    chunks = []
    for cls in ("normal", "whisper"):
        sub = [(t, d) for t, d in todo if delivery_class(d) == cls]
        isolated = [item for item in sub if identity_lock and VI.exact_line_style(cid, item[0])]
        sub = [item for item in sub if not (identity_lock and VI.exact_line_style(cid, item[0]))]
        size = max_per_req if cls == "normal" else min(3, max_per_req)
        chunks += [(cls, sub[i:i + size]) for i in range(0, len(sub), size)]
        chunks += [(cls, [item]) for item in isolated]
    for cls, ch in chunks:
        lines = [t for t, _ in ch]
        dirs = [d for _, d in ch]
        spoken = [spoken_text(t) for t in lines]
        guide = _CONTINUOUS
        if identity_lock:
            guide += (" Untuk semua kalimat, pertahankan identitas pengisi suara, warna suara, usia, aksen "
                      "dan rentang nada alami sesuai profil tetap di awal. Arahan per kalimat hanya mengatur "
                      "akting, emosi, tempo dan volume; jangan menirukan atau berganti ke pengisi suara lain.")
        if spoken != lines:
            guide += " Ucapkan susterngesot sebagai satu bunyi sambung, tanpa jeda di tengah."
        if cls == "normal":
            reg = ("SEMUA kalimat diucapkan dengan SUARA NORMAL yang bersuara penuh dan berintonasi (bukan berbisik, "
                   "bukan desisan), volume percakapan biasa; emosi tiap kalimat hanya lewat nada dan tempo. " + ACTING)
        else:
            reg = "Kalimat-kalimat ini DIBISIKKAN pelan (suara berbisik), tapi tetap jelas terdengar."
        if len(lines) == 1:
            exact_style = VI.exact_line_style(cid, lines[0]) if identity_lock else None
            if exact_style:
                reg = ("Ini adegan horor serius, bukan komedi. Pertahankan identitas, warna dan rentang alami suara yang terkunci. "
                       "Ucapkan jelas; sampaikan tekstur serak dan ancaman tanpa menyisipkan kata lain.")
            persona_for_take = f"{prompt_persona}\n{exact_style}" if exact_style else prompt_persona
            prompt = f"{persona_for_take} {reg} {guide} Arahan: {dirs[0]}. Ucapkan persis kalimat ini saja:\n{spoken[0]}"
        else:
            dd = " ".join(f"Kalimat ke-{i + 1}: {d}." for i, d in enumerate(dirs))
            prompt = (f"{prompt_persona} {reg} {guide} Perankan {len(lines)} kalimat di bawah ini secara berurutan, masing-masing dengan "
                      f"emosinya sendiri. {dd} Beri jeda hening sekitar dua detik di antara setiap kalimat. Jangan "
                      "membacakan nomor atau keterangan apa pun, ucapkan hanya kalimatnya:\n" + "\n".join(spoken))
        raw_key = f"{VI.POLICY}|{VI.MODEL}|{cid}|{voice}|{prompt}" if identity_lock else f"{voice}|{prompt}"
        raw = CACHE / f"raw_{hashlib.sha1(raw_key.encode()).hexdigest()[:16]}.wav"
        if identity_lock:
            raw_proof = dict(policy=VI.POLICY, provider="gemini", model=VI.MODEL, character=cid,
                             voice=voice, prompt_sha256=hashlib.sha256(prompt.encode()).hexdigest())
            if raw.is_file() and not VI.matches(raw, raw_proof):
                VI.archive_previous(raw)
        if not raw.exists():
            # Stage Gemini bytes first so interrupted writes never become a cached response.
            if identity_lock:
                import tempfile
                with tempfile.TemporaryDirectory(dir=CACHE) as work:
                    received = Path(work) / "gemini.wav"
                    ok = tts_rotate(prompt, voice, str(received), keyvars, log=log, locked_model=VI.MODEL)
                    if ok:
                        VI.bind(received, raw_proof)
                        ok = VI.copy_verified(received, raw, raw_proof)
            else:
                ok = tts_rotate(prompt, voice, str(raw), keyvars, log=log)
            if not ok:
                if not identity_lock and edge_enabled():
                    # t859u: every Gemini model/key is out of quota -> free Edge TTS, one line per request,
                    # FLAGGED in fallback_lines.json so the next run with Gemini quota re-voices it.
                    for t, d in ch:
                        if protected_phrase(t) or len(t.split()) > edge_max_words():
                            out.append((t, "failed", None))   # long lines wait for Gemini quota
                        elif edge_line(cid, voice, t, d, line_path(cid, t), log=log):
                            out.append((t, "edge_fallback", None))
                        else:
                            out.append((t, "failed", None))
                    continue
                out += [(t, "failed", None) for t in lines]
                continue
            time.sleep(6)
        x = _read(raw)
        best = None
        for meth in ("silence", "align"):
            try:
                parts = [x] if len(lines) == 1 else (split_on_silence(x, len(lines)) if meth == "silence" else align_split(x, lines))
            except Exception as ex:
                log(f"  {cid}: {meth} split failed: {ex}")
                continue
            parts = [trim(p) for p in parts]
            sc = [sim(asr(p), t) for p, t in zip(parts, lines)]
            log(f"  {cid}: {meth} split scores {[round(v, 2) for v in sc]}")
            if best is None or min(sc) > min(best[1]):
                best = (parts, sc)
            if min(sc) >= 0.6 or len(lines) == 1:
                break
        if best is None:
            log(f"  {cid}: both splits failed for {len(lines)} line(s) -> per-line TTS fallback")
            _keep_take(raw)  # don't reuse an unsplittable batch take
            redo.extend(ch)
            continue
        if len(lines) > 1:
            # HARD gate per split part (BT-40 swapped dialogue): every piece must match ITS OWN text
            # (sim >= SPLIT_MIN) and must not match a neighbouring line better. Otherwise the cut points
            # are wrong (a piece holds the next/previous sentence) -> discard the whole batch take and
            # regenerate those lines one per request, so audio and subtitles can never be swapped.
            bad = split_mismatches(best[0], lines, best[1])
            if bad:
                log(f"  {cid}: split gate failed on part(s) {bad} (scores {[round(v, 2) for v in best[1]]}) "
                    f"-> discard batch take, regenerate {len(lines)} line(s) one per request")
                _keep_take(raw)
                out += [(t, "split_rejected", round(v, 2)) for t, v in zip(lines, best[1])]
                redo.extend(ch)
                continue
        elif best[1][0] < (REVERIFY_MIN if _accept_low else SINGLE_MIN):
            log(f"  {cid}: single take does not match its text (asr {best[1][0]:.2f}) -> discard: {lines[0][:40]!r}")
            _keep_take(raw)
            out.append((lines[0], "asr_rejected", round(best[1][0], 2)))
            redo.extend(ch)
            continue
        for (t, d), p, v in zip(ch, best[0], best[1]):
            if not delivery_ok(d, p):
                vf, _ = voicing_stats(p)
                log(f"  {cid}: line came out whispered (voiced {vf:.2f}) but was not marked whisper -> discarded, regenerated alone: {t[:40]!r}")
                out.append((t, "whispered_discarded", round(v, 2)))
                redo.append((t, d))
                _keep_take(raw)  # never reuse a cached take that bled into whisper
                continue
            import drama_audio_qa as QA
            probs, dur, db = QA.line_audio_problems(t, p, SR_G, v)
            if protected_phrase(t) and protected_pause_seconds(p) > 0.25:
                probs = [*probs, "jeda di tengah suster ngesot"]
            if probs:
                log(f"  {cid}: voice QA failed ({'; '.join(probs)}): {t[:40]!r}")
                out.append((t, "qa_rejected", round(v, 2) if v is not None else None))
                redo.append((t, d))
                _keep_take(raw)
                _keep_take(line_path(cid, t))
                continue
            if v is not None and v < QA.ASR_MIN:
                log(f"  {cid}: ASR warning ({v:.2f} < {QA.ASR_MIN}), accepting (volume/duration OK): {t[:40]!r}")
            line = line_path(cid, t)
            if identity_lock:
                import tempfile
                with tempfile.TemporaryDirectory(dir=CACHE) as work:
                    fresh = Path(work) / line.name
                    _write(fresh, p)
                    expected = VI.identity(cid, voice, persona, t, delivery_class(d))
                    VI.bind(fresh, expected)
                    if not VI.copy_verified(fresh, line, expected):
                        raise RuntimeError(f"kunci suara: gagal menyimpan bukti untuk {cid}")
            else:
                _write(line, p)
            out.append((t, "generated", round(v, 2)))
    # isolated retry (one line per request); up to 3 extra attempts, rotates keys, never writes bad audio
    if redo and not _no_retry:
        out = [o for o in out if o[1] not in ("whispered_discarded", "qa_rejected", "split_rejected", "asr_rejected")]
        left = redo
        retry_keys = tuple(keyvars)
        for attempt in range(3):
            if not left:
                break
            log(f"  {cid}: isolated voice-QA retry {attempt + 1}/3 for {len(left)} line(s)")
            # The prior request may have succeeded at the API but produced a rejected take.
            # Start the isolated retry on a different key; tts_rotate still honors model cooldowns.
            import drama_keys
            ordered_keys = drama_keys.rotate_key_names(retry_keys, attempt + 1)
            # Keep the existing single-line verification and cap; never publish a rejected take.
            more = gen_lines(cid, voice, persona, left, keyvars=ordered_keys, max_per_req=1, log=log, _no_retry=True,
                             _accept_low=attempt == 2, identity_lock=identity_lock)
            out += [o for o in more if o[1] not in ("whispered_discarded", "qa_rejected", "failed", "asr_rejected")]
            have = {o[0] for o in out if line_path(cid, o[0]).exists()}
            left = [(t, d) for t, d in left if t not in have]
        if left:
            log(f"  {cid}: giving up on {len(left)} line(s) after capped retries (will retry next run)")
            out += [(t, "failed", None) for t, _ in left]
    return out


DEAD_KEYS = set()          # keys that are out of quota on EVERY model (voices_stage stops asking)
DEAD_PAIRS = set()         # (model, keyvar) pairs that returned 429
DEAD_MODELS = set()        # models that do not exist / are not allowed for TTS (404/400)
EDGE_USED = []             # lines voiced by the Edge fallback in this process

# t882u: ONE TTS model for every drama voice in every repo. Mixing models changes the timbre of the same prebuilt
# voice (the deleted Nicol Ep1 used gemini-3.1-flash-tts and sounded like another person). When every key is out of
# quota the line waits for the next run (or the Edge fallback below) instead of switching Gemini model.
# DRAMA_TTS_MODELS may add models explicitly (tests / emergencies only).
DEFAULT_MODELS = ("gemini-2.5-flash-preview-tts",)


def tts_models():
    """Model rotation order. Env DRAMA_TTS_MODELS (comma list) or DRAMA_TTS_MODEL (first) override."""
    env = [m.strip() for m in (os.environ.get("DRAMA_TTS_MODELS") or "").split(",") if m.strip()]
    first = (os.environ.get("DRAMA_TTS_MODEL") or "").strip()
    out = []
    for m in ([first] if first else []) + env + list(DEFAULT_MODELS):
        if m and m not in out:
            out.append(m)
    return out


def _refresh_dead_keys(keyvars, models=None):
    live_models = [m for m in (models or tts_models()) if m not in DEAD_MODELS]
    for kv in keyvars:
        if all((m, kv) in DEAD_PAIRS for m in live_models):
            DEAD_KEYS.add(kv)


def _load_cooldowns():
    try:
        import drama_keys
        for pair in drama_keys.cooled_pairs():
            DEAD_PAIRS.add(pair)   # (model, keyvar) still out of quota from an earlier run
    except Exception:  # noqa
        pass


_COOLDOWNS_LOADED = []


def tts_rotate(prompt, voice, out_wav, keyvars, log=print, _sleep=time.sleep, locked_model=None):
    """Walk the full pool before retrying temporary failures once."""
    import drama_keys
    if not _COOLDOWNS_LOADED:
        _COOLDOWNS_LOADED.append(1)
        _load_cooldowns()
    models = (locked_model,) if locked_model else tts_models()
    pending = [(m, k) for m in models for k in keyvars
               if k not in DEAD_KEYS and (m, k) not in DEAD_PAIRS]
    for attempt in range(2):
        retry = []
        for model, kv in pending:
            if model in DEAD_MODELS:
                continue
            if tts(prompt, voice, out_wav, model=model, keyvar=kv):
                return True
            code = LAST_HTTP
            if code == 429:
                log(f"  quota limit on {kv} ({model}), trying next")
                if attempt == 0 and LAST_DELAY is not None and LAST_DELAY <= 60:
                    retry.append((model, kv, LAST_DELAY))
                else:
                    DEAD_PAIRS.add((model, kv))
                    drama_keys.mark_exhausted(model, kv, delay=LAST_DELAY)
            elif code == 404:
                DEAD_MODELS.add(model)
            elif code in (500, 502, 503, 504, None) and not attempt:
                retry.append((model, kv, 4))
        retry = [r for r in retry if r[0] not in DEAD_MODELS]
        if not retry:
            break
        _sleep(max(delay for _, _, delay in retry))
        pending = [(m, k) for m, k, _ in retry]
    _refresh_dead_keys(keyvars, models)
    return False


# ---------------------------------------------------------------- Edge TTS last resort (flagged)
EDGE_FLAG = Path(__file__).resolve().parent / "drama_assets" / "v3" / "fallback_lines.json"
EDGE_MALE, EDGE_FEMALE = "id-ID-ArdiNeural", "id-ID-GadisNeural"
FEMALE_GEMINI = {"Aoede", "Kore", "Leda", "Zephyr", "Autonoe", "Callirrhoe", "Despina", "Erinome", "Gacrux",
                 "Laomedeia", "Pulcherrima", "Sulafat", "Vindemiatrix", "Achernar"}


def edge_enabled():
    return (os.environ.get("DRAMA_TTS_EDGE_FALLBACK", "1").strip().lower() not in ("0", "false", "no", ""))


def edge_max_words():
    try:
        return int(os.environ.get("DRAMA_TTS_EDGE_MAX_WORDS") or 6)
    except ValueError:
        return 6


def _edge_params(cid, voice):
    """Two Indonesian Edge voices only, so characters are told apart by a stable pitch/rate per character."""
    h = int(hashlib.sha1(cid.encode()).hexdigest()[:6], 16)
    base = EDGE_FEMALE if voice in FEMALE_GEMINI else EDGE_MALE
    pitch = (h % 9 - 4) * 4          # -16..+16 Hz
    rate = (h // 9 % 5 - 2) * 4      # -8..+8 %
    return base, f"{pitch:+d}Hz", f"{rate:+d}%"


def _edge_synth(text, ev, pitch, rate, mp3):   # isolated for tests
    import subprocess
    r = subprocess.run([sys.executable, "-m", "edge_tts", "--voice", ev, "--pitch", pitch, "--rate", rate,
                        "--text", text, "--write-media", str(mp3)], capture_output=True, timeout=90)
    return r.returncode == 0 and Path(mp3).is_file() and Path(mp3).stat().st_size > 1000


def edge_line(cid, voice, text, direction, out_path, log=print):
    import subprocess, tempfile
    ev, pitch, rate = _edge_params(cid, voice)
    with tempfile.TemporaryDirectory() as td:
        mp3 = Path(td) / "e.mp3"
        try:
            if not _edge_synth(text, ev, pitch, rate, mp3):
                log(f"  edge fallback failed for {cid}: {text[:40]!r}")
                return False
            Path(out_path).parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp3), "-ac", "1", "-ar", str(SR_G),
                            "-sample_fmt", "s16", str(out_path)], check=True, timeout=60)
        except Exception as e:  # noqa
            log(f"  edge fallback error {type(e).__name__} for {cid}")
            return False
    EDGE_USED.append(dict(cid=cid, text=text, file=Path(out_path).name))
    try:
        cur = json.loads(EDGE_FLAG.read_text()) if EDGE_FLAG.exists() else {"lines": []}
        if not any(x["file"] == Path(out_path).name for x in cur["lines"]):
            cur["lines"].append(dict(cid=cid, text=text, file=Path(out_path).name, voice=ev,
                                     at=time.strftime("%Y-%m-%d %H:%M")))
        EDGE_FLAG.parent.mkdir(parents=True, exist_ok=True)
        EDGE_FLAG.write_text(json.dumps(cur, ensure_ascii=False, indent=1))
    except Exception:  # noqa
        pass
    log(f"  EDGE TTS fallback (flagged, re-voiced later with Gemini): {cid} {text[:40]!r}")
    return True


def edge_flagged_files():
    try:
        return {x["file"] for x in json.loads(EDGE_FLAG.read_text())["lines"]}
    except Exception:  # noqa
        return set()


def unflag_edge(name):
    try:
        cur = json.loads(EDGE_FLAG.read_text())
        cur["lines"] = [x for x in cur["lines"] if x["file"] != name]
        EDGE_FLAG.write_text(json.dumps(cur, ensure_ascii=False, indent=1))
    except Exception:  # noqa
        pass
