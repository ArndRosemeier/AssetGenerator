"""Writes the bear trap's two specs, open and sprung (Solvane's ranger sets it)."""
import json
import math
d=json.load(open('assets/specs/prop_dungeon_cell_door.json'))
iron=json.loads(json.dumps(d['materials']['iron']))
iron['pattern']['layers']=[l for l in iron['pattern']['layers'] if 'gradient' not in l]
steel=json.loads(json.dumps(iron)); steel['base_color']=[0.2,0.19,0.18,1]; steel['roughness']=0.4
R=0.34
def turn(pt,s,a):
    x,y,z=pt; y*=s; z-=0.05
    return [x,s*(y*math.cos(a)-z*math.sin(a)),0.05+y*math.sin(a)+z*math.cos(a)]
def jaws(a): return jaw(1,a)+jaw(-1,a)
def jaw(s,a):
    # a half ring lying open, its teeth standing up
    path=[[R*math.cos(t)*1.0, s*(0.03+R*math.sin(t)), 0.05] for t in [math.pi*i/14 for i in range(15)]]
    out=[{"tube":{"path":[turn(q,s,a) for q in path],"radius":0.014},"slot":"iron"}]
    for i in range(1,12):
        t=math.pi*i/12; x,y=R*math.cos(t),s*(0.03+R*math.sin(t))
        out.append({"cylinder":{"a":turn([x,y,0.05],s,a),"b":turn([x*0.94,y*0.94,0.05+(0.085 if i%2 else 0.065)],s,a),"radius":0.013,"radius_b":0.0},"slot":"steel","segments":5})
    return out
p=[]
# the long base bar, the cross bar and the hinge posts
p.append({"box":{"size":[1.0,0.05,0.014]},"at":[0,0,0.007],"slot":"iron"})
p.append({"box":{"size":[0.045,0.5,0.012]},"at":[0,0,0.019],"slot":"iron"})
for s in (1,-1):
    p.append({"box":{"size":[0.03,0.1,0.075]},"at":[s*0.345,0,0.046],"slot":"iron"})
    p.append({"cylinder":{"a":[s*0.345,-0.06,0.05],"b":[s*0.345,0.06,0.05],"radius":0.012},"slot":"steel"})
    # flat leaf springs, bowed, at each end
    p.append({"tube":{"path":[[s*0.36,-0.03,0.085],[s*0.44,-0.035,0.075],[s*0.52,-0.02,0.04],[s*0.54,0,0.025],[s*0.52,0.02,0.04],[s*0.44,0.035,0.075],[s*0.36,0.03,0.085]],"radius":0.011},"slot":"steel"})
    p.append({"torus":{"centre":[s*0.345,0,0.083],"radius":0.036,"thickness":0.009},"slot":"steel"})
# the pan one steps on, on its post, with the trigger tongue
p.append({"cylinder":{"a":[0,0,0.02],"b":[0,0,0.05],"radius":0.012},"slot":"iron"})
p.append({"lathe":{"profile":[[0.088,0.046],[0.092,0.05],[0.088,0.056],[0.07,0.053]]},"slot":"steel"})
p.append({"box":{"size":[0.022,0.3,0.008]},"at":[0,0.19,0.06],"rotate":[3,0,0],"slot":"steel"})
# a chain to its stake
x,y=0.52,0.03
for i in range(7):
    a=0.5+0.12*i; x2=x+0.05*math.cos(a); y2=y+0.05*math.sin(a)
    p.append({"torus":{"centre":[0,0,0],"radius":0.024,"thickness":0.006,"axis":"z" if i%2 else "y"},"segments":8,"rotate":[0 if i%2 else 35,0,math.degrees(a)],"at":[x2,y2,0.012 if i%2 else 0.026],"slot":"iron"})
    x,y=x2,y2
p.append({"cylinder":{"a":[x+0.02,y+0.03,0.0],"b":[x+0.035,y+0.045,0.11],"radius":0.014},"slot":"iron"})
p.append({"sphere":{"centre":[x+0.035,y+0.045,0.11],"radius":0.022},"slot":"iron"})
for id,a in (("prop_bear_trap",0.0),("prop_bear_trap_shut",math.radians(80))):
    s={"spec_version":1,"id":id,"generator":"prop.assembly","params":{"pieces":jaws(a)+p,"bevel":0,"detail":0.6},"materials":{"iron":iron,"steel":steel},"qa":{"max_triangles":9000,"require_uvs":True,"require_manifold":True,"require_origin_at_base":True,"max_dimension_m":1.6}}
    with open(f"assets/specs/{id}.json","w") as f: json.dump(s,f,indent=1); f.write("\n")
