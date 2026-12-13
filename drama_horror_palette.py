"""Original foley and underscoring for Bayu/Nicol, synthesized locally."""

from math import gcd

import numpy as np
from scipy.signal import butter, chirp, resample_poly, sosfilt

SR = 44100
TAU = 2*np.pi
PALETTE = {
    "lorong-senyap-loop": (16, -27, "Lorong kosong: dengung rendah, bisik jauh, tetesan ruangan", True),
    "napas-dinding-loop": (14, -31, "Sunyi dekat dinding: desir halus dan tarikan napas abstrak", True),
    "seretan-jauh": (4.5, -26, "Seret berat bertahap di lantai, dari jauh ke agak dekat", False),
    "pintu-besi": (3.0, -24, "Gagang bergerak, engsel berderit, lalu pelat besi berhenti", False),
    "langkah-semen": (3.4, -26, "Tiga langkah terpisah dengan tekstur grit dan gema lorong", False),
    "tegang-naik": (4.4, -26, "Desir dan gesekan nada naik; potong saat sumber takut terlihat", False),
    "kejaran-loop": (12, -25, "Denyut kejaran rendah plus ritme perkusi patah, tanpa melodi vokal", True),
    "sosok-muncul": (1.8, -23, "Aksen sekejap bernada sumbang, cepat luruh sesudah penampakan", False),
    "reda-komedi": (2.5, -27, "Tiga nada pluck ringan sebagai pelepas ketegangan", False),
}


def time(d):
    return np.arange(round(d*SR))/SR


def smooth(t, attack, release):
    return np.minimum(t/max(.001, attack), 1).clip(0,1)**1.4 * np.minimum((len(t)/SR-t)/max(.001, release),1).clip(0,1)**1.4


def filter_band(x, low, high, order=2):
    return sosfilt(butter(order,[low, high],fs=SR,btype="bandpass",output="sos"),x)


def swirl(t, freq, modulation, phase=0.0):
    return np.sin(TAU*freq*t+modulation*np.sin(TAU*.99*t+phase)+phase)


def bnoise(t, rng, low, high):
    y=filter_band(rng.normal(0,1,len(t)),low,high)
    return y/(np.std(y)+1e-8)


def room(x, loops=False, decay=.75):
    n=len(x)
    y=x.copy()
    taps=[(.011,.12),(.024,.10),(.044,.09),(.076,.08),(.111,.07),(.143,.067),(.198,.057),(.271,.035),(.346,.028),(.412,.020)]
    for i,(delay,gain) in enumerate(taps):
        d=int(delay*SR)
        src=x[:,1-i%2]
        dest=i%2
        if d<n:
            if loops:
                y[:,dest]+=np.roll(src,d)*gain*decay
            else:
                y[d:,dest]+=src[:-d]*gain*decay
    return y


def put(out, x, at, pan):
    end=min(len(out),round(at*SR)+len(x))
    start=max(0,round(at*SR))
    if start<end:
        pos=(pan+1)*np.pi/4
        x=x[:end-start]
        out[start:end,0]+=x*np.cos(pos)
        out[start:end,1]+=x*np.sin(pos)


def grains(t,rng,low,high,hits,tail):
    x=np.zeros_like(t)
    for at,intens in hits:
        g=time(tail+0.12)
        xstart=round(at*SR); size=min(len(g),len(t)-xstart)
        if size>0:
            grain=filter_band(rng.normal(0,1,len(g)),low,high)
            env=np.exp(-g*4.5/tail)*np.minimum(1,g/.009)
            x[xstart:xstart+size]+=grain[:size]*env[:size]*intens
    return x


def synth(name,d,seed):
    rng=np.random.default_rng(seed)
    t=time(d); x=np.zeros((len(t),2))
    if name=="lorong-senyap-loop":
        # Close but mismatched pitches beat softly in stereo.
        for j in (0,1):
            amp=.38 + .13*np.cos(TAU*t/8+j*.71)+.07*np.sin(TAU*t/4+j)
            base=.46*swirl(t,46.75,.17,j*.6)+.21*swirl(t,70.125,.5,j*.91)+.125*swirl(t,77.25,.72,j*1.2)
            dusty=bnoise(t,rng,155,445)*(.017+.011*np.sin(TAU*t/5.33+j))
            x[:,j]=amp*base+dusty
        for at,pan in [(2.8,.63),(7.2,-.48),(12.5,.23)]:
            g=time(.78); drop=np.sin(TAU*(920*g-175*g*g))*np.exp(-g*10)*.045
            put(x,drop*smooth(g,.008,.16),at,pan)
        return room(x,True,.83)
    if name=="napas-dinding-loop":
        for j in (0,1):
            ph=TAU*t/7+j*.8
            rise=(.52+.48*np.cos(ph))**2
            foam=bnoise(t,rng,230,1170)
            air=bnoise(t,rng,760,2750)
            throat=swirl(t,59.4,.36,j*.76)+.32*swirl(t,89.1,.77,j*.41)
            x[:,j]=.105*rise*throat+.075*rise*foam+.012*(1-rise)*air
        return room(x,True,.6)
    if name=="seretan-jauh":
        for at,dur,gain,pan in [(.14,1.00,.11,-.58),(1.36,1.35,.17,-.22),(2.88,1.28,.28,.18)]:
            g=time(dur)
            a=bnoise(g,rng,96,730)
            b=bnoise(g,rng,620,2880)
            shape=(.55+.45*np.sin(TAU*(3.8*g+1.9*g*g)))**2
            stick=swirl(g,105+at*5,.75)
            body=(.59*a+.22*b+.19*stick)*shape*smooth(g,.17,.23)
            put(x,body*gain,at,pan)
        return room(x,False,1)
    if name=="pintu-besi":
        for at,dur,gain,pan in [(.12,.25,.14,-.29),(2.14,.63,.18,.27)]:
            g=time(dur)
            clank=.41*np.sin(TAU*312*g)+.25*np.sin(TAU*497*g)+.18*np.sin(TAU*889*g)+.16*bnoise(g,rng,250,1440)
            put(x,clank*np.exp(-g*9)*smooth(g,.014,.13)*gain,at,pan)
        g=time(1.82)
        f=216*g+83*g*g + (20/TAU)*np.sin(TAU*1.85*g)
        creak=.39*np.sin(TAU*f)+.18*np.sin(TAU*2.19*f)+.1*np.sin(TAU*3.3*f)+.25*bnoise(g,rng,280,800)
        friction=.3 + .7*(.5+.5*np.sin(TAU*(4.0*g+.7*g*g)))**1.4
        put(x,creak*friction*smooth(g,.15,.30)*.26,.42,-.05)
        return room(x,False,1)
    if name=="langkah-semen":
        for at,gain,pan in [(.22,.11,-.41),(1.15,.16,.04),(2.11,.20,.38)]:
            g=time(.67)
            bass=np.sin(TAU*(68*g-23*g*g))*np.exp(-g*14)
            sole=bnoise(g,rng,178,940)*np.exp(-g*19)
            grit=grains(g,rng,795,3370,[(.022,.88),(.055,.69),(.088,.57),(.128,.41),(.151,.33)],.11)
            put(x,(.62*bass+.36*sole+.18*grit)*smooth(g,.012,.15)*gain,at,pan)
        return room(x,False,.83)
    if name=="tegang-naik":
        for j in (0,1):
            wave=bnoise(t,rng,770,3750-j*110)
            smoke=bnoise(t,rng,210,1010)
            up=chirp(t,92+j*1.2,t[-1],392+j*13,method="logarithmic")
            up2=chirp(t,112+j*2.7,t[-1],456+j*16,method="logarithmic",phi=j*40)
            swell=(t/d)**1.65*smooth(t,.41,.31)
            x[:,j]=swell*(.29*up+.13*up2+.11*smoke+.064*wave)
        return room(x,False,.58)
    if name=="kejaran-loop":
        step=.50
        for j in (0,1):
            x[:,j]=.035*swirl(t,49.33,.7,j)+.027*swirl(t,75.25,.57,j*.8)
        for i in range(int(d/step)):
            section=i%8
            g=time(.33)
            hit=np.sin(TAU*(69*g-58*g*g))*np.exp(-g*15)
            clatter=bnoise(g,rng,480,1880)*np.exp(-g*21)
            if section in {0,1,3,4,6}:
                gain=.25 if section in {0,4} else .135
                put(x, hit*smooth(g,.018,.08)*gain,i*step,0)
            if section in {2,3,5,6,7}:
                put(x,clatter*smooth(g,.011,.09)*(.069 if section in {3,7} else .044),i*step+.14,(-.46 if i%2 else .38))
            if section in {1,4,7}:
                g=time(.38)
                z=swirl(g,114 if section!=4 else 123,.28) + .26*swirl(g,180,.5)
                put(x,z*smooth(g,.045,.09)*np.exp(-g*4)*.079,i*step+.09,.22 if i%2 else -.27)
        return room(x,True,.52)
    if name=="sosok-muncul":
        for j in (0,1):
            wave=bnoise(t,rng,490,2850)
            cluster=.28*chirp(t,260+j*4,.72,205+j*5,method="logarithmic")+.24*chirp(t,314+j*7,.72,227+j*3,method="logarithmic")+.11*swirl(t,427,.71,j)
            strike=np.sin(TAU*(61*t-10*t*t))*np.exp(-t*11)
            x[:,j]=(.27*wave*np.exp(-t*8)+cluster*np.exp(-t*6.5) + .34*strike)*smooth(t,.062,.25)
        return room(x,False,.75)
    if name=="reda-komedi":
        for n,(at,f) in enumerate([(0,392),(.28,523.25),(.66,493.88),(.97,659.25)]):
            g=time(1.13); p=TAU*f*g
            pluck=(np.sin(p)+.18*np.sin(2*p)+.079*np.sin(2.969*p))*np.exp(-g*(5.7-n*.14))
            put(x,pluck*smooth(g,.014,.19)*(.15 if n==3 else .12),at,(-.28+n*.18))
        return room(x,False,.33)
    raise ValueError(name)



def render(name, sr=SR):
    """Return authored levels as float32 interleaved stereo (frames, 2), offline.

    Keep speech above these cue levels. Apply a short equal-power crossfade
    when repeating an ambience loop. Name is a PALETTE key without extension.
    """
    if not isinstance(sr, int) or not 8000 <= sr <= 192000:
        raise ValueError("Unsupported sample rate")
    seconds, _, _, loops = PALETTE[name]
    seed = 902183 + list(PALETTE).index(name)*941
    out = synth(name, seconds, seed)
    edge = .025 if loops else .038
    ramp = np.sin(np.linspace(0, np.pi/2, round(SR*edge)))**2
    out[:len(ramp)] *= ramp[:, None]
    out[-len(ramp):] *= ramp[::-1, None]
    rms_db = {
        "lorong-senyap-loop": -29, "napas-dinding-loop": -32, "seretan-jauh": -29,
        "pintu-besi": -28, "langkah-semen": -29, "tegang-naik": -30,
        "kejaran-loop": -27, "sosok-muncul": -26, "reda-komedi": -29,
    }[name]
    if sr != SR:
        common = gcd(SR, sr)
        out = resample_poly(out, sr//common, SR//common, axis=0)
    rms = max(float(np.sqrt(np.mean(out**2))), 1e-8)
    peak = max(float(np.max(np.abs(out))), 1e-8)
    out *= min(10**(rms_db/20)/rms, (10**(-10/20))/peak)
    return out.astype(np.float32)
