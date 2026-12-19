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

def draw_wall_hall_door(frame, fx, t, cam):
    """Open an existing right-wall door of set_rs_lorong without moving its jamb."""
    p = fx.get("p") or {}
    start, end = fx["t0"], fx["t1"]
    label = p.get("label")
    positions = {"rs-right-middle": (.40, .52), "rs-right-near": (.08, .24)}
    if label not in positions or not start <= t < end:
        return
    u = (t-start)/(end-start)
    a = max(0.0, min(1.0, (u-.04)/.27, (.995-u)/.15))
    amount = a*a*(3-2*a)
    if amount <= 0.001:
        return
    # Match set_rs_lorong's right-wall door polygon exactly.
    def edge(k):
        return (1920-790*k, 340-198*(1-k), 560+460.6*(1-k))
    hinge, edge_open = positions[label]
    hx, ht, hb = edge(hinge)
    ex, et, eb = edge(edge_open)
    cx, cy, z = cam
    d = ImageDraw.Draw(frame)
    def pt(x, y):
        return ((x-cx)*z+frame.width/2, (y-cy)*z+frame.height/2)
    def poly(points, color):
        d.polygon([pt(*v) for v in points], fill=color)
    # Local flashlight spill and shelves belong inside the existing opening.
    # Draw them behind the leaf so they never cross the moving door/jamb.
    def room(u, v):
        x = hx + (ex-hx)*u
        top = ht + (et-ht)*u
        bot = hb + (eb-hb)*u
        return (x, top + (bot-top)*v)
    poly([(hx,ht),(ex,et),(ex,eb),(hx,hb)], "#374349")
    poly([room(.30,.56),room(.97,.48),room(.97,.97),room(.40,.94)], "#677075")
    poly([room(.48,.30),room(.93,.30),room(.93,.84),room(.48,.84)], "#4e585c")
    for y in (.36, .51, .66, .81):
        poly([room(.50,y),room(.92,y),room(.92,y+.038),room(.50,y+.038)], "#adb2a9")
    for x in (.52, .9):
        poly([room(x,.34),room(x+.04,.34),room(x+.04,.86),room(x,.86)], "#969c95")
    # Rotate around the fixed vertical jamb; don't slide/scale the jamb or crop the actor.
    k = cos(amount*pi*.46)
    tx = hx+(ex-hx)*k
    tt = ht+(et-ht)*k+14*amount
    tb = hb+(eb-hb)*k-11*amount
    poly([(hx,ht),(tx,tt),(tx,tb),(hx,hb)], "#515b63")
    d.line([pt(hx,ht),pt(hx,hb)], fill="#242a2e", width=max(1,round(2*z)))
    knobx, knoby = pt(hx+.86*(tx-hx), tt+.57*(tb-tt))
    radius = max(1.5,2.6*z)
    d.ellipse((knobx-radius,knoby-radius,knobx+radius,knoby+radius), fill="#897d68")
