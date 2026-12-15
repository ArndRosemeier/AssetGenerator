"""Thornwall Estate (Solvane #481) stone props: urn, headstones, grave cross.

Writes organic.sculpt specs to assets/specs/. Run: python tools/props/thornwall.py
The fountain and the orangery are mesh.source props made by tools/fal3d.py.
"""
import json, copy
import pathlib
OUT=str(pathlib.Path(__file__).resolve().parents[2]/'assets'/'specs')+'/'
def stone(seed, base=(0.6,0.59,0.55)):
    return {"base_color":[*base,1],"roughness":0.88,"metallic":0.0,"pattern":{"layers":[
      {"mottle":{"color":[base[0]*0.78,base[1]*0.78,base[2]*0.76],"scale":5,"coverage":0.5,"contrast":2.0,"seed":seed}},
      {"grain":{"color":[base[0]*1.08,base[1]*1.07,base[2]*1.04],"axis":"z","spacing":0.03,"warp":1.2,"sharpness":5,"amount":0.35,"seed":seed+1}},
      {"cells":{"color":[0.32,0.31,0.29],"size":0.12,"width":0.003,"amount":0.35,"seed":seed+2}},
      {"cavities":{"color":[0.12,0.12,0.1],"radius":0.03,"amount":0.85}},
      {"gradient":{"color":[0.2,0.21,0.15],"axis":"z","from":0.0,"to":0.25,"breakup":0.6,"amount":0.7}},
      {"spots":{"color":[0.72,0.72,0.55],"size":0.04,"spacing":0.09,"density":0.35,"softness":0.4,"amount":0.8,"seed":seed+3}},
      {"spots":{"color":[0.78,0.5,0.18],"size":0.025,"spacing":0.12,"density":0.18,"softness":0.3,"amount":0.8,"seed":seed+4}},
      {"spots":{"color":[0.24,0.32,0.13],"size":0.05,"spacing":0.12,"density":0.3,"softness":0.7,"amount":0.7,"seed":seed+5}},
      {"edges":{"color":[base[0]*1.15,base[1]*1.15,base[2]*1.12],"radius":0.01,"amount":0.5,"breakup":0.6}}]}}
def spec(id_, parts, shape, maxdim, seed, tris=5000):
    return {"spec_version":1,"id":id_,"generator":"organic.sculpt","textures":{"max_size":512},
      "params":{"parts":parts,"shape":shape,"base_slot":"stone","max_triangles":tris},
      "materials":{"stone":stone(seed)},
      "lods":[{"max_triangles":tris//3},{"max_triangles":tris//10}],
      "qa":{"max_triangles":tris,"require_uvs":True,"require_manifold":True,"require_origin_at_base":True,"max_dimension_m":maxdim}}
def chips(pts):
    return [{"sphere":{"centre":c,"radius":r}} for c,r in pts]
# Garden urn (tazza) on a square plinth, fluted bowl, rolled lip.
urn_parts={
 "plinth":{"box":{"centre":[0,0,0.07],"size":[0.5,0.5,0.14],"radius":0.012}},
 "body":{"loft":{"sections":[[0.14,0.17,0.17],[0.2,0.15,0.15],[0.26,0.09,0.09],[0.4,0.08,0.08],[0.46,0.12,0.12],[0.52,0.24,0.24],[0.66,0.36,0.36],[0.8,0.42,0.42],[0.86,0.43,0.43]]}},
 "lip":{"torus":{"centre":[0,0,0.86],"radius":0.42,"thickness":0.045,"axis":"z"}},
 "hollow":{"loft":{"sections":[[0.62,0.1,0.1],[0.72,0.3,0.3],[0.82,0.38,0.38],[0.95,0.39,0.39]]}},
 "flutes":{"repeat":{"around":18,"shape":{"capsule":{"a":[0.27,0,0.56],"b":[0.42,0,0.78],"radius":0.03}}}},
 "soil":{"cylinder":{"a":[0,0,0.62],"b":[0,0,0.8],"radius":0.37}},
}
urn_shape={"union":[{"ref":"plinth"},{"subtract":{"from":{"smooth_union":{"k":0.02,"shapes":[{"ref":"body"},{"ref":"lip"}]}},"cut":[{"ref":"hollow"},{"ref":"flutes"},*chips([([0.38,0.2,0.88],0.07),([-0.3,-0.3,0.82],0.05),([0.25,-0.23,0.06],0.06)])],"k":0.008}},{"ref":"soil"}]}
# Round-topped headstone, sunk a little, with a chipped shoulder.
def hs(id_,parts,core,seed,cut):
    p=dict(parts); 
    for i in range(4): p[f"line{i}"]={"box":{"centre":[0,-0.05,0.62-i*0.09],"size":[0.34-i*0.04,0.014,0.022]}}
    grooves=[{"ref":f"line{i}"} for i in range(4)]
    sp=spec(id_,p,{"displace":{"amount":0.003,"scale":16.0,"seed":seed,"shape":{"subtract":{"from":core,"cut":chips(cut)+grooves,"k":0.004}}}},1.2,seed,5000)
    sp["materials"]["stone"]["pattern"]["layers"].insert(4,{"inside":{"shape":{"union":[{"ref":f"line{i}"} for i in range(4)]},"color":[0.15,0.15,0.13],"soft":0.002}})
    return sp
round_p={"slab":{"box":{"centre":[0,0,0.36],"size":[0.6,0.1,0.72],"radius":0.012}},"top":{"rotate":{"degrees":[90,0,0],"about":[0,0,0.72],"shape":{"cylinder":{"a":[0,0,0.67],"b":[0,0,0.77],"radius":0.3}}}}}
shoulder_p={"slab":{"box":{"centre":[0,0,0.42],"size":[0.56,0.12,0.84],"radius":0.012}},"cap":{"box":{"centre":[0,0,0.88],"size":[0.36,0.12,0.12],"radius":0.012}},"peak":{"rotate":{"degrees":[0,45,0],"about":[0,0,0.94],"shape":{"box":{"centre":[0,0,0.94],"size":[0.2,0.12,0.2],"radius":0.012}}}}}
cross_p={"shaft":{"box":{"centre":[0,0,0.55],"size":[0.16,0.12,1.1],"radius":0.012}},"arm":{"box":{"centre":[0,0,0.82],"size":[0.62,0.12,0.16],"radius":0.012}},"ring":{"rotate":{"degrees":[90,0,0],"about":[0,0,0.82],"shape":{"torus":{"centre":[0,0,0.82],"radius":0.19,"thickness":0.035,"axis":"z"}}}},"foot":{"box":{"centre":[0,0,0.08],"size":[0.4,0.26,0.16],"radius":0.012}}}
specs=[spec("prop_thornwall_urn",urn_parts,urn_shape,1.0,481,7000),
 hs("prop_thornwall_headstone_round",round_p,{"union":[{"ref":"slab"},{"ref":"top"}]},482,[([0.29,0,0.9],0.08),([-0.31,0.03,0.2],0.04)]),
 hs("prop_thornwall_headstone_shoulder",shoulder_p,{"union":[{"ref":"slab"},{"ref":"cap"},{"ref":"peak"}]},483,[([-0.28,0,0.84],0.07)]),
]
c=spec("prop_thornwall_grave_cross",cross_p,{"subtract":{"from":{"smooth_union":{"k":0.015,"shapes":[{"ref":"shaft"},{"ref":"arm"},{"ref":"ring"},{"ref":"foot"}]}},"cut":chips([([0.31,0,0.86],0.06)]),"k":0.01}},1.2,484,4000)
specs.append(c)
for s in specs:
    json.dump(s,open(OUT+s['id']+'.json','w'),indent=2); print(s['id'])
