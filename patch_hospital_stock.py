"""Idempotent stock-room expansion: additive registry and renderer changes only."""
from pathlib import Path
import sys,json
base=Path(sys.argv[1]) if len(sys.argv)>1 else Path(".")
# Module can import engine only in target directory; read declarative stable metadata here.
specs=[
 ("igd","rs_igd","IGD",920),("suster","rs_ruang_suster","RUANG SUSTER",1840),
 ("pasien","rs_ruang_pasien","RUANG PASIEN",2760),("operasi","rs_ruang_operasi","RUANG OPERASI",3680),
 ("farmasi","rs_farmasi","FARMASI",4600),("laboratorium","rs_laboratorium","LABORATORIUM",5520),
 ("radiologi","rs_radiologi","RADIOLOGI",6440),("staf","rs_ruang_staf","RUANG STAF",7360),
 ("gudang_medis","rs_gudang_medis","GUDANG MEDIS",8280),
]
p=base/"drama_master_locations.json"
obj=json.loads(p.read_text(encoding="utf8"));h=obj["maps"]["hospital"]
canon={k:json.dumps(h["locations"][k],sort_keys=True) for k in ("west","east","morgue_store")}
stock={"set":"rs_lorong_cadangan","strip":"stock","width":9200,
       "doors":[{"x":90,"label":"KEMBALI KE LOBI","to":"lobby"}]+[
         {"x":x,"label":name,"to":k} for k,_,name,x in specs],
       "note":"Sayap cadangan terpisah dari loop Udin. Akses dari papan IGD di lobi, tidak memindah pintu lama."}
def addloc(k,val):
    if k in h["locations"] and h["locations"][k]!=val:
        raise ValueError(f"Refuse to overwrite location {k}")
    h["locations"][k]=val
addloc("stock",stock)
for k,bg,name,_ in specs:addloc(k,{"set":bg,"note":f"Stok {name}. Akses dari satu pintu tetap di sayap cadangan."})
for pair in [["lobby","stock"]]+[["stock",s[0]] for s in specs]:
    if not any(set(e)==set(pair) for e in h["links"]):h["links"].append(pair)
h["orientation"]["stock"]="walk right from lobby; x increases from IGD to Gudang Medis; return left to lobby"
assert canon=={k:json.dumps(h["locations"][k],sort_keys=True) for k in canon}
p.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
def edit(file,old,new):
    p=base/file;s=p.read_text(encoding="utf8")
    if new in s:return
    if s.count(old)!=1:raise RuntimeError(f"Unexpected single-anchor match for {file}: {old}")
    s=s.replace(old,new,1)
    compile(s,str(p),"exec");p.write_text(s,encoding="utf8")
edit("drama_master_world.py",'if actual=="rs_lorong":','if actual in ("rs_lorong","rs_lorong_cadangan"):') 
edit("drama_master_world.py",'select west/east master and exact camera offset; no random corridor','select the appropriate west/east/stock master and exact camera offset; no random corridor')
edit("drama_master_world.py",'@lru_cache(maxsize=2)\ndef hospital_strip','@lru_cache(maxsize=3)\ndef hospital_strip')
edit("drama_master_world.py",'if wing not in ("west","east"):','if wing not in ("west","east","stock"):')
edit("drama_master_world.py",'    base=0 if loc["strip"]=="west" else location("hospital","west")["width"]',
     '    if loc["strip"]=="stock":\n        return hospital_strip("stock").crop((x,0,x+VIEW,1080)).resize(size,Image.Resampling.BILINEAR)\n    base=0 if loc["strip"]=="west" else location("hospital","west")["width"]')
p=base/"drama_sets_extra.py";s=p.read_text(encoding="utf8")
hook='\n# Stock hospital rooms are only selected explicitly for new episodes.\nimport drama_sets_rs_stock as _rs_stock\n_rs_stock.register_extra(ROOMS,LAMPS)\n'
if hook not in s:
    s+=hook;compile(s,str(p),"exec");p.write_text(s,encoding="utf8")
# Outage-device whitelist expands only in explicit master blackout, never elsewhere.
p=base/"drama_auto_produce.py";s=p.read_text(encoding="utf8")
old='("rs_lorong", "rs_kamar_mayat", "rs_lobi", "rs_bangsal", "loker_rs", "loker_rs_open") if sc.get("arc_blackout")'
new='(("rs_lorong", "rs_kamar_mayat", "rs_lobi", "rs_bangsal", "loker_rs", "loker_rs_open") + __import__("drama_sets_rs_stock").STOCK_IDS) if sc.get("arc_blackout")'
edit("drama_auto_produce.py",old,new)
print("stock rooms: 9 fixed room plates plus new 9200px corridor, old loop unchanged")
