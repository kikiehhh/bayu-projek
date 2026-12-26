"""Ep25 only: reuse the existing approved score and a knock isolated from the exact public Bayu22 master.

Knock source: owner archive SHA256 911ecb43eb3f175a1ea9fab4a9794fb66784a006ed9ade5a7b5e2aaea3ea3667,
293.80-294.05 seconds. Retimed copies of this same short recording produce the authored reply.
No new music or effects are synthesized.
"""
import base64
import subprocess
from hashlib import sha256
import numpy as np
import drama_soundscape as H

_KNOCK = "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"
_KNOCK_SHA = "1628eebd13f40e73bb142b54b8849a44ea378fe4da2262247ff6d71555b0533e"

# User-approved 32s nonmusical corridor ambience, encoded to Opus.
# Source recordings: Howling wind (Tvabutzku1234, CC0),
# Rusty metal door clasp (stephan, public domain), Heartbeat mitral valve
# 150 bpm (ezwa, public domain) on Wikimedia Commons.
# The following CC0 foley recordings were trimmed/faded, not synthesized:
# Joseph SARDIN, Strident Laughter and Fast Steps on Concrete, BigSoundBank.
# nick121087, Demonic Woman Scream, Wikimedia Commons / Freesound.
from pathlib import Path
from functools import lru_cache

_ASSETS = Path(__file__).resolve().parent / "assets" / "sfx" / "ep25_review"
_FILES = {
    "lorong-approved.ogg":"b50d02427973f5c2555899e608f777e4cbf5581e97597ca0870e8dd1e6096844",
    "kunti-laugh.ogg":"a27c4d5312df036810fc94336986ce62247f968cc4444268b0b68ca123343cd2",
    "sundel-scare.ogg":"11092be9af587b8b3cd504cea0e3177fa56831d2174ef8f836aa58a4b11fc98e",
    "fast-steps.ogg":"bbfc31b5c17689cf87df07fa5afd3350ca93dd39b896e5446f112854e5146d2a",
}
@lru_cache(maxsize=12)
def _decode(file,sr,channels):
    data=(_ASSETS/file).read_bytes()
    if sha256(data).hexdigest()!=_FILES[file]:
        raise RuntimeError("Bayu23 recorded audio integrity mismatch: "+file)
    raw=subprocess.run(["ffmpeg","-v","error","-i","pipe:0","-f","f32le","-ac",str(channels),"-ar",str(sr),"pipe:1"],input=data,capture_output=True,check=True).stdout
    p=np.frombuffer(raw,np.float32)
    if not len(p) or not np.isfinite(p).all():
        raise ValueError("Empty or invalid source recording")
    return p.reshape(-1,channels)

def palette(name,sr):
    if name == "langkah-semen":
        # Existing licensed concrete-footstep recording, no synthesis.
        step=_decode("fast-steps.ogg",sr,1)
        return np.repeat(step,2,axis=1)*(.38/max(.001,float(np.max(np.abs(step)))))
    if name not in H.SCORE_NAMES and name not in H.BEDS:
        raise KeyError("No recorded approved asset for "+name)
    bed=_decode("lorong-approved.ogg",sr,2)
    # Stronger audible level during gaps; existing soundscape ducking/limiter
    # continues to protect speech. No new music is synthesized.
    return bed * (.43/max(.001,float(np.max(np.abs(bed)))))

# Joseph SARDIN, Electric switch, BigSoundBank CC0, a 0.24 sec edit:
# https://bigsoundbank.com/electric-switch-s0026.html
_SWITCH="T2dnUwACAAAAAAAAAAA+XWOpAAAAAB1NHOYBE09wdXNIZWFkAQE4AcBdAAAAAABPZ2dTAAAAAAAAAAAAAD5dY6kBAAAAp9tPBgFnT3B1c1RhZ3MMAAAATGF2ZjYxLjcuMTAzAwAAAB0AAABlbmNvZGVyPUxhdmM2MS4xOS4xMDEgbGlib3B1cwoAAAB0aXRsZT0wMDI2GAAAAGVuY29kZWRfYnk9aVR1bmVzIHY2LjAuNE9nZ1MABDguAAAAAAAAPl1jqQIAAADmyC/mDSUmJicmSDo9RzkuJy1oC+TBNuzI4kndeZcppog/ZdMws6cAAAAAAKR86Z/QgRwTkPy8aAgUTwYATc41sbn6BEfUZyNzxcZiuU7VPN5wDs7IkPxrGKR+6S9oCK5x+oYs8TvK8x0G1VWnZSJJgstyG9rJxEogEzn+DyxGfoS6aGgIroTjK8Qa/y/6Drc0SZIhKdWL4fsdZ5Z7NnArVdT8w2v1V1CtVmgIroSI144oiFTocDEbr6LMJCDls+RJRgjEeECURjh62gwKmqvfaIAHZOlAlYQ67rTPPTydT/JYmXXFGUrVOWPDAMgRQ44D33egGefFBDKeWwk6lnMCLCASJAkkoT8JafUC7N5YwJFHJyr56SkYaIVSwAbCVxS8RucUeHw8gJdEqdBpkrvkUGKNQSBdLx4w4TooQyzLiYM5MJMQYjSKEjneRJbhuTQ5GWiOa0BSnv67NIzCC+zJfN5Fp6aI5T9m7NzHmhCvJtJq27L9MYESZU3xB1blLDMulVDkK5N10/fx7Eol1oRoh8w9czhauRRIPyqIwIacvlfetjzqO1CIzKHCZVRWYIAcjjW5/9g5Ee8Hi8zpbHbx+K9FSMcMWy3EIuSFeXP6+mXyhjOej2gURBRSXLLSlornItROSVu++aZBG7r3hZV9aRlLXrqd83UOlvUoQat1GWLm+xv7KV+RWizV72eBv2gL+nPdDaXFMB6BACdaS9flCzXG6SKHlNItgbQNA1ORNl8Vq5GfbzwmqHCDPX1oCUmPbUeqsJsT8hR2dsNWPuK6Ceh+ZfQYKx3IUC5UC+8lyXVg3ChoB9CkxSNRvMtSPI5Kz/tYAr7tRlDuGHueRizcyuSuMi/7wjQ/N3910p3XSlA="
_SWITCH_SHA="3f2ec4cf05b54633165ab4b495ecc203a26961abcdeacd1a0c9eb0c6b102ff36"

def sfx(name,sr):
    if name in ("phone_on","phone_off"):
        data=base64.b64decode(_SWITCH)
        if sha256(data).hexdigest()!=_SWITCH_SHA:
            raise RuntimeError("Recorded flashlight click changed")
        raw=subprocess.run(["ffmpeg","-v","error","-i","pipe:0","-f","f32le","-ac","1","-ar",str(sr),"pipe:1"],input=data,capture_output=True,check=True).stdout
        audio=np.frombuffer(raw,np.float32)
        return audio*(.44/max(.001,float(np.max(np.abs(audio)))))
    names={"kunti_voice_laugh":("kunti-laugh.ogg",.66),
           "scream_f":("sundel-scare.ogg",.64),
           "ghost_reveal":("sundel-scare.ogg",.58),
           "run_steps":("fast-steps.ogg",.38)}
    file,peak=names[name]
    audio=_decode(file,sr,1)[:,0]
    return audio * (peak/max(.001,float(np.max(np.abs(audio)))))

def knocks(name,sr):
    data=base64.b64decode(_KNOCK)
    if sha256(data).hexdigest()!=_KNOCK_SHA:
        raise RuntimeError("Recorded knock changed")
    raw=subprocess.run(["ffmpeg","-v","error","-i","pipe:0","-f","f32le","-ac","1","-ar",str(sr),"pipe:1"],input=data,capture_output=True,check=True).stdout
    clip=np.frombuffer(raw,np.float32)
    out=np.zeros(round(sr*1.45),np.float32)
    for at in (.03,.25,.91) if name=="quiet_knocks" else (.03,):
        start=round(at*sr)
        out[start:start+len(clip)]+=clip
    return out
