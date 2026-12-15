"""Cut a door through the orangery's drum wall below one arch (glTF +Z side)."""
import bpy, bmesh, math, sys
for path in sys.argv[sys.argv.index('--')+1:]:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=path)
    o=[o for o in bpy.context.scene.objects if o.type=='MESH'][0]
    xs=[(o.matrix_world@v.co) for v in o.data.vertices]
    zmin=min(p.z for p in xs); zmax=max(p.z for p in xs); h=zmax-zmin
    cx=(min(p.x for p in xs)+max(p.x for p in xs))/2; cy=(min(p.y for p in xs)+max(p.y for p in xs))/2
    half=(max(p.x for p in xs)-min(p.x for p in xs))/2
    bm=bmesh.new(); bm.from_mesh(o.data)
    mw=o.matrix_world
    kill=[]
    for f in bm.faces:
        c=mw@f.calc_center_median()
        a=math.degrees(math.atan2(c.y-cy,c.x-cx))%360
        r=math.hypot(c.x-cx,c.y-cy)
        if (c.z-zmin)/h<2.6/15.75 and r/half>0.72 and 259<a<281:
            kill.append(f)
    bmesh.ops.delete(bm,geom=kill,context='FACES')
    bm.to_mesh(o.data); bm.free()
    print(path,'cut',len(kill))
    bpy.ops.export_scene.gltf(filepath=path,export_format='GLB',use_selection=False)
