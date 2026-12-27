from badge import *
import trimesh as tm
path=Path('badge')
shape=outline(w=53.94,h=24.75)
save=path/'fitted.geojson'
save.write_text(to_geojson(shape),encoding='utf8')
# svg view box expressed in original flat drawing coordinates; physical extents corrected for the chord fit.
svg=(path/'relief.svg').read_text(encoding='utf8').replace('width="50mm" height="22mm"','width="53.94mm" height="24.75mm" preserveAspectRatio="none"').replace('nominal width 50 mm','chord width 53.94 mm')
(path/'fitted.svg').write_text(svg,encoding='utf8')
mesh=tm.util.concatenate([tm.creation.extrude_polygon(p,height=.45,engine='earcut') for p in shape.geoms])
checks=dict(chord_mm=[53.94,24.75],trial_height_mm=.45,watertight=bool(mesh.is_watertight),volume_valid=bool(mesh.is_volume),faces=int(len(mesh.faces)),volume_mm3=float(mesh.volume),regions=len(shape.geoms),area_mm2=shape.area)
(path/'fitted_checks.json').write_text(json.dumps(checks,indent=2),encoding='utf8')
print(checks)
