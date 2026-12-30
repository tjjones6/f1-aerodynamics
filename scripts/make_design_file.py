"""Build geometry/design/car_design.blend, the file to edit for Aero Update 3.

  blender -b --factory-startup -P scripts/make_design_file.py

EDIT       body and strakes: the original low-poly cages with Mirror + Subdivision
CAR        every other group of the prepared (published) car
REFERENCE  the published body and strakes, for comparison only; never exported

Frame as in prep_geometry.py: metres, x downstream, y lateral, z up.
"""
import sys
from pathlib import Path

import bpy
from mathutils import Matrix

sys.path.insert(0, str(Path(__file__).resolve().parent))
from export_design import mesh_hash

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "geometry/Voyager-AirShaper-F1-Aero-Update2.blend"
PREPARED = ROOT / "geometry/prepared/car_prepared.blend"
OUT = ROOT / "geometry/design/car_design.blend"
# Source blend (cm, nose towards -y) to prepared frame. The published car has
# this body 9.9 mm lower than the .blend; measured by fitting it to the STL.
TO_PREPARED = Matrix(((0, .01, 0, 1.3613), (-.01, 0, 0, 0), (0, 0, .01, -.0099), (0, 0, 0, 1)))

if OUT.exists():
    sys.exit(f"{OUT} already exists and may contain your edits. Move it away first.")

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
col = {}
for name in ("EDIT", "CAR", "REFERENCE"):
    col[name] = bpy.data.collections.new(name)
    scene.collection.children.link(col[name])

with bpy.data.libraries.load(str(PREPARED)) as (src, dst):
    dst.objects = src.objects
for ob in dst.objects:
    ref = ob.name in ("body", "strakes")
    col["REFERENCE" if ref else "CAR"].objects.link(ob)
    if ref:
        ob.name += "_published"
        ob.color = (.9, .3, .1, 1)

with bpy.data.libraries.load(str(SOURCE)) as (src, dst):
    dst.objects = ["20221215_BODY"]
body = dst.objects[0]
col["EDIT"].objects.link(body)
body.data.transform(TO_PREPARED @ body.matrix_basis)     # bake, so the object has scale 1
body.matrix_basis = Matrix()
for m in body.modifiers:
    if m.type == "MIRROR":
        m.use_axis = (False, True, False)                # lateral axis is now y
    elif m.type == "SUBSURF":
        m.levels, m.render_levels = 2, 3                 # light on screen, fine on export
body.color = (.3, .6, .9, 1)

# Split body and strakes, so that editing one keeps the published other
bpy.context.view_layer.objects.active = body
body.select_set(True)
bpy.ops.mesh.separate(type="LOOSE")
cages = sorted(col["EDIT"].objects, key=lambda o: o.dimensions.x)
body = cages.pop()
bpy.ops.object.select_all(action="DESELECT")
for ob in cages:
    ob.select_set(True)
strakes = bpy.context.view_layer.objects.active = cages[0]
bpy.ops.object.join()
bpy.ops.object.select_all(action="DESELECT")
body.name = body.data.name = "body"
strakes.name = strakes.data.name = "strakes"

for ob in [*col["EDIT"].objects, *col["CAR"].objects]:
    ob["baseline_hash"] = mesh_hash(ob)
bpy.context.view_layer.layer_collection.children["REFERENCE"].hide_viewport = True
bpy.context.view_layer.objects.active = body
scene.unit_settings.system = "METRIC"
OUT.parent.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=str(OUT))
print("WROTE", OUT)
