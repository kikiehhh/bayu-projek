"""Add Kenari strips without altering old sets or existing map relations."""
from pathlib import Path
import sys,json
base=Path(sys.argv[1]) if len(sys.argv)>1 else Path(".")
p=base/"drama_master_locations.json"
obj=json.loads(p.read_text(encoding="utf8"));k=obj["maps"]["kenari"]
old={a:json.dumps(v,sort_keys=True) for a,v in k["locations"].items() if a not in ("jalan_master","teras_master")}
road=[("warung","WARUNG BU NINGSIH",1420),("pos_ronda","POS RONDA RT 05",3770),("gang","PINTU MASUK GANG",4560),("wc_umum","WC UMUM",6800)]
houses=[("rumah_bayu","RUMAH BAYU",1000),("rumah_udin","RUMAH UDIN",3000),("rumah_suzuki","RUMAH MAS SUZUKI",5000),("rumah_darmi","KOS DARMI",7000),("rumah_pak_rt","RUMAH PAK RT",9000),("rumah_bu_yati","RUMAH BU YATI",11000)]
for key,bg,strip,width,points,links in (
 ("jalan_master","kenari_jalan_master","jalan",8000,road,["jalan_angkot"]+[a for a,_,_ in road]),
 ("teras_master","kenari_teras_master","teras",12000,houses+[("tangga","TANGGA KE GANG",6000)],["tangga"]+[a for a,_,_ in houses]),
):
 val={"set":bg,"strip":strip,"width":width,"landmarks":[{"to":a,"label":label,"x":x} for a,label,x in points],
      "note":"Sisi samping berkesinambungan; landmark merujuk lokasi lama. Kamera offset eksplisit; kendaraan hanya dari layer dinamis, bukan latar."}
 if key in k["locations"] and k["locations"][key]!=val:raise ValueError("Refuse different existing strip")
 k["locations"][key]=val
 for target in links:
  if not any({key,target}==set(edge) for edge in k["links"]):k["links"].append([key,target])
assert old=={a:json.dumps(k["locations"][a],sort_keys=True) for a in old}
p.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
def edit(file,old,new):
 p=base/file;s=p.read_text(encoding="utf8")
 if new in s:return
 if s.count(old)!=1:raise RuntimeError(f"Unexpected anchor match {file}: {old}")
 s=s.replace(old,new,1)
 compile(s,str(p),"exec");p.write_text(s,encoding="utf8")
anchor='    base=0 if loc["strip"]=="west" else location("hospital","west")["width"]'
edit("drama_master_world.py",anchor,
 '    if w["map"]=="kenari":\n        from drama_sets_kenari_master import kenari_strip\n        return kenari_strip(loc["strip"]).crop((x,0,x+VIEW,1080)).resize(size,Image.Resampling.BILINEAR)\n'+anchor)
p=base/"drama_master_world.py";s=p.read_text()
# Explicit world camera offsets: never auto-choose a route.
marker='        candidates=[(m,l) for m,world in MAPS.items()'
edit("drama_master_world.py",marker,'        if actual in ("kenari_jalan_master","kenari_teras_master"):\n            raise ValueError(f"Scene {i+1}: select Kenari master and exact camera offset")\n'+marker)
p=base/"drama_sets_extra.py";s=p.read_text(encoding="utf8")
hook='\n# Optional long Kenari strips; all old static plates remain.\nimport drama_sets_kenari_master as _kenari_master\n_kenari_master.register_extra(ROOMS,LAMPS)\n'
if hook not in s:
 s+=hook;compile(s,str(p),"exec");p.write_text(s,encoding="utf8")
print("Kenari long strips: road 8000 and terrace 12000; old locations and links unchanged")
