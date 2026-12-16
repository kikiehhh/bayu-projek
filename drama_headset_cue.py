"""Original Suzuki funkot reveal: headphones spill -> full phone-friendly mix.

The release time is derived from the same frame as the handoff, not from a
subtitle or approximate cut. The returned mono-compatible stem is for a
deliberately authored decoy scene only; don't use it as generic horror music.
"""
from __future__ import annotations
import numpy as np
from scipy.signal import butter, sosfilt
from drama_music_rs import track_sirene
from drama_music_synth import SR

def check_headset_dialogue(release_s: float, spoken_windows):
    """Fail preflight if authored speech competes with the reaction or first hit."""
    quiet_start, quiet_end = release_s - 1.0, release_s + .65
    for start, end in spoken_windows:
        if end < start:
            raise ValueError("invalid speech interval")
        if start < quiet_end and end > quiet_start:
            raise ValueError("dialogue overlaps the Suzuki reaction or first bass hit")
    return quiet_start, quiet_end

def headset_reveal(seconds: float, release_s: float, *, spoken_windows=()):
    if not (0.15 < release_s < seconds <= 20):
        raise ValueError('release must be strictly inside the visual cue')
    check_headset_dialogue(release_s, spoken_windows)
    count = round(seconds * SR)
    edge = round(release_s * SR)
    master = np.asarray(track_sirene(dur=max(16, seconds+4)), dtype=np.float64)
    mono = master.mean(axis=1) if master.ndim == 2 else master
    def band(hz, mode):
        return sosfilt(butter(2, hz, btype=mode, fs=SR, output='sos'), mono)
    # ~100-240 Hz punch plus harmonics, not just <70 Hz sub-bass a phone loses.
    amp = band([92,240],'bandpass')
    fundamentals = band([45,94],'bandpass')
    mids = band([255,4300],'bandpass')
    full = np.tanh(2.6*(.82*band(75,'highpass') + .90*amp + .22*fundamentals + .16*mids))
    full *= .45 / max(.01,np.max(np.abs(full)))
    leak = .09 * band([350,1650],'bandpass')[SR:SR+edge]
    audio = np.concatenate([leak,full[:count-edge]])
    # 7ms handoff avoids a digital click but places the first kick on the frame.
    attack = round(.007*SR); audio[edge:edge+attack] *= np.linspace(0,1,attack)
    end = round(.095*SR); audio[-end:] *= np.linspace(1,0,end)
    return np.asarray(audio,np.float32)
