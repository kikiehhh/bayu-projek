"""Continuous Kenari shooting strips: original locations, facade colors and order.
The global sky, wire and floor lanes are drawn once, so no stitched frame seams.
The parked vehicles are deliberately not baked into these reusable background strips.
Use the actor/vehicle layer if a story needs an angkot or motor.
"""
from functools import lru_cache
from PIL import Image,ImageDraw
from drama_sets import P,INK,SETS,FONT_BOLD,shade
# Lazy imports prevent existing komplek/sets_extra import cycles.
def _call(name,*a,**k):
    import drama_sets_extra
    import drama_sets_komplek as C
    return getattr(C,name)(*a,**k)
def _house(*a,**k):return _call("_house",*a,**k)
def _nameplate(*a,**k):return _call("_nameplate",*a,**k)
def _tree(*a,**k):return _call("_tree",*a,**k)
def _lamp(*a,**k):return _call("_lamp",*a,**k)
ROAD_W=8000;TERRACE_W=12000
ROAD_ID="jalan_master";TERRACE_ID="teras_master"
ROAD_SET="kenari_jalan_master";TERRACE_SET="kenari_teras_master"
ROAD_POINTS=(
 ("warung","WARUNG BU NINGSIH",1420),
 ("pos_ronda","POS RONDA RT 05",3770),
 ("gang","PINTU MASUK GANG",4560),
 ("wc_umum","WC UMUM",6800),
)
# Canonical existing poster x centers rise left-to-right by multiples of 320.
HOUSES=(
 ("rumah_bayu","RUMAH BAYU",1000,1100,460,(250,230,140),(210,80,55),(40,70,140),"ring"),
 ("rumah_udin","RUMAH UDIN",3000,1120,460,(226,150,70),(120,70,40),(80,50,30),"eslilin"),
 ("rumah_suzuki","RUMAH MAS SUZUKI",5000,900,400,(40,130,80),(30,80,50),(20,20,24),"reggae"),
 ("rumah_darmi","KOS DARMI",7000,1200,500,(236,200,170),(180,80,70),(140,60,50),"kos"),
 ("rumah_pak_rt","RUMAH PAK RT",9000,1100,460,(70,130,140),(40,80,90),(40,50,60),"rt"),
 ("rumah_bu_yati","RUMAH BU YATI",11000,1100,460,(236,170,190),(180,70,100),(140,50,80),"cat"),
)
def _canvas(w,base_y):
 p=P(1.0);p.im=Image.new("RGB",(w,1080),"white");p.d=ImageDraw.Draw(p.im)
 p.night=False
 p.rect(0,0,w,1080,(214,236,250),None)
 p.vgrad(0,base_y,(130,196,236),(214,236,250))
 for cx,cy,s in ((240,90,1.0),(900,70,.8),(1500,110,1.1),(3100,90,.9),(4900,65,.7),(7300,120,1),(10200,78,1)):
  if cx>=w:continue
  for dx,dy,r in ((-60,10,44),(0,-14,58),(60,10,46),(0,18,48)):
   p.ell(cx+dx*s,cy+dy*s,r*s,r*.8*s,(255,255,255),None)
 # One electrical wire continues over the entire route.
 for start in range(-200,w+1800,1800):
  for y in (95,130):p.line([(start,y),(start+900,y+48),(start+1800,y)],(40,40,44),3)
  if 0<start<w:
   p.rect(start-10,40,start+10,base_y,(140,140,146),INK,3)
   p.rect(start-40,90,start+40,102,(140,140,146),INK,3)
 return p

def _road_warung(p):
 # Facade copied in design, palette and identity from set_warung;
 # reduced to fit the coherent road sidewalk, not a second full set.
 x=730;y=700;w=1380
 p.rect(x,220,x+w,y,(246,236,206),INK,6)
 p.rect(x,220,x+w,270,(200,160,110),INK,5)
 p.rect(x+240,98,x+w-240,220,(40,120,170),INK,6,15)
 p.text(x+w/2,141,"WARUNG BU NINGSIH",53,(255,236,120),font=FONT_BOLD)
 p.text(x+w/2,193,"Sembako • Kopi • Gorengan",25,(255,255,255),font=FONT_BOLD)
 for i,u in enumerate(range(x+20,x+w-50,70)):
  p.poly([(u,270),(u+70,270),(u+80,360),(u+10,360)],(40,120,170) if i%2 else (250,250,246),INK,3)
 p.rect(x+70,400,x+w-70,590,(150,102,66),INK,5)
 p.rect(x+85,415,x+w-85,575,(90,64,46),None)
 cols=((230,64,60),(250,200,60),(70,160,220),(120,190,90),(240,140,50),(200,90,170))
 for r,yy in enumerate((420,495)):
  for j,xx in enumerate(range(x+110,x+w-130,47)):
   p.rect(xx,yy+8,xx+35,yy+59,cols[(j+r)%6],INK,2,4)
  p.line([(x+90,yy+61),(x+w-90,yy+61)],(176,120,78),7)
 p.rect(x+40,590,x+w-40,y,(196,140,92),INK,6)

def _road_pos(p):
 # Existing red roof, brown raised wood, kentongan and RT 05 sign.
 cx=3770;y=700
 p.poly([(cx-410,290),(cx+410,290),(cx+470,375),(cx-470,375)],(180,70,60),INK,6)
 for x in (cx-400,cx+365):p.rect(x,375,x+25,y,(150,106,66),INK,4)
 p.rect(cx-450,585,cx+450,632,(170,120,76),INK,5)
 for x in (cx-420,cx+405):p.rect(x,632,x+20,y,(140,96,60),INK,4)
 _nameplate(p,cx,328,"POS RONDA RT 05",470)
 p.line([(cx-305,380),(cx-305,445)],INK,4)
 p.rect(cx-328,445,cx-282,565,(160,110,60),INK,4,12)
 p.line([(cx-305,466),(cx-305,542)],(60,40,30),5)
 p.rect(cx-60,555,cx+80,585,(250,246,230),INK,3)
 for k in range(7):p.rect(cx-60+k*20,555,cx-50+k*20,570,INK,None)
 p.ell(cx+200,570,30,20,(200,200,206),INK,3)

def _road_gate(p):
 # Same local red/yellow gate; street access immediately beside pos ronda.
 cx=4560
 p.rect(cx-300,220,cx-245,700,(180,70,60),INK,4)
 p.rect(cx+245,220,cx+300,700,(180,70,60),INK,4)
 p.rect(cx-320,175,cx+320,260,(180,70,60),INK,5,8)
 p.rect(cx-245,188,cx+245,245,(250,206,40),INK,3)
 p.text(cx,216,"GANG KENARI",37,INK,font=FONT_BOLD)
 p.rect(cx-243,536,cx+243,700,(169,157,142),INK,4)
 p.line([(cx-240,600),(cx+240,600)],(147,136,122),3)
 p.line([(cx-160,536),(cx-200,700)],(147,136,122),3)
 p.line([(cx+160,536),(cx+200,700)],(147,136,122),3)

def _road_wc(p):
 cx=6800;y=700
 p.rect(cx-440,215,cx+440,y,(210,214,206),INK,6)
 p.rect(cx-440,215,cx+440,275,(40,120,100),INK,5)
 p.rect(cx-260,138,cx+260,231,(40,90,80),INK,5,10)
 p.text(cx,181,"WC UMUM",47,(255,236,120),font=FONT_BOLD)
 p.text(cx,251,"KUNCI DI POS RONDA",20,(255,255,255),font=FONT_BOLD)
 for i,x in enumerate((cx-330,cx+70)):
  p.rect(x,315,x+260,y,(200,196,186),INK,5)
  p.rect(x+15,340,x+245,y-9,(160,150,130) if i==0 else (120,160,120),INK,4,7)
  p.ell(x+220,515,8,8,(240,210,80),INK,2)
  p.rect(x+40,372,x+220,414,(250,246,230),INK,3)
  p.text(x+130,393,"PUTRA" if i==0 else "PUTRI",23,INK,font=FONT_BOLD)

@lru_cache(maxsize=2)
def kenari_strip(route):
 if route=="jalan":
  p=_canvas(ROAD_W,700)
  for x in (220,2400,5400,7700):_tree(p,x,700,.8,abs(x))
  p.rect(0,700,ROAD_W,790,(170,162,152),None)
  p.line([(0,700),(ROAD_W,700)],INK,4)
  p.rect(0,790,ROAD_W,1080,(70,70,76),None)
  p.line([(0,790),(ROAD_W,790)],(230,230,220),8)
  p.line([(0,1060),(ROAD_W,1060)],(230,230,220),8)
  for x in range(-80,ROAD_W+160,160):p.rect(x,935,x+80,953,(250,230,140),None)
  _road_warung(p);_road_pos(p);_road_gate(p);_road_wc(p)
  for x in (470,2650,5680,7500):_lamp(p,x,700,False)
  # One original HALTE adjacent to the warung; parking area empty on purpose.
  x=260
  p.rect(x,430,x+350,700,None,INK,3)
  p.rect(x+15,440,x+35,700,(80,80,86),INK,3)
  p.rect(x,430,x+350,470,(40,90,160),INK,3,6)
  p.text(x+175,450,"HALTE",23,(255,255,255),font=FONT_BOLD)
  p.rect(x+40,540,x+335,700,(200,210,220),INK,3,8)
  return p.im
 if route!="teras":raise ValueError(f"Unknown Kenari strip {route}")
 p=_canvas(TERRACE_W,860)
 # Match original house colors and features with exact reused drawing helper.
 p.rect(0,860,TERRACE_W,1080,(168,158,148),None)
 p.line([(0,860),(TERRACE_W,860)],INK,4)
 p.line([(0,950),(TERRACE_W,950)],(148,138,128),3)
 for x in range(-100,TERRACE_W+280,280):p.line([(x,860),(x,1080)],(148,138,128),3)
 for i,(loc,label,cx,w,h,wall,roof,door,extra) in enumerate(HOUSES):
  _house(p,cx-w/2,860,w,h,wall,roof,door,label,False,extras=extra)
  _lamp(p,cx+780,860,False)
  if i not in (2,5):_tree(p,cx+1000,860,.72,i+1)
 # Stairs are central on the canonical plan, between Suzuki and Darmi.
 _nameplate(p,6000,677,"TANGGA KE GANG",320)
 for i in range(4):p.rect(5790+i*20,824+i*8,6210-i*20,836+i*8,(186,178,168),INK,2)
 # Keep entrances and pavement open; all vehicles are dynamic, never copied into the plate.
 return p.im

def _static(p,route):
 p.im.paste(kenari_strip(route).crop((0,0,1920,1080)).resize(p.im.size),(0,0))
def set_jalan_master(p):_static(p,"jalan")
def set_teras_master(p):_static(p,"teras")
SETS.update({ROAD_SET:set_jalan_master,TERRACE_SET:set_teras_master})
def register_extra(rooms,lamps):
 rooms.update({ROAD_SET:"outdoor",TERRACE_SET:"outdoor"})
 lamps.update({ROAD_SET:(960,60),TERRACE_SET:(960,60)})
 from drama_zones import ZONES
 ZONES.update({ROAD_SET:{"ground":[(-600,790,2520,1080)]},TERRACE_SET:{"ground":[(-600,860,2520,1080)]}})
