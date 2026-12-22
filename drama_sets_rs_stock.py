"""Reserved hospital stock rooms (PIL/P renderer, no TTS, no randomized locations).
Each plate is 1920×1080 and uses original hospital wall, tile, lamp and door helpers.
Do not use these rooms in an existing episode unless its authored world scene selects them.
"""
from drama_sets import INK, SETS, FONT_BOLD, shade
from drama_sets_rs import _wall, _floor, _tube, _door, _chair_row, _stretcher
from drama_sets_komplek import _night

# Stable corridor coordinates. Lobby uses the old existing IGD arrow as connector.
ROOM_SPECS=(
    ("igd","rs_igd","IGD",920),
    ("suster","rs_ruang_suster","RUANG SUSTER",1840),
    ("pasien","rs_ruang_pasien","RUANG PASIEN",2760),
    ("operasi","rs_ruang_operasi","RUANG OPERASI",3680),
    ("farmasi","rs_farmasi","FARMASI",4600),
    ("laboratorium","rs_laboratorium","LABORATORIUM",5520),
    ("radiologi","rs_radiologi","RADIOLOGI",6440),
    ("staf","rs_ruang_staf","RUANG STAF",7360),
    ("gudang_medis","rs_gudang_medis","GUDANG MEDIS",8280),
)
CORRIDOR_ID="stock"
CORRIDOR_SET="rs_lorong_cadangan"
STOCK_WIDTH=9200
STEEL=(150,170,177)
BLUE=(76,123,146)
TEAL=(65,133,129)
OFFWHITE=(225,226,214)

def _c(p,c):return shade(c,.65) if _night(p) else c
def _label(p,x,y,txt,w=420):
    p.rect(x-w/2,y-28,x+w/2,y+28,_c(p,OFFWHITE),INK,3,5)
    p.text(x,y,txt,26,_c(p,(42,62,68)),font=FONT_BOLD)
def _base(p,title):
    _wall(p,760);_floor(p,760)
    for x in (330,960,1590):_tube(p,x,55,230,on=False)
    _door(p,90,260,760,240,"KE LORONG",col=STEEL)
    # Actual knob, same door geometry independent of time or camera.
    p.rect(285,521,310,533,(158,126,66),INK,2,3)
    _label(p,960,155,title,540)
def _cupboard(p,x,y,w=360,h=480,glass=True):
    p.rect(x,y,x+w,y+h,_c(p,STEEL),INK,5,7)
    inner=_c(p,(114,145,148) if glass else (180,188,181))
    for j in range(2):
        a=x+10+j*w/2
        p.rect(a,y+12,a+w/2-20,y+h-12,inner,INK,3)
        p.rect(a+w/2-39,y+h/2-12,a+w/2-29,y+h/2+36,_c(p,(190,160,98)),INK,2)
        if glass:
            for k in range(3):
                yy=y+40+k*(h-35)/3
                p.line([(a+5,yy+80),(a+w/2-25,yy+80)],INK,3)
                for z in range(3):
                    c=[(224,222,207),(122,155,151),(200,197,170)][(k+z+j)%3]
                    xx=a+11+z*(w/2-30)/3
                    p.rect(xx,yy+30,xx+25,yy+76,_c(p,c),INK,2,2)
def _desk(p,x,y,w=620):
    p.rect(x,y,x+w,y+34,_c(p,(173,180,173)),INK,4,7)
    for a in (x+35,x+w-55):p.rect(a,y+35,a+25,760,_c(p,STEEL),INK,3)
def _monitor(p,x,y,w=190):
    p.rect(x,y,x+w,y+115,_c(p,(72,82,83)),INK,4,7)
    p.rect(x+14,y+13,x+w-14,y+85,(39,58,55),INK,3)
    p.line([(x+w/2,y+115),(x+w/2,y+145)],INK,4)
    p.rect(x+w/2-50,y+143,x+w/2+50,y+151,_c(p,STEEL),INK,2)
def _iv(p,x,y):
    p.line([(x,y-400),(x,y-8)],_c(p,STEEL),7)
    p.line([(x-45,y-400),(x+50,y-400)],_c(p,STEEL),6)
    p.rect(x+25,y-376,x+63,y-306,_c(p,(170,207,204)),INK,3,4)
    p.line([(x+44,y-306),(x+44,y-252),(x-10,y-238)],_c(p,STEEL),3)
    p.line([(x-40,y-8),(x+40,y-8)],INK,6)
    for a in (-40,40):p.ell(x+a,y,10,10,INK,None)
def _bed(p,x,y,w=430):
    p.rect(x,y-130,x+w,y-100,_c(p,BLUE),INK,4,5)
    p.rect(x+5,y-167,x+w-8,y-128,_c(p,OFFWHITE),INK,4,7)
    p.rect(x+18,y-174,x+115,y-143,_c(p,(243,241,224)),INK,3,9)
    p.rect(x+130,y-172,x+w-12,y-134,_c(p,TEAL),INK,3,6)
    for a in (x+25,x+w-25):
        p.line([(a,y-100),(a,y-16)],_c(p,STEEL),8)
        p.ell(a,y-10,14,13,INK,None)
    p.line([(x,y-175),(x,y-96)],INK,7)
    p.line([(x+w,y-160),(x+w,y-96)],INK,7)
def _window(p,x,y,w=300,h=185):
    p.rect(x,y,x+w,y+h,_c(p,(77,98,106)),INK,5,5)
    p.line([(x+w/2,y),(x+w/2,y+h)],_c(p,STEEL),5)
    p.line([(x,y+h/2),(x+w,y+h/2)],_c(p,STEEL),5)
def _chart(p,x,y,txt):
    p.rect(x,y,x+210,y+200,_c(p,OFFWHITE),INK,3,5)
    p.text(x+105,y+30,txt,18,_c(p,(40,62,66)),font=FONT_BOLD)
    for k in range(5):p.line([(x+20,y+67+k*23),(x+187,y+67+k*23)],_c(p,(123,150,146)),2)

def set_igd(p):
    _base(p,"IGD • TRIAGE")
    _chart(p,400,220,"TRIAGE");_window(p,1200,205,360,180)
    _stretcher(p,480,750,w=450);_stretcher(p,1120,750,w=460)
    _iv(p,980,750);_iv(p,1740,750)
    p.rect(410,410,1780,432,_c(p,STEEL),INK,3)
    for x in (450,1040,1650):p.rect(x,430,x+95,620,_c(p,TEAL),INK,2)

def set_suster(p):
    _base(p,"RUANG SUSTER")
    _chart(p,425,210,"JADWAL JAGA");_chart(p,650,210,"CATATAN")
    _cupboard(p,1370,245,440,510)
    _desk(p,430,560,750);_monitor(p,905,402,200)
    p.rect(500,525,690,560,_c(p,OFFWHITE),INK,2,3)
    p.rect(742,516,840,560,_c(p,(190,156,110)),INK,3,4)
    _chair_row(p,510,720,2,TEAL)

def set_pasien(p):
    _base(p,"RUANG PASIEN")
    _window(p,500,245,340,210);_window(p,1250,245,340,210)
    _bed(p,450,750,500);_bed(p,1190,750,500)
    _iv(p,1050,750);_iv(p,1780,750)
    for x in (1010,1695):
        p.rect(x,600,x+105,750,_c(p,STEEL),INK,4,4)
        p.line([(x+10,645),(x+95,645)],INK,3)

def set_operasi(p):
    _base(p,"RUANG OPERASI")
    p.line([(980,0),(980,220),(860,300)],_c(p,STEEL),13)
    p.ell(850,300,165,62,_c(p,STEEL),INK,5)
    for x in (775,850,925):p.ell(x,312,27,18,_c(p,OFFWHITE),INK,2)
    _bed(p,590,750,650);_monitor(p,1360,320,250)
    p.rect(1350,470,1620,750,_c(p,STEEL),INK,4,8)
    p.line([(1380,530),(1590,530)],INK,4)
    _cupboard(p,1700,385,180,375,False)
    _iv(p,460,750)

def set_farmasi(p):
    _base(p,"FARMASI")
    _cupboard(p,420,220,670,535);_cupboard(p,1190,220,670,535)
    _desk(p,750,585,700)
    for x,c in [(900,OFFWHITE),(980,TEAL),(1080,(209,178,133)),(1180,OFFWHITE)]:
        p.rect(x,540,x+55,585,_c(p,c),INK,2,3)
    _label(p,1100,490,"OBAT & PERBEKALAN",350)

def set_laboratorium(p):
    _base(p,"LABORATORIUM")
    _cupboard(p,1420,230,420,525)
    _desk(p,440,575,870)
    # Optical microscope silhouette.
    x,y=750,560
    p.rect(x-70,y-8,x+120,y+15,_c(p,STEEL),INK,3,5)
    p.line([(x+40,y),(x+105,y-88),(x+72,y-175),(x-25,y-215)],_c(p,BLUE),22)
    p.rect(x-55,y-235,x+35,y-188,_c(p,STEEL),INK,4,8)
    p.rect(x-30,y-155,x+55,y-135,_c(p,STEEL),INK,3)
    for x in range(1020,1260,48):
        p.rect(x,455,x+24,565,_c(p,(183,207,201)),INK,2,8)
        p.rect(x+3,521,x+21,562,_c(p,TEAL),None)
    _chart(p,425,215,"HASIL TES")

def set_radiologi(p):
    _base(p,"RADIOLOGI")
    p.rect(620,215,1110,690,_c(p,STEEL),INK,6,30)
    p.ell(865,453,178,177,_c(p,(88,106,112)),INK,5)
    p.ell(865,453,114,112,_c(p,(46,58,60)),INK,4)
    _bed(p,430,750,700)
    _desk(p,1330,550,460);_monitor(p,1440,390,220)
    p.rect(1240,205,1830,330,_c(p,(192,169,115)),INK,4,6)
    p.text(1535,267,"RUANG X-RAY",28,_c(p,(70,63,44)),font=FONT_BOLD)

def set_staf(p):
    _base(p,"RUANG STAF")
    _window(p,540,215,430,240)
    _cupboard(p,1440,220,410,535,False)
    _desk(p,480,570,740);_monitor(p,900,412)
    _chair_row(p,620,720,2,BLUE)
    _chart(p,1160,215,"JADWAL")

def set_gudang(p):
    _base(p,"GUDANG MEDIS")
    for x in (440,1120):
        p.rect(x,230,x+650,750,_c(p,STEEL),INK,5,4)
        for y in (405,580,750):
            p.rect(x,y-10,x+650,y+8,_c(p,STEEL),INK,3)
        for r,y in enumerate((260,435,610)):
            for j in range(3):
                xx=x+25+j*208
                p.rect(xx,y,xx+160,y+135,_c(p,[(194,178,133),OFFWHITE,(157,183,177)][(j+r)%3]),INK,3,3)
                p.line([(xx+80,y),(xx+80,y+135)],_c(p,(147,131,100)),2)
                p.rect(xx+15,y+53,xx+55,y+75,_c(p,OFFWHITE),INK,2)

def set_stock_corridor(p):
    # Static crop for thumbnail/title only; normal scene uses exact world strip.
    from drama_master_world import hospital_strip
    im=hospital_strip(CORRIDOR_ID).crop((0,0,1920,1080))
    p.im.paste(im.resize(p.im.size),(0,0))

DRAWERS=(set_igd,set_suster,set_pasien,set_operasi,set_farmasi,set_laboratorium,set_radiologi,set_staf,set_gudang)
STOCK_SETS={CORRIDOR_SET:set_stock_corridor,**{spec[1]:fn for spec,fn in zip(ROOM_SPECS,DRAWERS)}}
STOCK_IDS=tuple(STOCK_SETS)
STOCK_NOTES={spec[1]:f"Stok lokasi RS Harapan Kota: {spec[2]}, masuk dari sayap cadangan. Jangan pindahkan Pintu atau dekorasi." for spec in ROOM_SPECS}
STOCK_NOTES[CORRIDOR_SET]="Sayap cadangan RS: pilih world.map=hospital/location=stock dan offset kamera eksplisit."
SETS.update(STOCK_SETS)

def register_extra(rooms,lamps):
    rooms.update({k:"indoor" for k in STOCK_IDS})
    lamps.update({k:(960,60) for k in STOCK_IDS})
    from drama_zones import ZONES
    ZONES.update({k:{"ground":[(-600,800,2520,1080)]} for k in STOCK_IDS})
    import drama_sets_places2
    drama_sets_places2.NOTES.update(STOCK_NOTES)
