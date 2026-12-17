"""Practical world-space interior door for the open–inspect–close beat."""
from math import cos, sin, pi, isfinite
from PIL import ImageDraw

def door_open_fraction(u):
    if not 0 <= u <= 1:
        return 0.0
    v = min(1.0, u / .23, (.98 - u) / .22)
    v=max(0.0,v)
    return v*v*(3-2*v)

def draw_inspection_door(frame, fx, t, cam):
    start, end = fx["t0"], fx["t1"]
    if not start <= t < end:
        return
    if fx.get("kind") != "inspection_door":
        return
    cx,cy,z=cam
    p=fx.get("p") or {}
    def number(key,default,low,high):
        try:
            val=float(p.get(key,default))
            return min(high,max(low,val)) if isfinite(val) else default
        except (ValueError,TypeError):
            return default
    x=number("x0",1250,230,1580)
    bottom=number("y",840,760,930)
    scale=number("scale",1,.65,1.25)
    w,h=240*scale,420*scale
    top=bottom-h
    a=door_open_fraction((t-start)/(end-start))*pi*.445
    def pt(xx,yy):
        return ((xx-cx)*z+frame.width/2,(yy-cy)*z+frame.height/2)
    def poly(pts,c):
        d.polygon([pt(*q) for q in pts],fill=c)
    def rect(l,tt,r,b,c):
        d.rectangle([pt(l,tt),pt(r,b)],fill=c)
    d=ImageDraw.Draw(frame)
    rect(x-17,top-20,x+w+17,bottom+8,"#262728")
    rect(x-8,top-9,x+w+8,bottom+2,"#504844")
    rect(x,top,x+w,bottom,"#0d1013")
    poly([(x,top),(x+w,top),(x+w*.72,top+h*.23),(x+w*.3,top+h*.23)],"#171b1e")
    poly([(x,bottom),(x+w,bottom),(x+w*.72,top+h*.77),(x+w*.30,top+h*.77)],"#202022")
    rect(x+w*.33,top+h*.24,x+w*.70,top+h*.77,"#151919")
    wx=w*cos(a)
    skew=h*.075*sin(a)
    def panel(u,v):
        return (x+wx*u,top+h*v+skew*u*(1-2*v))
    def inset(u0,v0,u1,v1,color):
        poly([panel(u0,v0),panel(u1,v0),panel(u1,v1),panel(u0,v1)],color)
    inset(0,0,1,1,"#433932")
    inset(.075,.045,.945,.94,"#5b493d")
    inset(.11,.11,.89,.39,"#322d2d")
    inset(.15,.13,.85,.36,"#201f22")
    mx,my=pt(*panel(.83,.58))
    rr=max(2,5*z)
    d.ellipse((mx-rr,my-rr,mx+rr,my+rr),fill="#ac9a75")
