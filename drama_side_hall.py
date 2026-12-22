"""A continuous side-on hospital corridor, without perspective shrinkage.
The wall and floor share world coordinates. The camera crops a 1920px window.
No repeated perspective plates, no zoom, no teleporting doors.
"""
from functools import lru_cache
from PIL import Image, ImageDraw

WIDTH, HEIGHT = 5600, 1080
# A small coherent wing, progressing from right to left, with flat jambs.
DOORS = [(700, "BANGSAL ANAK", "#637982"), (2000, "BANGSAL", "#72858e"),
         (3300, "LAUNDRY", "#8c825d"), (4650, "TANGGA DARURAT", "#687c80")]

@lru_cache(maxsize=1)
def plate():
    im=Image.new("RGB",(WIDTH,HEIGHT),"#a0b4b1")
    d=ImageDraw.Draw(im)
    d.rectangle((0,0,WIDTH,160),fill="#929c99")
    d.rectangle((0,160,WIDTH,660),fill="#b9ceca")
    d.rectangle((0,660,WIDTH,820),fill="#9badab")
    d.rectangle((0,812,WIDTH,835),fill="#566363")
    d.rectangle((0,835,WIDTH,HEIGHT),fill="#aeb6b4")
    for x in range(0,WIDTH,220):
        d.line((x,835,x,HEIGHT),fill="#87938f",width=3)
    for y in range(875,HEIGHT,85):
        d.line((0,y,WIDTH,y),fill="#87938f",width=3)
    for x in range(420,WIDTH,760):
        d.rectangle((x,115,x+220,132),fill="#67726d",outline="#404a48",width=3)
    for x,label,c in DOORS:
        d.rectangle((x-15,240,x+335,825),fill="#4a5b5a")
        d.rectangle((x,255,x+320,815),fill=c,outline="#3f4c4d",width=6)
        d.rectangle((x+38,295,x+282,485),fill="#a2b5b3",outline="#54666a",width=4)
        d.rectangle((x+245,545,x+295,557),fill="#aca17a",outline="#574f3c",width=2)
        d.rounded_rectangle((x+28,185,x+292,232),8,fill="#c0cdbf",outline="#4e645e",width=3)
        d.text((x+160,208),label,fill="#304842",anchor="mm",font_size=24)
    # Same landmarks stay in place when characters turn around.
    d.line((930,190,945,199,960,190,957,207,970,215,953,216,945,231,939,216,922,215,935,207,930,190),fill="#356f9c",width=5)
    return im

def view(offset,w=1920,h=1080):
    x=max(0,min(WIDTH-1920,int(round(offset))))
    return plate().crop((x,0,x+1920,1080)).resize((w,h),Image.Resampling.BILINEAR)
