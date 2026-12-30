"""Prepare the Voyager-AirShaper F1 Aero Update 2 STL for an OpenFOAM half-model.

Run from the project root:
  blender -b --factory-startup -P scripts/prep_geometry.py -- [options]

The published tyres are open tubes, so a wheel barrel joining the two beads is
added to keep air (and cells) out of them.

Nothing is removed: every connected part of the STL is assigned to one named
group and listed in manifest.csv. The script aborts if triangles go missing.
The car is not cut; put the symmetryPlane of the CFD domain at y = 0.

Output frame (metres): x downstream, y lateral, z up.
Origin: front axle (x), car centreline (y), ground under the front tyres (z).
"""
import argparse, csv, json, math, sys
from pathlib import Path

import bmesh, bpy
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
# Measured on the published STL (cm): centreline X, ground Y, front axle Z
CENTRE_X, GROUND_Y, FRONT_AXLE_Z = 613.415, 101.686, -19.3345
STL_DTYPE = np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])


def args():
    p = argparse.ArgumentParser()
    p.add_argument("--input", type=Path, default=ROOT / "geometry/Voyager-AirShaper-F1-Aero-Update2.stl")
    p.add_argument("--out", type=Path, default=ROOT / "geometry/prepared")
    p.add_argument("--tyre-sink-mm", type=float, default=3.0,
                   help="lower tyres and rims into the ground to avoid a line contact; 0 = as published")
    p.add_argument("--fill-holes-mm", type=float, default=10.0,
                   help="close holes smaller than this diameter; 0 = off")
    p.add_argument("--open-tyres", action="store_true", help="leave the tyres open, as published")
    p.add_argument("--speed-kmh", type=float, default=200.0)
    return p.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])


def read_stl(path):
    raw = path.read_bytes()
    n = int.from_bytes(raw[80:84], "little")
    if len(raw) != 84 + 50 * n:
        sys.exit(f"{path} is not a valid binary STL")
    p = np.frombuffer(raw, STL_DTYPE, n, 84)["v"].astype(float)
    return np.stack([FRONT_AXLE_Z - p[..., 2], CENTRE_X - p[..., 0], p[..., 1] - GROUND_Y], -1) / 100


def write_stl(path, tri):
    a = np.zeros(len(tri), STL_DTYPE)
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    a["n"] = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-30)
    a["v"] = tri
    path.write_bytes(path.stem.encode().ljust(80, b"\0") + len(a).to_bytes(4, "little") + a.tobytes())


def label_parts(faces, nv):
    """Connected-component label per face."""
    lab = np.arange(nv)
    while True:
        low = lab[faces].min(1)
        new = lab.copy()
        for k in range(3):
            np.minimum.at(new, faces[:, k], low)
            np.minimum.at(new, lab[faces[:, k]], low)
        new = new[new]
        if np.array_equal(new, lab):
            return np.unique(lab[faces[:, 0]], return_inverse=True)[1]
        lab = new


def classify(lo, hi, n):
    """Group name for one part, from its bounding box (m) and triangle count."""
    c, size = (lo + hi) / 2, hi - lo
    if lo[1] * hi[1] < 0:
        near, far = 0.0, max(-lo[1], hi[1])
    else:
        near, far = sorted((abs(lo[1]), abs(hi[1])))
    side = "left" if c[1] < 0 else "right"          # seen by the driver, facing -x
    axle = "front" if c[0] < 1.7 else "rear"
    if size[0] > 4:
        return "body"                                # chassis, sidepods, floor, BIB, halo
    if size[2] > .7 and size[0] > .7 and near > .5:
        return f"tyre_{axle}_{side}"
    if near > .92 and abs(c[0] - (0 if axle == "front" else 3.4474)) < .3:
        return f"rim_{axle}_{side}"
    if hi[0] < -.49:
        return "front_wing"
    if .7 < c[0] < 1.8 and size[0] > .8 and near > .2 and lo[2] < .06:
        return "strakes"
    if near > .4 and far < .66 and .9 < lo[0] and hi[0] < 1.4 and lo[2] > .6:
        return "mirrors"
    if n > 3000 and near == 0 and far < .03 and size[2] > .45 and lo[0] > 3:
        return "swan_neck"
    if lo[0] > 3.7 and lo[2] > .45:
        return "rear_wing"                           # slot brackets, DRS actuator, trim
    if n > 3000 and near > .11 and far < .24 and -.22 < lo[0] and hi[0] < .5:
        return "suspension_front"                    # wishbone fairings on the chassis
    if lo[0] > 3.4 and hi[2] > .86 or (far > .6 and size[2] > .55 and near == 0 and lo[0] > 3):
        return "rear_wing"
    if far < .15 and lo[2] > .605 and hi[2] < .90 and 1.35 < lo[0] and hi[0] < 1.77:
        return "driver_helmet"
    if far < .31 and .8 < lo[0] and hi[0] < 1.84 and hi[2] < .70:
        return "cockpit"
    if far < .31 and lo[0] < 0 and size[0] > 1.5:
        return "cockpit"                             # inner tub
    if near > .3 and axle == "front" and size[2] > .4:
        return "brake_ducts_front"
    if near > .35 and axle == "rear" and lo[0] > 2.9 and (size[2] > .3 or near > .45):
        return "brake_ducts_rear"
    if far > .3 and -.4 < lo[0] and hi[0] < .5:
        return "suspension_front"
    if far > .25 and lo[0] > 2.8:
        return "suspension_rear"
    if lo[0] > 2.4:
        return "rear_structure"                      # crash structure, exhaust, light
    return "details"                                 # cameras, antennas, sensors


def fill_small_holes(bm, limit, part_layer, part_size):
    """Close small planar-ish holes. Loose sheets are left alone, not doubled."""
    edges, filled = dict.fromkeys(e for e in bm.edges if e.is_boundary), 0     # ordered: repeatable output
    while edges:
        stack, loop = [edges.popitem()[0]], []
        while stack:
            e = stack.pop(); loop.append(e)
            for v in e.verts:
                for f in v.link_edges:
                    if f in edges:
                        del edges[f]; stack.append(f)
        verts = {v for e in loop for v in e.verts}
        if len(loop) < 3 or len(verts) != len(loop):
            continue
        co = np.array([v.co for v in verts])
        part = loop[0].link_faces[0][part_layer]
        if np.linalg.norm(np.ptp(co, 0)) > limit or part_size[part] < 10 * len(loop):
            continue
        new = bmesh.ops.edgeloop_fill(bm, edges=loop)["faces"]
        for f in new:
            f[part_layer] = part
        bmesh.ops.triangulate(bm, faces=new)
        filled += 1
    return filled


def add_barrel(bm, part_layer):
    """Join the two open bead loops of a tyre, making it a closed ring."""
    edges = [e for e in bm.edges if e.is_boundary]
    part = edges[0].link_faces[0][part_layer]
    new = bmesh.ops.bridge_loops(bm, edges=edges)["faces"]
    for f in new:
        f[part_layer] = part
    bmesh.ops.triangulate(bm, faces=new)
    if any(e.is_boundary for e in bm.edges):
        sys.exit("tyre is still open after adding the barrel")


def main():
    a = args()
    tri = read_stl(a.input)
    verts, idx = np.unique(tri.reshape(-1, 3), axis=0, return_inverse=True)
    faces = idx.reshape(-1, 3)
    part = label_parts(faces, len(verts))
    np_ = part.max() + 1
    size = np.bincount(part)
    lo, hi = np.full((np_, 3), np.inf), np.full((np_, 3), -np.inf)
    for k in range(3):
        np.minimum.at(lo, part, tri[:, k]); np.maximum.at(hi, part, tri[:, k])
    group = np.array([classify(lo[i], hi[i], size[i]) for i in range(np_)])

    for d in ("full", "half"):
        (a.out / d).mkdir(parents=True, exist_ok=True)
    with open(a.out / "manifest.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow("part group triangles in_half xmin ymin zmin xmax ymax zmax".split())
        for i in np.lexsort((-size, group)):
            w.writerow([i, group[i], size[i], int(hi[i, 1] > 0), *lo[i].round(4), *hi[i].round(4)])

    bpy.ops.wm.read_factory_settings(use_empty=True)
    report, total = {}, 0
    for g in sorted(set(group)):
        sel = np.where(group[part] == g)[0]
        total += len(sel)
        used, f = np.unique(faces[sel], return_inverse=True)
        v = verts[used].copy()
        if g.startswith(("tyre_", "rim_")):
            v[:, 2] -= a.tyre_sink_mm / 1000
        me = bpy.data.meshes.new(g)
        me.from_pydata(v.tolist(), [], f.reshape(-1, 3).tolist())
        bm = bmesh.new(); bm.from_mesh(me)
        layer = bm.faces.layers.int.new("part")
        bm.faces.ensure_lookup_table()
        if len(bm.faces) != len(sel):
            sys.exit(f"{g}: Blender dropped {len(sel) - len(bm.faces)} faces")
        for face, i in zip(bm.faces, part[sel]):
            face[layer] = int(i)
        filled = fill_small_holes(bm, a.fill_holes_mm / 1000, layer, size) if a.fill_holes_mm else 0
        if g.startswith("tyre_") and not a.open_tyres:
            add_barrel(bm, layer)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        open_edges = sum(e.is_boundary for e in bm.edges)
        bm.to_mesh(me); bm.free()
        ob = bpy.data.objects.new(g, me); bpy.context.scene.collection.objects.link(ob)

        co = np.empty(len(me.vertices) * 3, "f4"); me.vertices.foreach_get("co", co)
        fi = np.empty(len(me.polygons) * 3, "i4"); me.loops.foreach_get("vertex_index", fi)
        pi = np.empty(len(me.polygons), "i4"); me.attributes["part"].data.foreach_get("value", pi)
        out = co.reshape(-1, 3)[fi.reshape(-1, 3)]
        write_stl(a.out / "full" / f"{g}.stl", out)
        keep = hi[pi, 1] > 0          # whole parts only: centreline parts are kept uncut
        half = a.out / "half" / f"{g}.stl"
        if keep.any():
            write_stl(half, out[keep])
        report[g] = dict(parts=int((group == g).sum()), triangles_in=len(sel), triangles_out=len(out),
                         holes_filled=filled, open_edges_left=open_edges, in_half=bool(keep.any()))
    if total != len(tri):
        sys.exit(f"triangle count mismatch: {total} != {len(tri)}")

    wheels = {}
    for g in (g for g in report if g.startswith("tyre_")):
        p = np.concatenate([verts[np.unique(faces[group[part] == g])]])
        ax = np.linalg.eigh(np.cov((p - p.mean(0)).T))[1]
        axis = ax[:, np.argmax(abs(ax[1]))]; axis = axis * np.sign(axis[1])
        l, h = p.min(0), p.max(0)
        r = (h[2] - l[2]) / 2
        centre = (l + h) / 2 - [0, 0, a.tyre_sink_mm / 1000]
        wheels[g] = dict(centre=centre.round(5).tolist(), radius=round(r, 5), axis_estimate=axis.round(4).tolist(),
                         omega_rad_s=round(-a.speed_kmh / 3.6 / r, 2))
    json.dump(dict(input=a.input.name, triangles=len(tri), tyre_sink_mm=a.tyre_sink_mm, groups=report, wheels=wheels),
              open(a.out / "report.json", "w"), indent=2)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(a.out / "car_prepared.blend"))
    for g, r in report.items():
        print(f"{g:22s}", r)
    print(json.dumps(wheels, indent=1)); print("ALL TRIANGLES ACCOUNTED FOR:", total)


if __name__ == "__main__":
    main()
