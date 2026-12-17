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
# Preserve floor anchors. Tuyul is a little shorter than the Ara rig, not a miniature.
_ADULT_BOUNDS = {"pocong": (30, 418), "pocong_merah": (30, 418),
                 "kuntilanak": (54, 429), "sundel_bolong_merah": (63, 425)}
_ADULT_WORLD_HEIGHT = 620.0
_TUYUL_BOUNDS = (74, 347)
_TUYUL_WORLD_HEIGHT = 445.0

def spirit(frame,variant,sx,sy,scale,t,alpha,*,authored_size=None):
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
        # Slightly narrower shoulders and visible tied cloth at head, waist and feet.
        ellipse((108,100,232,237),fill=silver,outline=ink,width=6)
        poly([(128,100),(153,76),(128,49),(139,43),(162,57),(173,36),(187,49),
              (207,45),(198,70),(181,88),(206,105)],fill=ash,outline=ink,width=5)
        ellipse((147,73,192,99),fill=silver,outline=ink,width=5)
        poly([(120,184),(100,234),(108,280),(126,307),(130,345),(142,381),
              (157,392),(143,405),(131,418),(205,418),(194,405),(182,393),
              (198,375),(210,332),(213,307),(233,265),(235,230),(218,189)],
              fill=silver,outline=ink,width=6)
        ellipse((129,119,209,192),fill=ink,outline=ash,width=5)
        if variant == "pocong_merah":
            # A hard red stare, not a smiling eye shape; teeth live in a small dark mouth.
            for x,sign in ((140,1),(181,-1)):
                eye=[(x,144),(x+15,147-4*sign),(x+15,152-4*sign),(x+2,153)]
                poly(eye,fill=(214,40,51),outline=(86,17,29),width=2)
                d.line((x+5,148,x+9,148),fill=(249,93,79),width=2)
            poly([(148,168),(160,163),(178,163),(191,170),(178,184),(162,183)],
                 fill=(11,9,16),outline=(117,48,53),width=2)
            for x,fang in ((153,7),(162,11),(171,9),(181,6)):
                poly([(x,166),(x+7,166),(x+3,166+fang)],fill=(234,224,193))
        else:
            for x in (146,182):
                d.arc((x,145,x+13,158),191,350,fill=(221,211,172),width=3)
        d.line([(116,229),(135,257),(158,267)],fill=ash,width=5)
        d.line([(220,229),(203,254),(186,264)],fill=ash,width=5)
        poly([(119,290),(210,294),(210,307),(124,304)],fill=ash,outline=ink,width=4)
        d.line([(133,315),(145,347),(159,377)],fill=ash,width=5)
        d.line([(198,315),(184,350),(174,379)],fill=ash,width=5)
        ellipse((155,385,186,400),fill=ash,outline=ink,width=4)
        bob=abs(bob)*-30
    elif variant=="tuyul":
        # Ivory skin, compact humanoid proportions. No green cast.
        skin=(239,235,223); shade=(188,183,177)
        poly([(149,253),(193,253),(211,302),(207,333),(218,347),(186,347),(175,305),(164,305),(151,347),(120,347),(133,330),(130,299)],fill=skin,outline=ink,width=5)
        poly([(126,185),(113,205),(100,233),(83,250),(73,246),(76,260),(88,265),(113,249),(133,221),(141,255),(129,275),(208,279),(204,247),(212,224),(229,251),(251,258),(260,246),(251,248),(237,237),(220,198),(208,182)],fill=skin,outline=ink,width=5)
        poly([(133,264),(168,271),(210,262),(211,291),(183,302),(173,291),(158,303),(133,294)],fill=(193,193,189),outline=ink,width=5)
        d.arc((141,268,204,285),1,179,fill=(145,141,145),width=3)
        ellipse((103,123,130,165),fill=shade,outline=ink,width=4)
        ellipse((211,123,239,165),fill=shade,outline=ink,width=4)
        ellipse((113,74,227,202),fill=skin,outline=ink,width=6)
        for x in (135,181):
            ellipse((x,132,x+26,157),fill=(249,243,229),outline=(49,37,46),width=3)
            ellipse((x+10,137,x+18,152),fill=(94,35,44))
            ellipse((x+12,141,x+16,149),fill=ink)
            d.line([(x,132),(x+24,137)],fill=(107,98,100),width=3)
        poly([(154,176),(164,168),(179,169),(191,177),(181,188),(163,188)],fill=(43,19,31),outline=ink,width=2)
        poly([(163,172),(171,172),(166,178)],fill=(222,211,195))
        poly([(180,173),(186,175),(181,180)],fill=(222,211,195))
        d.line([(170,148),(164,159),(174,161)],fill=shade,width=3)
        bob=bob*7+24
    elif variant=="kuntilanak":
        # White dress, lanky forearms, streaming straight hair, dark eyes.
        poly([(141,62),(186,54),(224,77),(238,132),(232,202),(258,259),(225,240),(240,282),(208,264),(114,257),(98,277),(105,224),(80,246),(101,182),(100,111),(115,74)],fill=(19,17,27),outline=ink,width=6)
        poly([(143,152),(120,169),(121,217),(136,258),(124,333),(109,401),(91,423),(136,429),(181,424),(222,429),(250,419),(228,390),(210,313),(202,252),(215,203),(218,168),(190,151)],fill=(238,238,233),outline=ink,width=6)
        d.line([(145,263),(144,326),(131,398)],fill=(154,162,176),width=4)
        d.line([(183,282),(193,357),(211,412)],fill=(165,173,185),width=4)
        poly([(124,166),(111,172),(91,221),(63,251),(43,253),(38,261),(48,259),(42,275),(51,272),(59,265),(57,279),(65,273),(76,260),(104,240),(135,196)],fill=(211,217,222),outline=ink,width=4)
        poly([(213,168),(224,174),(243,219),(274,241),(292,240),(303,249),(291,249),(304,260),(295,263),(282,254),(287,267),(278,266),(266,253),(231,236),(200,194)],fill=(211,217,222),outline=ink,width=4)
        ellipse((135,77,199,158),fill=(214,221,223),outline=ink,width=4)
        poly([(124,117),(137,79),(158,66),(187,70),(208,101),(199,148),(193,114),(179,90),(158,85),(149,106)],fill=(20,18,29))
        for x in (147,177):
            ellipse((x-4,106,x+16,129),fill=(241,232,220),outline=(49,37,46),width=3)
            ellipse((x+2,111,x+9,126),fill=(42,21,33))
            d.line([(x+2,127),(x+11,128)],fill=(122,110,124),width=2)
        poly([(155,143),(165,134),(177,136),(187,143),(179,153),(163,152)],fill=(38,19,32))
        poly([(161,138),(170,137),(166,144)],fill=(227,216,201))
        poly([(177,138),(183,141),(177,146)],fill=(227,216,201))
        poly([(153,233),(163,227),(166,237),(160,244),(154,241)],fill=(141,38,54))
        d.line([(199,331),(203,344),(200,351)],fill=(135,37,55),width=5)
        poly([(182,183),(190,177),(196,185),(190,200),(185,197)],fill=(126,32,50))
        poly([(126,288),(138,291),(140,300),(131,313),(127,304)],fill=(149,44,60))
        poly([(148,367),(154,360),(164,369),(158,377),(151,375)],fill=(146,43,57))
        d.line([(209,385),(217,396),(215,408)],fill=(126,33,49),width=5)
        ellipse((172,317,176,322),fill=(153,49,64))
        bob=bob*6
    else:
        # Wavy hair, weighted stance and an opaque shadow at the signature hollow.
        poly([(144,66),(190,63),(223,76),(235,113),(228,148),(243,181),(231,213),(254,255),(226,268),(205,249),(111,267),(88,241),(111,215),(98,184),(112,146),(103,109),(115,79)],fill=(29,22,31),outline=ink,width=5)
        poly([(140,149),(121,159),(113,197),(128,240),(138,267),(126,332),(108,386),(91,420),(132,425),(176,420),(219,425),(251,415),(230,387),(211,325),(202,268),(213,231),(223,191),(209,157),(189,148)],fill=(232,215,211),outline=ink,width=6)
        poly([(204,267),(215,327),(229,390),(250,415),(220,425),(207,408),(196,348),(191,306)],fill=(137,49,66))
        d.line([(143,284),(142,347),(128,407)],fill=(169,125,130),width=4)
        poly([(123,157),(106,164),(83,198),(54,212),(44,207),(42,216),(56,226),(68,225),(98,215),(132,184)],fill=(203,177,174),outline=ink,width=4)
        poly([(207,157),(224,166),(239,205),(260,224),(276,229),(279,236),(267,239),(255,230),(248,233),(222,216),(196,181)],fill=(203,177,174),outline=ink,width=4)
        ellipse((136,193,201,263),fill=(106,45,65),outline=ink,width=5)
        ellipse((146,202,191,251),fill=(25,17,28),outline=(69,33,52),width=5)
        ellipse((132,82,204,153),fill=(216,190,184),outline=ink,width=4)
        poly([(118,125),(130,86),(152,70),(182,71),(211,91),(217,130),(197,117),(180,88),(165,103),(146,108),(134,133)],fill=(28,22,33))
        for x in (140,175):
            ellipse((x,108,x+22,131),fill=(240,221,211),outline=(60,36,48),width=3)
            ellipse((x+7,111,x+15,128),fill=(104,38,51))
            ellipse((x+9,114,x+13,125),fill=ink)
        d.line([(144,127),(157,129)],fill=(121,78,90),width=2)
        d.line([(177,129),(190,127)],fill=(121,78,90),width=2)
        poly([(151,141),(161,133),(176,133),(186,140),(176,151),(160,151)],fill=(44,19,33),outline=(93,39,49),width=2)
        poly([(158,136),(167,135),(163,142)],fill=(229,211,194))
        poly([(173,135),(182,138),(176,143)],fill=(229,211,194))
        poly([(125,176),(133,171),(137,177),(130,186),(126,183)],fill=(145,41,58))
        # Stylized dark drips follow the fall of the dress below the hollow.
        poly([(146,254),(159,260),(157,278),(161,292),(154,309),(151,328),
              (146,336),(145,315),(149,298),(146,284),(144,268)],fill=(121,26,45))
        poly([(166,259),(177,259),(176,281),(180,293),(174,319),(176,337),
              (168,356),(165,346),(166,325),(166,307),(170,291)],fill=(111,24,42))
        poly([(186,256),(192,251),(191,281),(196,296),(193,308),(190,328),
              (185,336),(184,317),(187,300),(183,285)],fill=(131,32,49))
        d.line([(154,288),(152,303),(151,317)],fill=(173,54,66),width=2)
        d.line([(171,316),(170,337),(167,346)],fill=(153,45,59),width=2)
        ellipse((166,363,171,370),fill=(134,34,51))
        ellipse((185,343,189,349),fill=(140,37,54))
        for x,y in ((114,108),(209,107)):
            d.line([(x,y),(x-6,y+29),(x+4,y+48),(x-5,y+73),(x+7,y+98)],fill=(69,49,58),width=3)
        bob=bob*8
    if authored_size is not None:
        top, bottom = _TUYUL_BOUNDS if variant == "tuyul" else _ADULT_BOUNDS[variant]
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
    im=im.resize((max(1,round(340*k)),max(1,round(460*k))),Image.Resampling.LANCZOS)
    im.putalpha(im.getchannel("A").point(lambda a: round(a*max(0,min(1,alpha)))))
    frame.paste(im,(round(sx-im.width/2),round(sy-im.height*.47+bob*k)),im)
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
    # Hinge stays at right jamb. After the swing is open, interior remains visibly EMPTY.
    end=l+14+(r-l-28)*u*1.37
    d.polygon([pt(r-14,top+24),pt(end,top+25-u*35),pt(end,bot-15+u*22),pt(r-14,bot-15)],
            fill=(92,113,122),outline=ink,width=max(1,round(5*z)))
    handle=end+(r-14-end)*.15
    d.line([pt(handle,top+273),pt(handle,top+321)],fill=(199,210,206),width=max(1,round(7*z)))
    if scene.get("rescue_shoe_outside") and opened < .05:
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


