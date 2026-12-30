"""Original non-graphic Bayu rescue props and silent apparition silhouettes."""
from __future__ import annotations

import math
from PIL import Image, ImageDraw

VARIANTS = frozenset(("pocong","pocong_merah","tuyul","sundel_bolong_merah","kuntilanak"))
LOCKER_SETS = frozenset(("loker_rs","loker_rs_open"))
LOCK_X, LOCK_TOP, LOCK_FOOT = 1420, 330, 892

def doll(cv):
    ink=(51,38,61)
    cv.ell(-3.45,-7.85,2.05,2.15,(166,122,103),ink,.62)
    cv.ell(3.45,-7.85,2.05,2.15,(166,122,103),ink,.62)
    cv.ell(-3.3,4.8,2.1,3.05,(162,119,97),ink,.65)
    cv.ell(3.3,4.8,2.1,3.05,(162,119,97),ink,.65)
    cv.ell(0,1.6,5.0,5.1,(184,136,109),ink,.7)
    cv.ell(0,-4.5,5.4,4.2,(204,159,125),ink,.7)
    cv.ell(-1.7,-4.9,.54,.58,ink)
    cv.ell(1.7,-4.9,.54,.58,ink)
    cv.ell(0,-3.45,1.55,.82,(228,191,157))
    cv.line([(0,-3.4),(-.1,-2.9)],ink,.42)
    cv.poly([(-3.1,-.95),(0,-.25),(3.1,-.95),(2.9,1.75),(0,1.0),(-2.9,1.75)],(142,100,151),ink,.5)
    cv.line([(-2.3,3.2),(-1.2,4.4),(.1,4.85)],(130,85,86),.5)

def face_detail(cv,ex,ey,side,expr):
    if side==1:  # one cloth-covered eye, never wounds, same physical side on front turns
        ink=(62,58,84)
        cv.line([(ex-6.0,ey-2.2),(ex+7.0,ey-1.3)],ink,1.0)
        cv.ell(ex,ey,3.55,3.28,(159,145,178),ink,.8)
        cv.arc(ex-.03,ey-.4,2.23,1.7,193,345,(208,189,224),.52)
        return True
    return False

def tear(cv,ex,ey,expr):
    if expr not in ("sad","worried"):
        return
    cv.poly([(ex-1.1,ey+4.6),(ex+.54,ey+5.35),(ex-.05,ey+8.08),(ex-1.5,ey+7.0)],
            (133,198,218),(69,119,151),.36)
    cv.line([(ex-.91,ey+5.25),(ex-.9,ey+6.35)],(222,251,252),.35)

# Adult spirits use the same silhouette height as adult cast at the same camera depth.
# Preserve floor anchors. Tuyul is substantially shorter than Ara.
_ADULT_BOUNDS = {"pocong": (30, 418), "pocong_merah": (30, 418),
                 "kuntilanak": (54, 429), "sundel_bolong_merah": (63, 425)}
_ADULT_WORLD_HEIGHT = 620.0
_TUYUL_BOUNDS = (74, 347)
_TUYUL_WORLD_HEIGHT = 190.0

def key_ring(draw, x, y, scale=1.0):
    """Readable metal ring and two teeth on a small keychain, anchored to its holder."""
    s=max(.2,float(scale)); ink=(50,38,25); brass=(235,192,82); gleam=(249,238,181)
    def pt(dx,dy): return (round(x+dx*s),round(y+dy*s))
    draw.ellipse([pt(-12,-10),pt(12,14)], outline=ink, width=max(1,round(5*s)))
    draw.ellipse([pt(-9,-7),pt(9,11)], outline=gleam, width=max(1,round(3*s)))
    draw.line([pt(-5,11),pt(-14,45),pt(-5,45),pt(-5,38)], fill=brass, width=max(2,round(6*s)))
    draw.line([pt(7,12),pt(19,38),pt(12,43),pt(10,36)], fill=gleam, width=max(2,round(6*s)))

def spirit(frame,variant,sx,sy,scale,t,alpha,*,authored_size=None,key_run=False,carry_keys=False,key_anchor_out=None,ground_y=None,key_direction=1,run_distance=None,taunt=False,startled=False,inline_key=True,speaking=0.):
    if variant not in VARIANTS:
        return False
    # Temporary sprite render for proper alpha over RGB or RGBA frames.
    k=max(.2,float(scale))
    im=Image.new("RGBA",(340,460)); d=ImageDraw.Draw(im)
    ink=(23,21,33); ash=(174,183,185); silver=(227,228,211)
    bob=math.sin(t*12)
    def ellipse(*a,**kw): d.ellipse(*a,**kw)
    def poly(*a,**kw): d.polygon(*a,**kw)
    if variant in ("pocong","pocong_merah"):
        if variant=="pocong_merah":
            silver,ash=(187,51,57),(139,41,66)  # dyed fabric; no blood, stains or wounds
        ellipse((100,105,244,418),fill=silver,outline=ink,width=7)
        poly([(143,103),(127,42),(170,55),(191,30),(204,105)],fill=ash,outline=ink,width=6)
        ellipse((123,119,219,205),fill=ink,outline=(150,155,151),width=5)
        for x in (150,190):
            ellipse((x,151,x+12,161),fill=(207,222,208))
        for y in (222,290,360):
            poly([(107,y),(232,y+13),(239,y+29),(103,y+20)],fill=ash,outline=ink,width=3)
        bob=abs(bob)*-30
    elif variant=="tuyul":
        if key_run:
            # Each full stride comes from actual world travel, not wall-clock time.
            # One foot is always planted; reverse only when explicitly facing during the tease.
            phase=(float(run_distance)/105.0*math.tau if run_distance is not None else t*15)
            if taunt or startled:phase=0.
            for sign,hip in ((-1,153),(1,183)):
                leg_phase=phase+(math.pi if sign<0 else 0.)
                swing=math.sin(leg_phase)
                lift=0. if taunt or startled else 30*max(0.,swing)
                step_x=(sign*19 if taunt or startled else 41*math.cos(leg_phase))
                knee=(int(hip+step_x*.62+(12 if lift else 0)),315-int(lift*.38))
                foot=(int(hip+step_x),358-int(lift))
                d.line([(hip,278),knee,foot],fill=ink,width=25)
                d.line([(hip,278),knee,foot],fill=(143,150,137) if sign<0 else (172,177,161),width=16)
                d.ellipse((foot[0]-10,foot[1]-8,foot[0]+19,foot[1]+8),fill=(169,174,158),outline=ink,width=4)
            swing=0. if taunt or startled else math.sin(phase)*24
            d.line([(109,221),(92,245),(int(82-swing),230)],fill=ink,width=22)
            d.line([(109,221),(92,245),(int(82-swing),230)],fill=(177,183,169),width=13)
            key_y=167 if taunt else 186 if startled else 221
            elbow_y=188 if taunt else 203 if startled else 239
            d.line([(222,215),(242,elbow_y),(258,key_y)],fill=ink,width=25)
            d.line([(222,215),(242,elbow_y),(258,key_y)],fill=(177,183,169),width=15)
            ellipse((246,key_y-12,270,key_y+12),fill=(177,183,169),outline=ink,width=4)
            if carry_keys and inline_key:
                key_ring(d,263,key_y+10,.80)
        ellipse((102,198,235,290 if key_run else 338),fill=(174,180,162) if key_run else (114,131,94),outline=ink,width=7)
        ellipse((79,74,261,234),fill=(186,193,181) if key_run else (167,178,127),outline=ink,width=8)
        for x in (112,197):
            ellipse((x,145,x+30,177),fill=(225,229,214) if key_run else (208,225,172),outline=ink,width=5)
            ellipse((x+11,150,x+24,171),fill=(100,19,24) if key_run else ink)
        if key_run and startled:
            # Wide eyes, brows raised, startled open mouth. Feet remain planted.
            for x in (112,197):
                ellipse((x-3,141,x+33,182),fill=(232,235,219),outline=ink,width=4)
                ellipse((x+17,151,x+29,172),fill=(100,19,24))
                d.line([(x-1,132),(x+30,127)],fill=ink,width=5)
            ellipse((149,184,193,219),fill=ink,outline=ink,width=4)
        elif key_run and taunt:
            # Raised eyebrows and grin make the stolen-key joke visible without dialogue.
            d.line([(111,143),(139,137)],fill=ink,width=5)
            d.line([(198,137),(227,143)],fill=ink,width=5)
            d.arc((132,184,214,219),5,174,fill=ink,width=7)
        elif key_run:
            d.line([(112,141),(142,149)],fill=ink,width=5)
            d.line([(197,149),(227,141)],fill=ink,width=5)
            d.arc((139,199,205,223),190,345,fill=ink,width=5)
        else:
            d.arc((130,174,212,211),9,168,fill=ink,width=5)
        if key_run and speaking>.07:
            mouth_h=int(9+24*min(1.,speaking))
            ellipse((149,197-mouth_h//2,193,197+mouth_h//2),fill=ink,outline=ink,width=4)
        poly([(106,277 if key_run else 294),(233,277 if key_run else 297),(217,293 if key_run else 347),(123,293 if key_run else 347)],fill=(65,72,76),outline=ink,width=5)
        bob=bob*4 if key_run else bob*7+24
    elif variant=="kuntilanak":
        poly([(172,78),(102,109),(102,244),(86,394),(118,429),(250,416),(225,336),
              (235,137),(197,88)],fill=(224,229,234),outline=ink,width=8)
        d.line((126,394,146,271,145,206),fill=(156,167,191),width=6)
        d.line((206,390,189,296,196,191),fill=(168,177,201),width=6)
        poly([(101,239),(78,197),(98,136),(107,71),(145,54),(191,57),(223,87),
              (237,187),(223,239),(199,206),(199,135),(178,115),(162,84),
              (142,107),(127,141),(126,219)],fill=(22,20,30),outline=ink,width=6)
        ellipse((132,89,191,153),fill=(192,198,208),outline=ink,width=4)
        d.line((148,124,157,121,163,125),fill=ink,width=4)
        d.line((173,124,181,124),fill=ink,width=4)
        bob=bob*6
    else:
        poly([(165,82),(103,115),(89,210),(102,262),(114,380),(72,425),(257,425),(224,362),
              (243,213),(230,110)],fill=(132,44,60),outline=ink,width=8)
        poly([(165,157),(135,270),(149,330),(109,402),(223,388),(189,334),(194,256)],
             fill=(156,57,70),outline=(101,36,52),width=3)
        ellipse((112,63,223,176),fill=(32,24,38),outline=ink,width=6)
        ellipse((128,87,203,157),fill=(191,166,178),outline=ink,width=4)
        poly([(128,89),(187,76),(211,100),(193,163),(189,124),(169,114),(139,141)],
             fill=ink,outline=ink,width=4)
        d.line((143,127,154,126),fill=(226,198,168),width=4)
        d.line((187,130,197,131),fill=(226,198,168),width=4)
        bob=bob*8
    if authored_size is not None:
        top, bottom = ((74,367) if key_run else _TUYUL_BOUNDS) if variant == "tuyul" else _ADULT_BOUNDS[variant]
        world_height = _TUYUL_WORLD_HEIGHT if variant == "tuyul" else _ADULT_WORLD_HEIGHT
        authored = max(.2, float(authored_size))
        # scale entered as authored * camera * .9; preserve depth without miniature adults.
        camera = float(scale) / (.9 * authored)
        depth = min(1.12, max(.82, authored))
        adult_k = camera * depth * world_height / (bottom - top)
        planted = sy + (bottom - 460 * .47) * k
        # A wide shot that already showed the head should not lose it merely from resizing.
        # An intentionally cropped/occluded original keeps the framing.
        if planted - (bottom - top - bob) * k >= 8:
            adult_k = min(adult_k, (planted - 8) / (bottom - top - bob))
        sy -= (bottom - 460 * .47) * (adult_k - k)
        k = adult_k
    if key_run and key_direction<0:
        im=im.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    im=im.resize((max(1,round(340*k)),max(1,round(460*k))),Image.Resampling.LANCZOS)
    im.putalpha(im.getchannel("A").point(lambda a: round(a*max(0,min(1,alpha)))))
    left, top = round(sx-im.width/2),round(sy-im.height*.47+bob*k)
    if key_run and ground_y is not None:
        # The actual opaque foot pixels determine the floor contact, including outline.
        bounds = im.getchannel("A").getbbox()
        if bounds:
            top = round(ground_y - bounds[3])
    if key_run and key_anchor_out is not None:
        key_anchor_out.update(x=left+(340-263 if key_direction<0 else 263)*k,y=top+(177 if taunt else 196 if startled else 231)*k,scale=k*.8)
    frame.paste(im,(left,top),im)
    return True


def costumed_spirit(frame, variant, sx, floor_y, ppu, elapsed, alpha, *, direction=-1, authored_size=1.0, running=False, voice_mouth=None, walking=False, shadow_mix=0.):
    """Opt-in ep25 V8 costumed ghosts: articulated human rig, anchored feet.

    No new story characters, audio, or random pose. Register internal render-only
    IDs lazily so the existing cast and all earlier silhouette effects are untouched.
    """
    if variant not in ("kuntilanak","sundel_bolong_merah","pocong_merah","pocong"):
        return False
    import drama_rig as R
    cid="_ep25_guard_"+variant
    if cid not in R.CAST:
        look=dict(R.CAST["kunti"])
        look.update(name=variant, height=1.04, width=.92, head_wear="long",
                    face="oval", ghost=True, ghost_fringe=False)
        if variant=="kuntilanak":
            look.update(skin=(244,245,241),hair=(18,18,24),
                        top_c=(250,251,248),top_c2=(218,225,224),
                        low_c=(250,251,248),low_c2=(225,230,229),shoe=(216,220,217),
                        spirit_flare=True,spirit_fangs=True)
        elif variant=="sundel_bolong_merah":
            look.update(skin=(202,181,189),hair=(26,19,26),face="long",
                        top_c=(144,43,59),top_c2=(105,31,48),
                        low_c=(144,43,59),low_c2=(105,31,48),shoe=(102,39,50),width=.94,spirit_missing_arm=0)
        else:  # recognisable tied burial cloth costume, with visible human body
            cloth=(172,45,58) if variant=="pocong_merah" else (218,222,211)
            shadow=(119,34,51) if variant=="pocong_merah" else (164,173,167)
            look.update(skin=(181,184,178),hair=shadow,face="long",head_wear="none",
                        ghost_fringe=False,pocong_wrap=True,wrap_c=cloth,wrap_c2=shadow,
                        top_c=cloth,top_c2=shadow,low_c=cloth,low_c2=shadow,
                        shoe=shadow,width=.90)
        R.CAST[cid]=look
    # Same scale as the adults on the master floor. Avoid the oversized 1.3
    # silhouette from old staging; the costume and head make this a recognisable
    # adult instead of a giant floating shape.
    ppu=round(max(.1,float(ppu))*max(.90,min(1.04,float(authored_size))),2)
    k=ppu*R.CAST[cid]["height"]
    # Draw in a bounded layer. This is a standing, planted two-leg rig, using
    # normal joint targets rather than a translation/bob of a full silhouette.
    ww,hh=round(84*k+20),round(133*k+20)
    layer=Image.new("RGBA",(ww,hh)); fx=ww/2.; fy=hh-12
    d=-1 if direction<0 else 1
    q=max(0.,float(elapsed))
    reach=min(1.,max(0.,(q-.25)/.65))*(.66+.34*math.sin(q*1.8)**2)
    hold=R.GESTURES["idle"]
    beckon=R.GESTURES["talk_l" if d<0 else "talk_r"]
    if variant.startswith("pocong"):
        # Bound cloth over a human frame, a rigid pose with a tense turn.
        beckon=((8.,-34.),(-8.,-34.))
        reach=min(.8,reach)
    hands=tuple((a[0]+(b[0]-a[0])*reach,a[1]+(b[1]-a[1])*reach)
                for a,b in zip(hold,beckon))
    st=dict(pose="stand",hands=hands,hand_kind=("open","open"),expr="angry",
            look=d*.88,turn=d*(.38+.16*math.sin(q*2.3)),tilt=d*(1.2+1.6*math.sin(q*2.)),
            lean=d*(1.5+1.2*reach),mouth=1+int(abs(math.sin(q*7.))*2),blink=0)
    if voice_mouth is not None:
        st["mouth"]=max(0,min(5,int(voice_mouth)))
    if (running or walking) and variant in ("kuntilanak","sundel_bolong_merah"):
        st.update(pose="walk",running=bool(running),dirn=d,phase=(q*(2.8 if running else 1.05))%1.)
        if variant=="sundel_bolong_merah":
            # Only her surviving arm swings; do not carry the beckoning gesture into a run.
            st.update(hands=R.GESTURES["idle"],arm_free=(False,False),hand_kind=("open","open"))
    R.draw_character(layer,cid,ppu,fx,fy,st)
    if variant.startswith("pocong"):
        # Unified traditional shroud silhouette, retaining only the actual
        # rigged face through a soft-edged opening. No neck seam or limb sprites.
        from PIL import ImageChops
        old_face=layer.copy()
        c=R.CAST[cid]["wrap_c"]; c2=R.CAST[cid]["wrap_c2"]
        def wrappt(x,y):
            x += d*1.15*math.sin(q*2.)*max(0.,min(1.,-y/62.))
            return (fx+x*k,fy+y*k)
        layer=Image.new("RGBA",(ww,hh))
        dr=ImageDraw.Draw(layer)
        # One continuous smooth contour, from rounded hood to planted tied feet.
        outline=[(-2,-104),(-5.2,-102),(-9.0,-98),(-12.1,-93),(-14.4,-86),
                 (-15.0,-79),(-13.7,-72),(-12.8,-66),(-15.2,-60),(-16.7,-55),
                 (-16,-43),(-13,-27),(-11,-15),(-8,-5),(-4,-1),(-3.6,1),
                 (3.6,1),(4,-1),(8,-5),(11,-15),(13,-27),(16,-43),
                 (16.7,-55),(15.2,-60),(12.8,-66),(13.7,-72),(15.0,-79),
                 (14.4,-86),(12.1,-93),(9.0,-98),(5.2,-102),(2,-104)]
        dr.polygon([wrappt(x,y) for x,y in R.spline(outline,5,closed=True)],fill=c,
                   outline=(42,16,27),width=max(1,round(k*.7)))
        dr.polygon([wrappt(x,y) for x,y in R.spline([(3.2,-102),(7.5,-98),(11,-92),(13.4,-85),(13.8,-79),(12,-69),
                  (12,-64),(14,-55),(14,-49),(12,-25),(8,-6),(4,0),(2,-10),(4,-32),(3,-54),(5,-73)],4,closed=True)],fill=c2)
        # Cloth knot at crown and feet. The face is the sole skin opening.
        dr.polygon([wrappt(x,y) for x,y in [(-3.5,-101),(-7.5,-109),(-4.8,-112),(-1,-106.8),
                    (5.8,-112),(7.8,-104),(3,-101)]],fill=c,outline=(42,16,27),width=max(1,round(k*.75)))
        dr.ellipse([wrappt(-3.3,-104),wrappt(3.3,-100)],fill=c2,outline=(42,16,27),width=max(1,round(k*.5)))
        for yy,half in ((-56,12.7),(-39,14.),(-22,11.5),(-5,8.3)):
            dr.line([wrappt(-half,yy),wrappt(-half*.2,yy+1.4),wrappt(half,yy-.3)],
                    fill=c2,width=max(1,round(1.7*k)),joint="curve")
        for xx in (-7.,0.,7.):
            dr.line([wrappt(xx,-48),wrappt(xx*.78,-27),wrappt(xx*.44,-6)],
                    fill=c2,width=max(1,round(.6*k)))
        dr.ellipse([wrappt(-3.,-3.5),wrappt(3.,.3)],fill=c2,outline=(42,16,27),width=max(1,round(k*.5)))
        # Mask actual face, not a copied/painted new face: keep mouth and eyes.
        mask=Image.new("L",(ww,hh))
        fd=ImageDraw.Draw(mask)
        opening=[wrappt(-10.1,-89.4),wrappt(10.1,-69.)]
        fd.ellipse(opening,fill=255)
        old_face.putalpha(ImageChops.multiply(old_face.getchannel("A"),mask))
        dr.ellipse([wrappt(-10.8,-90.1),wrappt(10.8,-68.3)],fill=(42,16,27))
        layer.alpha_composite(old_face)
    if variant=="sundel_bolong_merah":
        # Cut the hole out of the FINAL articulated RGBA sprite, not a dark
        # oval painted on clothes. It exposes exactly the background behind her.
        # In-world depiction remains flat/cartoon cloth stains, no tissue.
        def pt(x,y):
            hip=-34.; tilt=st["lean"]
            if running:
                phase=2*math.pi*st["phase"]
                hip-=3.2*abs(math.sin(phase))
                tilt+=-d*8.+1.3*math.sin(phase)
            x,y=R._rot(x,y+hip+34.,tilt,0.,hip)
            return (fx+x*k,fy+y*k)
        def ring(rx,ry):
            return [pt(math.cos(j*math.tau/20)*rx*(1.+.055*math.sin(j*2.4)),
                       -44.+math.sin(j*math.tau/20)*ry*(1.+.07*math.cos(j*1.6)))
                    for j in range(20)]
        paint=ImageDraw.Draw(layer)
        paint.polygon(ring(9.55,10.65),fill=(73,12,27,255))
        paint.polygon(ring(8.25,9.5),fill=(177,35,48,255))
        for xx,yy,length,width in ((-5.,-35.,14.,1.25),(3.5,-35.,21.,1.35),(6.4,-38.,33.,1.55),(-1.,-35.,9.,.85)):
            paint.line([pt(xx,yy),pt(xx+.65,yy+length*.52),pt(xx-.35,yy+length)],
                       fill=(103,12,28,255),width=max(1,round(width*k)))
            paint.ellipse([pt(xx-.50,yy+length-.75),pt(xx+.55,yy+length+.75)],
                          fill=(103,12,28,255))
        mask=layer.getchannel("A")
        ImageDraw.Draw(mask).polygon(ring(7.,8.),fill=0)
        layer.putalpha(mask)
    if shadow_mix>0.:
        # Reuse the visual language of the old Wi-Fi ghost shadow: softened dark silhouette,
        # subtle flicker, then the actual costume emerges with no abrupt sprite change.
        from PIL import ImageFilter
        mix=max(0.,min(1.,float(shadow_mix)))
        mask=layer.getchannel("A")
        dark=Image.new("RGBA",layer.size,(18,14,24,0))
        dark.putalpha(mask.filter(ImageFilter.GaussianBlur(max(1,round(4*mix)))))
        layer=Image.blend(layer,dark,mix)
        alpha*=1.-.20*mix*(1 if int(q*17)%7 in (0,3) else 0)
    layer.putalpha(layer.getchannel("A").point(lambda a:round(a*max(0.,min(1.,alpha)))))
    # Floor stays fixed. The articulated upper-body gesture and head turn give
    # movement without skating or drifting over neighbouring actors.
    left,top=round(sx-fx),round(floor_y-fy)
    if frame.mode=="RGBA":
        frame.alpha_composite(layer,(left,top))
    else:
        frame.paste(layer,(left,top),layer)
    return True

def locker(frame,scene,t,cam):
    if scene.get("bg") not in LOCKER_SETS:
        return
    opened = 1.0 if scene["bg"]=="loker_rs_open" else 0.0
    for f in scene["fx"]:
        if f["kind"]=="rescue_locker" and t>=f["t0"]:
            opened=max(opened,min(1,(t-f["t0"])/max(.1,f["t1"]-f["t0"])))
    u=opened*opened*(3-2*opened)
    cx,cy,z=cam
    w,h=frame.size
    def pt(x,y): return ((x-cx)*z+w/2,(y-cy)*z+h/2)
    d=ImageDraw.Draw(frame,"RGBA"); ink=(25,31,39,255)
    # Stool stays visible across both cuts; seated Udin can rest on it rather than float.
    d.rounded_rectangle([pt(994,749),pt(1148,789)],radius=max(1,round(6*z)),
                       fill=(125,140,143),outline=ink,width=max(1,round(5*z)))
    for leg in (1007,1128):
        d.line([pt(leg,787),pt(leg,906)],fill=(62,78,87),width=max(1,round(11*z)))
    l,r=LOCK_X-128,LOCK_X+128
    top,bot=LOCK_TOP,LOCK_FOOT
    d.rounded_rectangle([pt(l,top),pt(r,bot)], radius=max(1,round(12*z)),fill=(104,126,129),outline=ink,width=max(1,round(7*z)))
    d.rectangle([pt(l+14,top+22),pt(r-13,bot-14)],fill=(24,34,42),outline=ink,width=max(1,round(4*z)))
    d.line([pt(l+20,bot-155),pt(r-17,bot-155)],fill=(68,83,89),width=max(1,round(5*z)))
    # Udin is physically inside this one authored reveal, behind the moving door.
    if scene.get("rescue_reveal_udin"):
        from drama_rescue_sequence import draw_udin_inside
        draw_udin_inside(frame,cam,(l+14,top+22,r-13,bot-14))
    # Hinge stays at right jamb. The locker is empty only after the recovery cut.
    end=l+14+(r-l-28)*u*1.37
    d.polygon([pt(r-14,top+24),pt(end,top+25-u*35),pt(end,bot-15+u*22),pt(r-14,bot-15)],
            fill=(92,113,122),outline=ink,width=max(1,round(5*z)))
    handle=end+(r-14-end)*.15
    d.line([pt(handle,top+273),pt(handle,top+321)],fill=(199,210,206),width=max(1,round(7*z)))
    if scene.get("rescue_doll_outside") and not scene.get("rescue_doll_transfer"):
        # Same existing character prop, set down at the fixed stool; not a new doll.
        from drama_rig import prop_sprite, _paste_rot
        sprite, pivot = prop_sprite("boneka_ara", round(5.2*z,2))
        _paste_rot(frame, sprite, pivot, -12, pt(1074,695))
    from drama_rescue_sequence import loose_visible
    if loose_visible(scene,t):
        # One loose stock-style LEFT shoe, toe angled out into the floor; no second prop.
        from drama_rig import CAST, shade
        style=CAST["udin"]
        c=style["shoe"]
        d.polygon([pt(1288,941),pt(1292,915),pt(1315,904),pt(1340,924),pt(1373,938),
                   pt(1382,953),pt(1376,961),pt(1291,960)],fill=c,outline=ink,width=max(1,round(4*z)))
        d.line([pt(1292,952),pt(1377,957)],fill=shade(c,.75),width=max(1,round(5*z)))
        if style.get("shoe2"):
            d.line([pt(1316,917),pt(1345,939)],fill=style["shoe2"],width=max(1,round(5*z)))
    for y in (top+75,top+92,top+109):
        d.line([pt(end+(r-14-end)*.34,y),pt(end+(r-14-end)*.67,y)],fill=(54,70,75),width=max(1,round(4*z)))


