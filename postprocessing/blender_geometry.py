"""Render the prepared car geometry for the README and report.

  blender -b -P postprocessing/blender_geometry.py -- [--views iso,rear,...] [--stl FOLDER] [--out FOLDER]
                                                      [--samples 64] [--scale 100] [--threads 4]

Views: iso, rear, side, front, top, floor (from below), groups (coloured by force group).
Use --stl geometry/variants/NAME to render a design variant (half models are mirrored).
"""
import argparse
import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser()
p.add_argument("--views", default="iso,rear,side,front,top,floor,groups")
p.add_argument("--stl", type=Path, default=ROOT / "geometry/prepared/full")
p.add_argument("--out", type=Path, default=ROOT / "postprocessing/figures/geometry")
p.add_argument("--samples", type=int, default=64)
p.add_argument("--scale", type=int, default=100)
p.add_argument("--threads", type=int, default=4)
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
a.out.mkdir(parents=True, exist_ok=True)

# name: direction towards the camera, width of view (m), centre, resolution
VIEWS = {
    "iso": ((-1.0, -0.85, 0.52), 5.3, (1.42, 0, 0.42), (1600, 1000)),
    "rear": ((1.0, -0.85, 0.52), 5.3, (1.42, 0, 0.42), (1600, 1000)),
    "side": ((0, -1, 0), 5.8, (1.4, 0, 0.52), (1600, 460)),
    "front": ((-1, 0, 0), 2.3, (0, 0, 0.55), (1000, 600)),
    "top": ((0, 0, 1), 5.8, (1.4, 0, 0), (1600, 640)),
    "floor": ((0, 0, -1), 5.8, (1.4, 0, 0), (1600, 640)),
    "groups": ((-1.0, -0.85, 0.52), 5.3, (1.42, 0, 0.42), (1600, 1000)),
}
GROUP_COLOR = {"front_wing": "#257de0", "rear_wing": "#f47230", "swan_neck": "#f47230", "body": "#00b894",
               "strakes": "#00b894", "tyre": "#f2a600", "rim": "#f2a600"}      # same as plot_components.py
OTHER = "#ee7fac"


def linear(h):
    v = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in v] + [1]


def material(name, color, rough, metal=0.0, coat=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = linear(color)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Coat Weight"].default_value = coat
    return m


paint = material("paint", "#4f78a8", 0.35, 0.3, 0.6)
carbon = material("carbon", "#2b2e33", 0.4, 0.2, 0.3)
rubber = material("rubber", "#17181a", 0.85)
metal = material("metal", "#9aa0a8", 0.35, 0.8)
helmet = material("helmet", "#d9dde2", 0.3, 0.0, 0.5)
REAL = {"body": paint, "mirrors": paint, "driver_helmet": helmet, "tyre": rubber, "rim": metal}
groups = {c: material("g" + c, c, 0.5) for c in {*GROUP_COLOR.values(), OTHER}}


def pick(name, table, default):
    return next((v for k, v in table.items() if name.startswith(k)), default)


bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete()
half = not any("left" in f.stem for f in a.stl.glob("*.stl"))
cars = []
for f in sorted(a.stl.glob("*.stl")):
    bpy.ops.wm.stl_import(filepath=str(f))
    o = bpy.context.object
    m = o.modifiers.new("weld", "WELD")
    m.merge_threshold = 1e-5
    if half:
        m = o.modifiers.new("mirror", "MIRROR")
        m.use_axis = (False, True, False)
        m.use_bisect_axis = (False, True, False)
    for m in list(o.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(30))
    o.data.materials.clear()
    o.data.materials.append(paint)
    cars.append(o)
if not cars:
    raise SystemExit(f"No STL files in {a.stl}")

s = bpy.context.scene
s.render.engine = "CYCLES"
s.cycles.device = "CPU"
s.cycles.samples = a.samples
s.cycles.use_denoising = True
s.render.threads_mode = "FIXED"
s.render.threads = a.threads
s.view_settings.view_transform = "Standard"
s.view_settings.exposure = -0.25
s.render.image_settings.file_format = "PNG"
w = bpy.data.worlds.new("w")
s.world = w
w.use_nodes = True
w.node_tree.nodes["Background"].inputs["Color"].default_value = (1, 1, 1, 1)
w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.55
s.render.film_transparent = True

# opaque white behind the transparent film, so the image reads the same on light and dark pages
s.use_nodes = True
t = s.node_tree
over = t.nodes.new("CompositorNodeAlphaOver")
over.inputs[1].default_value = (2 ** 0.25,) * 3 + (1,)      # stays white after the exposure change
t.links.new(t.nodes["Render Layers"].outputs["Image"], over.inputs[2])
t.links.new(over.outputs["Image"], t.nodes["Composite"].inputs["Image"])

bpy.ops.mesh.primitive_plane_add(size=200, location=(0, 0, 0))
ground = bpy.context.object
ground.is_shadow_catcher = True


def light(loc, energy, size):
    bpy.ops.object.light_add(type="AREA", location=loc)
    l = bpy.context.object
    l.data.energy, l.data.size = energy, size
    l.rotation_euler = (Vector((1.4, 0, 0.3)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


light((-3, -5, 5), 500, 3)
light((6, -4, 5), 350, 3)
light((1.4, 5, 6), 300, 4)
light((0, -3, -5), 350, 4)      # reaches only the view from below; the ground hides it otherwise

cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
s.collection.objects.link(cam)
s.camera = cam
cam.data.type = "ORTHO"
for v in a.views.split(","):
    d, width, centre, res = VIEWS[v]
    d = Vector(d).normalized()
    cam.location = Vector(centre) + 20 * d
    up = Vector((0, 0, 1)) if abs(d.z) < 0.99 else Vector((0, d.z, 0))      # nose to the left from above and below
    right = up.cross(d).normalized()
    cam.rotation_euler = Matrix((right, d.cross(right), d)).transposed().to_euler()
    cam.data.ortho_scale = width
    s.render.resolution_x, s.render.resolution_y = res
    s.render.resolution_percentage = a.scale
    ground.hide_render = v in ("floor", "top")
    for o in cars:
        n = o.name
        o.data.materials[0] = groups[pick(n, GROUP_COLOR, OTHER)] if v == "groups" else pick(n, REAL, carbon)
    s.render.filepath = str(a.out / f"geometry_{v}.png")
    bpy.ops.render.render(write_still=True)
