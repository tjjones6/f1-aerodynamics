"""Export a design from car_design.blend as STL files ready for snappyHexMesh.

  blender -b geometry/design/car_design.blend -P scripts/export_design.py -- NAME [--control] [--force]

Writes geometry/variants/NAME. Parts you did not change are copied byte for byte
from geometry/prepared/half, so only your edits differ from the baseline.
Save the .blend first: this reads the saved file.
"""
import argparse, hashlib, json, os, re, shutil, sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from prep_geometry import STL_DTYPE, label_parts, write_stl

ROOT = Path(__file__).resolve().parent.parent
BASELINE = ROOT / "geometry/prepared/half"
SNAPPY = ROOT / "cases/baseline/system/snappyHexMeshDict"


def mesh_hash(ob):
    """Fingerprint of everything that defines the exported shape of an object."""
    h = hashlib.sha256()
    me = ob.data
    for seq, attr, n, t in ((me.vertices, "co", 3, "f4"), (me.loops, "vertex_index", 1, "i4"),
                            (me.polygons, "loop_total", 1, "i4")):
        a = np.empty(len(seq) * n, t); seq.foreach_get(attr, a); h.update(a.tobytes())
    if ob.data.attributes.get("crease_edge"):
        a = np.empty(len(me.edges), "f4"); me.attributes["crease_edge"].data.foreach_get("value", a); h.update(a.tobytes())
    h.update(np.round(np.array(ob.matrix_basis), 7).tobytes())
    for m in ob.modifiers:
        h.update(f"{m.type}{getattr(m, 'render_levels', '')}{m.show_render}".encode())
        for p in m.bl_rna.properties:                    # numbers only: names and UI state do not matter
            if p.type in ("FLOAT", "BOOLEAN") and not p.is_readonly and not p.identifier.startswith(("show_", "is_", "use_pin")):
                v = getattr(m, p.identifier)
                h.update(f"{p.identifier}{tuple(v) if getattr(p, 'is_array', False) else v}".encode())
    if me.shape_keys:
        h.update(b"shape_keys" + str([(k.name, k.value) for k in me.shape_keys.key_blocks]).encode())
    return h.hexdigest()


def triangles(ob):
    """World-space triangles with modifiers at export (render) level."""
    for m in ob.modifiers:
        if m.type == "SUBSURF":
            m.levels = m.render_levels
    bpy.context.view_layer.update()
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = ev.to_mesh(); me.calc_loop_triangles()
    v = np.empty(len(me.vertices) * 3, "f4"); me.vertices.foreach_get("co", v)
    f = np.empty(len(me.loop_triangles) * 3, "i4"); me.loop_triangles.foreach_get("vertices", f)
    mw = np.array(ob.matrix_world)
    v = v.reshape(-1, 3) @ mw[:3, :3].T + mw[:3, 3]
    f = f.reshape(-1, 3)
    if np.linalg.det(mw[:3, :3]) < 0:
        f = f[:, ::-1]
    ev.to_mesh_clear()
    return v, f


def open_edges(f):
    e = np.sort(np.vstack([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), 1)
    return int((np.unique(e, axis=0, return_counts=True)[1] == 1).sum())


def main():
    p = argparse.ArgumentParser()
    p.add_argument("name")
    p.add_argument("--control", action="store_true", help="export the editable body and strakes even if unchanged")
    p.add_argument("--force", action="store_true", help="overwrite an existing variant")
    a = p.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", a.name) or a.name.startswith("."):
        sys.exit("Use only letters, digits, _ . - in the variant name")
    out = ROOT / "geometry/variants" / a.name
    if out.exists() and not a.force:
        sys.exit(f"{out} exists. Choose another name or add --force.")

    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    parts, changed, new = {}, [], []
    objects = [o for c in ("EDIT", "CAR") for o in bpy.data.collections[c].all_objects if o.type == "MESH"]
    known = {f.stem for f in BASELINE.glob("*.stl")}
    for ob in objects:
        same = ob.get("baseline_hash") == mesh_hash(ob)
        if ob.name in known and same and not (a.control and ob.name in ("body", "strakes")):
            continue
        elif ob.name in known or "baseline_hash" not in ob:
            if ob.name not in known:
                new.append(ob.name)
            changed.append(ob.name)
            parts[ob.name] = triangles(ob)
        # else: an unchanged left-hand wheel, which lies outside the half domain
    names = {o.name for o in objects}
    missing = sorted(known - names)
    if missing:
        sys.exit(f"Missing from the design file (deleted or renamed): {', '.join(missing)}")

    if out.exists():
        for old in out.glob("*.stl"):
            old.unlink()
    out.mkdir(parents=True, exist_ok=True)
    report, warn = {}, []
    for g in sorted(known - set(parts)):
        shutil.copyfile(BASELINE / f"{g}.stl", out / f"{g}.stl")
    for g, (v, f) in parts.items():
        if not len(f):
            sys.exit(f"{g} has no faces")
        lab = label_parts(f, len(v))
        top = np.full(lab.max() + 1, -np.inf); np.maximum.at(top, lab, v[f, 1].max(1))
        f = f[top[lab] > 0]                              # whole parts that reach y > 0
        if not len(f):
            sys.exit(f"{g} lies entirely at y < 0, outside the half domain")
        tri = v[f]; write_stl(out / f"{g}.stl", tri)
        r = dict(triangles=len(f), open_edges=open_edges(f), min=tri.min((0, 1)).round(4).tolist(), max=tri.max((0, 1)).round(4).tolist())
        if g in known:
            b = np.fromfile(BASELINE / f"{g}.stl", STL_DTYPE, offset=84)["v"].astype(float)
            r["baseline_min"], r["baseline_max"] = b.min((0, 1)).round(4).tolist(), b.max((0, 1)).round(4).tolist()
            b_open = open_edges(np.unique(b.reshape(-1, 3), axis=0, return_inverse=True)[1].reshape(-1, 3))
        else:
            b_open = 0
        if r["open_edges"] > b_open:
            warn.append(f"{g}: {r['open_edges']} open edges (baseline {b_open}); air may leak inside")
        if r["min"][2] <= 0 and not g.startswith("tyre_"):
            warn.append(f"{g}: touches or goes below the ground (z = {r['min'][2]})")
        report[g] = r
    snappy = SNAPPY.read_text() if SNAPPY.exists() else ""
    for g in new:
        if f"{g}.stl" not in snappy:
            warn.append(f"{g} is a new part: add it to 'geometry' and 'refinementSurfaces' in snappyHexMeshDict or it is ignored")
    json.dump(dict(source=os.path.relpath(bpy.data.filepath, ROOT), changed=sorted(changed), parts=report, warnings=warn), open(out / "variant.json", "w"), indent=2)

    print("\nVARIANT", out)
    print("changed:", ", ".join(sorted(changed)) or "nothing (identical to the baseline)")
    for g, r in report.items():
        print(f"  {g:18s}", r)
    for x in warn:
        print("WARNING", x)


if __name__ == "__main__":
    main()
