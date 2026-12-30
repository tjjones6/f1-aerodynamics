#!/usr/bin/python3
"""Find the narrow gaps between wing elements, so the mesh can be refined there.

Usage: /usr/bin/python3 scripts/find_wing_slots.py STL_FOLDER OUT.stl [max_gap_mm=16]

Writes the facets of front_wing.stl and rear_wing.stl that face a different wing
element across a gap smaller than max_gap_mm. snappyHexMesh refines around them.
The geometry files are only read. Needs the system Python (python3-vtk9).
"""
import sys
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from vtkmodules.vtkCommonCore import vtkIdList, vtkPoints
from vtkmodules.vtkCommonDataModel import vtkPolyData
from vtkmodules.vtkFiltersCore import vtkCleanPolyData
from vtkmodules.vtkFiltersGeneral import vtkOBBTree
from vtkmodules.vtkFiltersModeling import vtkAdaptiveSubdivisionFilter
from vtkmodules.vtkIOGeometry import vtkSTLReader
from vtkmodules.util.numpy_support import vtk_to_numpy

FACET = 0.008      # split long facets to 8 mm so each one is tested locally


def load(path):
    r = vtkSTLReader(); r.SetFileName(path)
    c = vtkCleanPolyData(); c.SetInputConnection(r.GetOutputPort())
    c.ToleranceIsAbsoluteOn(); c.SetAbsoluteTolerance(1e-6)
    a = vtkAdaptiveSubdivisionFilter(); a.SetInputConnection(c.GetOutputPort())
    a.SetMaximumEdgeLength(FACET); a.SetMaximumTriangleArea(1.0); a.Update()
    return a.GetOutput()


def main():
    folder, out = sys.argv[1], sys.argv[2]
    gap = float(sys.argv[3]) / 1000 if len(sys.argv) > 3 else 0.016
    kept = []
    for name in ("front_wing", "rear_wing"):
        pd = load(f"{folder}/{name}.stl")
        pts = vtk_to_numpy(pd.GetPoints().GetData()).astype(float)
        tri = vtk_to_numpy(pd.GetPolys().GetConnectivityArray()).reshape(-1, 3)
        n = len(pts)
        g = coo_matrix((np.ones(2 * len(tri)), (tri[:, [0, 1]].ravel(), tri[:, [1, 2]].ravel())), (n, n))
        part = connected_components(g, directed=False)[1][tri[:, 0]]
        P = pts[tri]
        cen = P.mean(1)
        nor = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
        size = np.linalg.norm(nor, axis=1)
        ok = size > 1e-14
        nor[ok] /= size[ok, None]
        tree = vtkOBBTree(); tree.SetDataSet(pd); tree.BuildLocator()
        hit, ids, dist = vtkPoints(), vtkIdList(), []
        sel = np.zeros(len(tri), bool)
        # only facets inside the half domain; the mean plane of a slot is near horizontal
        for i in np.where(ok & (cen[:, 1] > -0.01) & (np.abs(nor[:, 2]) > 0.3))[0]:
            a, b = cen[i] + 1e-5 * nor[i], cen[i] + gap * nor[i]   # outward, into the air
            if tree.IntersectWithLine(a, b, hit, ids) and ids.GetNumberOfIds():
                j = ids.GetId(0)
                if part[j] != part[i] and nor[j] @ nor[i] < -0.5:
                    sel[i] = True
                    dist.append(np.linalg.norm(np.array(hit.GetPoint(0)) - a))
        q = P[sel]
        if len(q):
            c = q.mean(1)
            print(f"{name}: {len(q)} slot facets, gap min/median {min(dist)*1e3:.1f}/{np.median(dist)*1e3:.1f} mm, "
                  f"x {c[:,0].min():.2f}..{c[:,0].max():.2f}  y {c[:,1].min():.2f}..{c[:,1].max():.2f}  z {c[:,2].min():.2f}..{c[:,2].max():.2f}")
        else:
            print(f"WARNING: no slots found in {name}")
        kept.append(q)
    kept = np.concatenate(kept)
    if not len(kept):
        sys.exit("No wing slots found")
    with open(out, "w") as f:
        f.write("solid wing_slots\n")
        for t in kept:
            f.write("facet normal 0 0 0\nouter loop\n" + "".join("vertex %.7g %.7g %.7g\n" % tuple(v) for v in t) + "endloop\nendfacet\n")
        f.write("endsolid wing_slots\n")


main()
