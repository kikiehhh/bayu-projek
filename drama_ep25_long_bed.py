"""Extended edit of existing approved nonmusical hospital ambience. No audio payload."""
from functools import lru_cache
import numpy as np
import drama_ep25_recorded_audio as REC
import drama_soundscape as H

@lru_cache(maxsize=2)
def extended_bed(sr):
    """A changing 600s edit of the approved real ambience, no added music.
    Vary source excerpts and wet/dry levels; use smooth overlapping joins."""
    raw=REC._decode("lorong-approved.ogg",sr,2)
    count=round(600*sr); out=np.zeros((count,2),np.float32)
    rng=np.random.default_rng(25); at=0
    cross=max(1,round(2.4*sr))
    while at<count:
        n=min(round(float(rng.uniform(14,26))*sr),count-at)
        if n<1:break
        offset=int(rng.integers(0,len(raw)))
        speed=float(rng.uniform(.94,1.06)); inds=(offset+np.arange(n)*speed)%len(raw)
        base=inds.astype(np.int64); frac=(inds-base).astype(np.float32)[:,None]
        clip=raw[base]*(1-frac)+raw[(base+1)%len(raw)]*frac
        clip*=np.float32(rng.uniform(.72,1.0))
        if at:
            m=min(cross,n); f=np.linspace(0.,1.,m,dtype=np.float32)[:,None]
            out[at:at+m]=out[at:at+m]*(1-f)+clip[:m]*f
            out[at+m:at+n]=clip[m:]
        else:out[at:at+n]=clip
        if at+n>=count:break
        at+=max(1,n-cross)
    return out*(.43/max(.001,float(np.max(np.abs(out)))))



def palette(name,sr):
    if name=="langkah-semen": return REC.palette(name,sr)
    if name not in H.SCORE_NAMES and name not in H.BEDS: raise KeyError(name)
    return extended_bed(sr)
