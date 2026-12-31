"""Writes the specs of what the lode borers left of a mine: gnawed rails, a bitten ore cart, half-eaten gear.

    python3 tools/props/gnawed.py     (from the repo root)
"""
import copy
import json
import math
import random
r=random.Random(4)
IRON={"base_color":[.13,.115,.105,1],"roughness":.62,"metallic":.85}
def bite(cx,cy,cz,rad,axis='x',n=5,arc=130):
    """A half-moon bite made of tooth scoops round an arc; the cut faces are bright."""
    out=[{"sphere":{"centre":[cx,cy,cz],"radius":rad*.86},"slot":"bright","segments":14}]
    for i in range(n):
        a=math.radians(-arc/2+arc*i/(n-1)+r.uniform(-6,6))-math.pi/2
        k=r.uniform(.24,.34)*rad
        u,v=math.cos(a)*rad*.78,math.sin(a)*rad*.78
        c=[cx+u,cy,cz+v] if axis=='x' else [cx,cy+u,cz+v]
        out.append({"sphere":{"centre":c,"radius":k*1.25},"slot":"bright","segments":10})
    return out
# --- rails
P=[]
for i in range(6):
    x=-1.45+i*.58+r.uniform(-.04,.04)
    P.append({"box":{"size":[.2+r.uniform(-.02,.02),1.42+r.uniform(-.08,.08),.11]},"rotate":[r.uniform(-1.5,1.5),0,r.uniform(-4,4)],"at":[x,r.uniform(-.03,.03),.05],"slot":"wood","bevel":True})
def rail(y,x0,x1,cuts,rot=(0,0,0),at=(0,0,0)):
    L=x1-x0; c=(x0+x1)/2
    prof=[[-.055,0],[.055,0],[.055,.018],[.014,.03],[.014,.082],[.034,.092],[.034,.125],[-.034,.125],[-.034,.092],[-.014,.082],[-.014,.03],[-.055,.018]]
    p={"extrude":{"outline":prof,"height":L},"slot":"iron","rotate":[90,0,90],"at":[x0,y,.105]}
    if cuts: p["cut"]=cuts
    g={"group":[p]}
    if any(rot) or any(at): g.update(rotate=list(rot),at=list(at))
    return g
P.append(rail(-.45,-1.6,1.6,bite(-.62,-.45,.23,.2)+bite(.55,-.45,.22,.15)+bite(1.62,-.45,.2,.17)))
P.append(rail(.45,-1.6,.05,bite(.06,.45,.2,.16)+bite(-.9,.45,.27,.15)))
P.append(rail(.0,-.45,.5,bite(-.46,0,.18,.14)+bite(.52,0,.2,.15),rot=(0,-9,17),at=(1.05,.62,-.02)))
for i in range(6):
    for y in (-.53,-.37,.37,.53):
        if y>0 and i>2: continue
        P.append({"box":{"size":[.03,.03,.05]},"at":[-1.45+i*.58,y,.12],"slot":"iron"})
WOOD={"base_color":[.21,.15,.1,1],"roughness":.88,"metallic":0,"pattern":None}
specs={}
specs['prop_gnawed_rails']=dict(P=P,bevel=.006,dim=3.8,tri=26000)
# --- cart
C=[]
hull={"boolean":{"op":"cut","base":{"loft":{"sections":[[.42,.36,.56],[.5,.42,.66],[1.12,.52,.84]],"power":9},"segments":40},
 "tools":[{"loft":{"sections":[[.47,.335,.535],[.54,.4,.63],[1.2,.515,.83]],"power":9},"segments":40}]
  +[{"sphere":{"centre":[.30,-.5,1.16],"radius":.30},"slot":"bright","segments":16}]
  +[{"sphere":{"centre":[.30+.285*math.cos(a),-.5,1.16+.285*math.sin(a)],"radius":r.uniform(.07,.1)},"slot":"bright","segments":10} for a in [math.radians(v) for v in (-172,-146,-118,-90,-63,-35,-8)]]
  +[{"sphere":{"centre":[-.86,.2,.95],"radius":.21},"slot":"bright","segments":14}]
  +[{"sphere":{"centre":[-.80,.2+.2*math.cos(a),.95+.2*math.sin(a)],"radius":r.uniform(.05,.075)},"slot":"bright","segments":10} for a in [i*math.pi/4 for i in range(8)]]},
 "slot":"iron"}
C.append(hull)
for y in (-1,1):
    C.append({"box":{"size":[1.5,.09,.12]},"at":[0,y*.3,.38],"slot":"wood","bevel":True})
for x in (-.48,.48):
    C.append({"cylinder":{"a":[x,-.47,.2],"b":[x,.47,.2],"radius":.03},"slot":"iron"})
    for y in (-1,1):
        if x>0 and y<0: continue   # one wheel eaten off
        C.append({"torus":{"centre":[x,y*.42,.2],"radius":.165,"thickness":.035,"axis":"y"},"slot":"iron"})
        C.append({"cylinder":{"a":[x,y*.42-.03,.2],"b":[x,y*.42+.03,.2],"radius":.055},"slot":"iron"})
        for k in range(5):
            a=k*2*math.pi/5
            C.append({"cylinder":{"a":[x,y*.42,.2],"b":[x+.16*math.cos(a),y*.42,.2+.16*math.sin(a)],"radius":.018},"slot":"iron"})
        C.append({"box":{"size":[.1,.06,.2]},"at":[x,y*.3,.28],"slot":"iron"})
# the rest of the eaten wheel on the floor in front
C.append({"torus":{"centre":[.75,-.95,.036],"radius":.165,"thickness":.035,"axis":"z"},"slot":"iron","cut":[{"sphere":{"centre":[.93,-.95,.05],"radius":.15},"slot":"bright"},{"sphere":{"centre":[.86,-1.1,.05],"radius":.07},"slot":"bright"}]})
# spilled ore
for i in range(26):
    a=r.uniform(-2.6,-.4); q=r.uniform(.1,.75)
    s=r.uniform(.05,.13)
    C.append({"sphere":{"centre":[0,0,0],"radius":s},"segments":r.choice([5,6,7]),"scale":[1,r.uniform(.7,1.1),r.uniform(.6,.9)],"rotate":[r.uniform(0,360),r.uniform(0,360),0],"at":[.35+q*math.cos(a)*.9,-.62+q*math.sin(a)*.7,s*.6],"slot":"ore"})
specs['prop_gnawed_cart']=dict(P=C,bevel=.006,dim=2.4,tri=40000)
# --- gear: what is left of picks, helmets and a lantern
G=[]
def pick(x,y,rot,cuts):
    head={"extrude":{"outline":[[-.34,-.02],[-.2,.035],[0,.06],[.2,.035],[.34,-.02],[.2,-.005],[0,.01],[-.2,-.005]],"height":.036},"slot":"iron","at":[0,0,.02]}
    head["cut"]=cuts
    return {"group":[head,{"cylinder":{"a":[0,.05,.038],"b":[0,-.72,.038],"radius":.02,"radius_b":.017},"slot":"wood"}],"rotate":[0,0,rot],"at":[x,y,0]}
S=lambda x,y,q:{"sphere":{"centre":[x,y,.04],"radius":q},"slot":"bright","segments":12}
G.append(pick(-.15,.32,25,[S(.31,.0,.13),S(.19,.06,.045),S(.2,-.04,.05)]))
G.append(pick(.42,.12,-58,[S(-.28,.0,.14),S(-.15,.05,.05),S(-.15,-.03,.05)]))
def helmet(x,y,z,tilt,yaw,b):
    outer={"lathe":{"profile":[[.165,0],[.165,.01],[.13,.014],[.127,.075],[.105,.13],[.06,.162],[.003,.17]]},"segments":28}
    inner={"lathe":{"profile":[[.118,-.02],[.118,.072],[.098,.12],[.054,.15],[.003,.158]]},"segments":28}
    cuts=[inner]+[{"sphere":{"centre":[.16+b*.6*math.cos(a),b*.7*math.sin(a),.05+.03*math.cos(a*2)],"radius":b*r.uniform(.5,.75)},"slot":"bright","segments":10} for a in (0,1.25,2.5,3.7,5)]
    return {"group":[{"boolean":{"op":"cut","base":outer,"tools":cuts},"slot":"iron"}],"rotate":[tilt,0,yaw],"at":[x,y,z]}
G+= [helmet(-.42,-.2,.0,0,70,.08),helmet(.1,-.42,.1,118,-50,.075),helmet(.62,-.38,.0,0,200,.095)]
G.append({"torus":{"centre":[-.05,-.02,.05],"radius":.05,"thickness":.007,"axis":"y"},"slot":"iron"})
for i in range(16):
    G.append({"cylinder":{"a":[0,0,0],"b":[r.uniform(.05,.1),0,0],"radius":.006,"radius_b":.002},"rotate":[0,0,r.uniform(0,360)],"at":[r.uniform(-.6,.8),r.uniform(-.6,.5),.007],"slot":"iron"})
specs['prop_gnawed_gear']=dict(P=G,bevel=.002,dim=2.2,tri=22000)
base=json.load(open('assets/specs/prop_crypt_lantern.json'))
door=json.load(open('assets/specs/prop_dungeon_cell_door.json'))
for k,s in specs.items():
    used=json.dumps(s['P'])
    m={"iron":copy.deepcopy(base['materials']['iron']),"bright":{"base_color":[.62,.47,.33,1],"roughness":.34,"metallic":1.0},
       "wood":copy.deepcopy(next((v for n,v in door['materials'].items() if 'wood' in n or 'oak' in n),WOOD)),
       "ore":{"base_color":[.12,.115,.105,1],"roughness":.85,"metallic":.1,"pattern":{"layers":[{"mottle":{"color":[.12,.30,.22],"scale":9,"coverage":.38,"contrast":4,"roughness":.6}},{"mottle":{"color":[.5,.24,.1],"scale":17,"coverage":.16,"contrast":5,"seed":4,"roughness":.4}}]}}}
    if 'pattern' in m['wood']:  # no moss: it is dry down there
        m['wood']['pattern']['layers'] = [l for l in m['wood']['pattern']['layers'] if 'gradient' not in l]
    m={n:{a:b for a,b in v.items() if b is not None} for n,v in m.items() if f'"slot": "{n}"' in used}
    spec={"spec_version":1,"id":k,"generator":"prop.assembly","params":{"pieces":s['P'],"bevel":s['bevel']},"materials":m,
      "qa":{"max_triangles":s['tri'],"require_uvs":True,"require_manifold":True,"require_origin_at_base":True,"max_dimension_m":s['dim']}}
    json.dump(spec,open(f'assets/specs/{k}.json','w'),indent=1)
