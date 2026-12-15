"""Original, low-register scene music for Bayu/Nicol. No external samples."""
from math import gcd

import numpy as np
from scipy.signal import butter, sosfilt, resample_poly

SR=44100
TAU=2*np.pi
SCORES={
 "bayu-besi-berbisik":(24, -25, "Bayu — genggam tegang logam sumbang; bersembunyi hingga hampir senyap"),
 "nicol-denyut-tak-selesai":(20, -26, "Nicol — denyut berat tak kunjung selesai dan ketukan tak rata"),
 "dinding-merapat":(16, -27, "Cadangan klaustrofobik — interval rapat, dinding terasa makin dekat"),
 "lorong-bernapas":(28, -29, "Cadangan dread lambat — ombak rendah, dengung jauh, banyak ruang dialog"),
 "lari-tanpa-jalan":(16, -25, "Cadangan kejaran — pola denyut 3+3+2, tanpa hit mendadak"),
 "jejak-belum-terjawab":(18, -30, "Cadangan penyelidikan — motif samar, ketegangan sedang tanpa ancaman besar"),
 "padam-lorong-besi":(18, -25, "Rumah sakit padam — angin sempit, nada rendah tak selaras, gesekan besi pelan"),
}


def _grid(seconds):
    return np.arange(round(SR*seconds),dtype=np.float64)/SR


def _pan(out, values, at, pan=0):
    n=len(out); frames=np.arange(len(values))+round(at*SR)
    wrap=frames%n
    phase=(pan+1)*np.pi/4
    np.add.at(out[:,0],wrap,values*np.cos(phase))
    np.add.at(out[:,1],wrap,values*np.sin(phase))


def _shape(t, attack, finish, decay=0):
    n=len(t)/SR
    a=np.sin(np.clip(t/attack,0,1)*np.pi/2)**2
    b=np.sin(np.clip((n-t)/finish,0,1)*np.pi/2)**2
    return a*b*np.exp(-decay*t)


def _bed(t,left,right,pan=.1):
    return np.column_stack((left*(1-pan)+right*pan,right*(1-pan)+left*pan))


def _wave(t, freq, seconds, phase=0, drift=0):
    # Round the cycle count to an integer so that every oscillator wraps cleanly.
    f=round(freq*seconds)/seconds
    return np.sin(TAU*f*t+phase+drift*np.sin(TAU*t/seconds*3+phase))


def _noise(t,rng,lo,hi):
    samples=rng.standard_normal(len(t))
    band=butter(2,[lo,hi],fs=SR,btype="bandpass",output="sos")
    flow=sosfilt(band,np.tile(samples,2))[len(t):]
    return flow/(flow.std()+1e-10)


def _metal(out,at,dur,base,rng,gain,pan):
    t=_grid(dur)
    # Soft bow onset plus inharmonic plate modes; no clank or hard transient.
    ring=sum(v*np.sin(TAU*f*base*t+(u*.33)*np.sin(TAU*(5+u*.4)*t))
             for u,(f,v) in enumerate([(1,.46),(1.071,.34),(1.489,.22),(2.143,.14),(2.764,.07)]))
    ring=(ring*.82+_noise(t,rng,260,980)*.075)
    _pan(out,ring*_shape(t,min(1.1,dur*.22),dur*.42,.33)*gain,at,pan)


def _pulse(out,at,dur,center,gain,pan=0,soft=.075):
    t=_grid(dur)
    p=TAU*(center*t+1.75*(1-np.exp(-2.2*t)))
    tone=.85*np.sin(p)+.18*np.sin(p*2.013)+.082*np.sin(p*2.962)
    _pan(out,tone*_shape(t,soft,min(dur*.44,.3),3.3)*gain,at,pan)


def _tap(out,at,gain,pan,rng):
    t=_grid(.28)
    soft=_noise(t,rng,240,1180)*.35+np.sin(TAU*(319*t-84*t*t))*.24
    _pan(out,soft*_shape(t,.038,.066,14)*gain,at,pan)


def _circulate(x,smear=1):
    y=x.copy()
    for n,(sec,c) in enumerate([(.032,.11),(.074,.067),(.119,.049),(.179,.058),(.277,.045),(.376,.029)]):
        y[:,n%2]+=np.roll(x[:,1-n%2],round(sec*SR))*c*smear
    return y


def _make(name,seconds,idx):
    rng=np.random.default_rng(820251+idx*8315)
    t=_grid(seconds); h=TAU*t/seconds
    x=np.zeros((len(t),2))
    if name=="bayu-besi-berbisik":
        # Drowned anchor + clashing metal plate dyads; middle recedes under dialogue.
        swell=(.53+.47*np.cos(h+.42))**2.2
        rest=.014 + .25*swell
        x=_bed(t,rest*(.6*_wave(t,49.9,seconds,0,.26)+.23*_wave(t,71.0,seconds,.7,.53)),
                 rest*(.61*_wave(t,50.7,seconds,.48,.29)+.19*_wave(t,68.8,seconds,.92,.63)),.09)
        for at,dur,base,gain,pan in [
            (1.0,5.8,110,.37,-.42),(3.6,8,117,.34,.44),(7.65,6.0,156,.28,-.18),
            (16.4,4.4,103,.35,.22),(18.75,5.8,116,.38,-.52),(22.8,3.6,147,.28,.34)
        ]:
            _metal(x,at,dur,base,rng,gain,pan)
        for j in (0,1):x[:,j]+=.034*_noise(t,rng,190,710)*(.15+swell)
        return _circulate(x,1.15)
    if name=="nicol-denyut-tak-selesai":
        swing=.33+.19*np.cos(h*2+.42)+.16*np.sin(h*3)
        for j in (0,1):
            x[:,j]=swing*(.19*_wave(t,51.8+j*.33,seconds,.43*j,1.4)+
                          .05*_wave(t,78.2+j*.4,seconds,.91*j,.19))
            x[:,j]+=.019*_noise(t,rng,97,370)*(.56+.44*np.cos(h+j))
        positions=[.15,1.1,2.95,3.40,5.6,7.05,7.67,10.5,11.73,13.9,14.29,16.7,18.56,19.2]
        for i,at in enumerate(positions):
            _pulse(x,at,1.28 if i%5==0 else .84,51 if i%3 else 47.85,.25 if i%5==0 else .17,(i%3-1)*.12)
            if i%3!=1:
                _tap(x,at+.29+(i%4)*.067,.104 if i%6==0 else .066,(-1)**i*.44,rng)
        for at,pan in [(5.12,.49),(12.95,-.39),(18.0,.29)]:
            _metal(x,at,2.54,89.55,rng,.155,pan)
        return _circulate(x,.55)
    if name=="dinding-merapat":
        for j in (0,1):
            swell=(.35+.65*(.5+.5*np.sin(h*2+j*.38)))
            rough=.79+.21*np.sin(TAU*t*(round(7.65*seconds)/seconds)+j*.71)
            x[:,j]=swell*rough*(.31*_wave(t,58.3+j*.39,seconds,j,.43)+
                                  .18*_wave(t,62.25+j*.42,seconds,.41*j,.56)+
                                  .085*_wave(t,172.1,seconds,-j*.46,.74))
            x[:,j]+=.035*_noise(t,rng,240,680)*swell
        for i,at in enumerate([1.77,5.8,9.03,13.78]):
            _metal(x,at,3.2,132+4*i,rng,.124,(-1)**i*.52)
        return _circulate(x,.35)
    if name=="lorong-bernapas":
        swell=(.5+.5*np.cos(h-pi_6))**2
        for j in (0,1):
            x[:,j]=(.06+.32*swell)*(.56*_wave(t,42.2+j*.25,seconds,.29*j,.56)+
                                     .27*_wave(t,64.4+j*.36,seconds,.7*j,.59))
            drift=(.5+.5*np.sin(h*2+j*.81))**2
            x[:,j]+=.064*drift*_noise(t,rng,110,400)+.016*_noise(t,rng,490,1100)
        for at,base,pan in [(3.0,86,-.31),(12.1,94,.4),(20.6,81,-.46)]:
            _metal(x,at,7.0,base,rng,.16,pan)
        return _circulate(x,1.45)
    if name=="lari-tanpa-jalan":
        for j in (0,1):
            x[:,j]=(.051+.045*np.sin(h*4+j*.4))*(_wave(t,48.1,seconds,j,.35)+.2*_wave(t,91.6+j*.2,seconds,j*.4))
        for at0 in range(0,16,4):
            for i,off in enumerate([0,.77,1.5,2.21,2.75,3.27,3.57]):
                _pulse(x,at0+off,.58 if i in {0,2,4} else .30,54 if i%2 else 48,.263 if i in {0,2,4} else .11,(i%3-1)*.17,soft=.033)
                if i in {1,3,5,6}:_tap(x,at0+off+.07,.10 if i==3 else .075,(-1)**i*.35,rng)
            _metal(x,at0+1.22,2.2,130.4,rng,.17,-.16)
        return _circulate(x,.55)
    if name=="padam-lorong-besi":
        # Original synth only: uneven air, detuned drone, and soft bowed-metal accents.
        for j in (0,1):
            swell=.23+.42*(.5+.5*np.sin(h*2+j*.48))**2
            x[:,j]=swell*(.31*_wave(t,54.8+j*.27,seconds,.23*j,.9)+
                           .24*_wave(t,61.3-j*.19,seconds,.57*j,.63))
            x[:,j]+=(.025+.052*(.5+.5*np.sin(h*3+j*.54))**3)*_noise(t,rng,155,720)
        for at, dur, pitch, gain, pan in [(1.05,3.8,85,.16,-.34),(5.4,5.0,112,.17,.40),
                                           (10.6,3.2,92,.14,-.26),(14.2,3.3,105,.15,.29)]:
            _metal(x,at,dur,pitch,rng,gain,pan)
        return _circulate(x,.84)
    # Sparse investigation motif with open fifths and avoid horror's accent layer.
    for j in (0,1):
        swell=.43+.15*np.cos(h+j*.5)+.15*np.sin(h*2)
        x[:,j]=swell*(.19*_wave(t,68.4+j*.19,seconds,j,.13)+.12*_wave(t,102.5,seconds,.62*j,.24))
        x[:,j]+=.026*_noise(t,rng,175,780)*(.72+.28*np.cos(h*2+j))
    for at,f,pan in [(.8,131,-.37),(2.35,164,.2),(5.38,147,.34),(8.26,123,-.37),(12.14,131,.35),(14.35,155,-.2),(16.7,104,.23)]:
        z=_grid(1.9); soft=(.67*np.sin(TAU*f*z)+.18*np.sin(TAU*f*2.004*z)+.064*np.sin(TAU*f*2.997*z))
        _pan(x,soft*_shape(z,.13,.40,2.45)*.16,at,pan)
    return _circulate(x,1.15)


pi_6=np.pi/6


def render(name, sr=SR):
    """Return float32 stereo (frames, 2) at authored, narration-safe levels."""
    if not isinstance(sr,int) or not 8000<=sr<=192000:
        raise ValueError("Unsupported sample rate")
    seconds, _, _=SCORES[name]
    x=_make(name,seconds,list(SCORES).index(name))
    n=len(x)
    # Warm and primarily low-frequency, leaving dialogue presence unmasked.
    sos=butter(2,[35,1580],fs=SR,btype="bandpass",output="sos")
    x=sosfilt(sos,np.tile(x,(2,1)),axis=0)[n:]
    if sr!=SR:
        common=gcd(SR,sr)
        x=resample_poly(np.tile(x,(3,1)),sr//common,SR//common,axis=0)[seconds*sr:seconds*sr*2]
    # A 4 ms cosine bridge joins the exact decoded endpoints without an audible gap.
    bridge_frames=round(sr*.004)
    z=np.linspace(0,np.pi/2,bridge_frames)
    cross=np.sin(z)**2
    join=(x[0]+x[-1])/2
    x[:bridge_frames]=join*(1-cross[:,None])+x[:bridge_frames]*cross[:,None]
    x[-bridge_frames:]=join*cross[:,None]+x[-bridge_frames:]*(1-cross[:,None])
    power=float(np.sqrt(np.mean(x*x)))
    peak=float(np.max(np.abs(x)))
    rms_db={"bayu-besi-berbisik":-28,"nicol-denyut-tak-selesai":-29,"dinding-merapat":-29,
            "lorong-bernapas":-31,"lari-tanpa-jalan":-28,"jejak-belum-terjawab":-32,"padam-lorong-besi":-27}[name]
    x*=min(10**(rms_db/20)/max(power,1e-10),10**(-11/20)/max(peak,1e-10))
    return x.astype(np.float32)
