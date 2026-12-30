#!/usr/bin/python3
"""Wing slots as meshed, against the original geometry.

  /usr/bin/python3 plot_wing_slots.py ../cases/baseline_coarse ../cases/baseline_coarse_slots

Needs the system Python (python3-vtk9). Reads only the wing surfaces, so it is light on memory.
"""
from vtkmodules.vtkCommonDataModel import vtkPlane
from vtkmodules.vtkFiltersCore import vtkCutter
from vtkmodules.vtkIOGeometry import vtkSTLReader
from vtkmodules.vtkIOParallel import vtkPOpenFOAMReader
from vtkmodules.vtkParallelCore import vtkDummyController
from vtkmodules.util.numpy_support import vtk_to_numpy
from matplotlib.collections import LineCollection
from aero_data import *

STL = ROOT.parent / "geometry/prepared/half"
VIEWS = [("Front wing, second slot, $y=0.6$ m", "front_wing", 0.6, (-790, -710, 160, 225)),
         ("Rear wing slot, $y=0.3$ m", "rear_wing", 0.3, (3835, 3915, 830, 895))]


def leaves(d):
    if d is not None and d.IsA("vtkMultiBlockDataSet"):
        for i in range(d.GetNumberOfBlocks()):
            yield from leaves(d.GetBlock(i))
    elif d is not None and d.GetNumberOfCells():
        yield d


def mesh_surface(case, patch):
    ctl = vtkDummyController()
    r = vtkPOpenFOAMReader()
    r.SetController(ctl)
    r.SetFileName(str(next(case.glob("*.foam"))))
    r.SetCaseType(0)
    r.UpdateInformation()
    names = [r.GetPatchArrayName(i) for i in range(r.GetNumberOfPatchArrays())]
    r.DisableAllPatchArrays()
    r.DisableAllCellArrays()
    for n in names:
        if n.split("/")[-1] == patch:
            r.SetPatchArrayStatus(n, 1)
    r.Update()
    return list(leaves(r.GetOutput()))


def stl_surface(name):
    r = vtkSTLReader()
    r.SetFileName(str(STL / f"{name}.stl"))
    r.Update()
    return [r.GetOutput()]


def section(surfaces, y):
    """Line segments of the surface at this y, in mm."""
    out = []
    for d in surfaces:
        p = vtkPlane()
        p.SetOrigin(0, y + 1e-5, 0)
        p.SetNormal(0, 1, 0)
        c = vtkCutter()
        c.SetCutFunction(p)
        c.SetInputData(d)
        c.Update()
        o = c.GetOutput()
        if o.GetNumberOfCells():
            q = 1000 * vtk_to_numpy(o.GetPoints().GetData())[:, [0, 2]]
            off, con = (vtk_to_numpy(x) for x in (o.GetLines().GetOffsetsArray(), o.GetLines().GetConnectivityArray()))
            out += [q[con[off[i]:off[i + 1]]] for i in range(len(off) - 1)]
    return out


def main(args):
    fig, axes = plt.subplots(1, 2, figsize=(DOUBLE, 3.3))
    for i, (ax, (title, patch, y, box)) in enumerate(zip(axes, VIEWS)):
        ax.add_collection(LineCollection(section(stl_surface(patch), y), colors="#bbbbbb", linewidths=3.5, label="Original geometry"))
        for c, col, ls in zip(args.cases, COLORS[1::-1] if len(args.cases) == 2 else COLORS, STYLES):
            ax.add_collection(LineCollection(section(mesh_surface(c, patch), y), colors=col, linewidths=1.1, label=case_label(c)))
        ax.set_xlim(box[:2])
        ax.set_ylim(box[2:])
        ax.set_aspect("equal")
        ax.set_xlabel("$x$ (mm)")
        ax.set_ylabel("$z$ (mm)")
        ax.set_title(f"({'ab'[i]}) {title}", loc="left")
    fig.get_layout_engine().set(rect=(0, 0, 1, 0.91))       # "outside" legends need a newer matplotlib than the system one
    fig.legend(*axes[0].get_legend_handles_labels(), loc="upper center", ncols=3)
    save(fig, args.out, "wing_slots")


if __name__ == "__main__":
    main(prepare(cli(__doc__).parse_args()))
