# F1 Aerodynamics: Voyager-AirShaper Car in OpenFOAM

<p align="center">
  <img src="postprocessing/figures/geometry/geometry_iso.png" width="820" alt="Voyager-AirShaper F1 car, Aero Update 2 geometry">
  <br>
  <em>The Voyager-AirShaper F1 car, Aero Update 2: the baseline for this project.</em>
</p>

This project simulates the open **Voyager-AirShaper F1 car** with free software, then uses that baseline to design an
improved car for **Aero Update 3** of the [AirShaper F1 aerodynamics challenge](https://airshaper.com/f1-aerodynamics-challenge).
It uses **OpenFOAM v2312** with **snappyHexMesh** grids, a **half-car model**, moving ground and rotating wheels, at
200 km/h.

> **Status (29 December 2026): baseline in progress.** The geometry, meshing, design and post-processing tools work. The
> coarse baseline does **not yet** reproduce AirShaper's published downforce, so no design conclusions should be drawn from
> it. See [Results so far](#results-so-far).

## Goals and scope

**The Aero Update 3 target:** keep the downforce of Update 2 and **cut drag by 3%**. The challenge suggests two areas to work on:
the flow separation at the sidepod intake, and a rear wing with proper airfoil sections.

| Stage | What it involves | Status |
|---|---|---|
| 1. Geometry | Clean, named, half-car geometry with nothing from the published model removed | Done |
| 2. Coarse baseline | A coarse mesh that gives sensible forces and flow | **In progress** |
| 3. Grid study | Three meshes, with the Grid Convergence Index (GCI) for drag, lift and balance | Planned |
| 4. Baseline comparison | Our Update 2 results against AirShaper's published ones | Planned |
| 5. Aero Update 3 | Sidepod and rear wing changes, each compared with the baseline on the same mesh | Tools ready |
| 6. Report | Written report using the figures from `postprocessing/` | Planned |

**Included:** steady RANS, straight-line running at one speed and one ride height.

**Not included:** cornering or yaw, unsteady simulation, engine and cooling flow, heat transfer, and tyre deformation.

The grid study matters most here. A 3% drag change only means something if the mesh error is smaller than that, or
largely cancels between two designs on the same mesh. AirShaper's results are an outside check, not a substitute for it.

## Geometry

<table>
  <tr>
    <td align="center"><img src="postprocessing/figures/geometry/geometry_side.png" width="440"><br><b>Side</b></td>
    <td align="center"><img src="postprocessing/figures/geometry/geometry_front.png" width="300"><br><b>Front</b></td>
  </tr>
  <tr>
    <td align="center"><img src="postprocessing/figures/geometry/geometry_top.png" width="440"><br><b>Top</b></td>
    <td align="center"><img src="postprocessing/figures/geometry/geometry_rear.png" width="300"><br><b>Rear</b></td>
  </tr>
  <tr>
    <td align="center"><img src="postprocessing/figures/geometry/geometry_floor.png" width="440"><br><b>Floor, from below</b></td>
    <td align="center"><img src="postprocessing/figures/geometry/geometry_groups.png" width="300"><br><b>Force groups</b></td>
  </tr>
</table>

Force groups: front wing (blue), rear wing and swan neck (orange), body, floor and strakes (green), wheels (yellow), and
everything else (pink). Forces are reported separately for each.

| | |
|---|---|
| Source | `Voyager-AirShaper-F1-Aero-Update2.stl`, 1,303,650 triangles |
| Prepared parts | 22 named groups for the full car, 18 for the half car |
| Coordinates | Metres. *x* downstream, *y* to the side, *z* up. Origin on the ground at the front axle, on the centreline |
| Wheelbase | 3.447 m |
| Frontal area | 1.703 m² measured (AirShaper quotes 1.70 m²) |

**What the preparation changes.** Every published triangle is kept. The script only adds 1,442 triangles, which close small
holes and the insides of the tyres, and lowers the wheels 3 mm into the ground to give a clean contact patch.

**Why a half car.** The bodywork is symmetric to within a few millimetres, so half the cells give the same steady
solution. The STL files keep whole parts, and OpenFOAM makes the actual cut with its symmetry plane at *y* = 0.

## Method at a glance

| | |
|---|---|
| Solver | OpenFOAM v2312, `simpleFoam` (steady, incompressible, SIMPLEC) |
| Turbulence | k–ω SST with wall functions (`nutUSpaldingWallFunction`) |
| Conditions | 55.56 m/s (200 km/h), air at 15 °C, 1.225 kg/m³, Re ≈ 1.3 × 10⁷ based on wheelbase |
| Domain | 42 × 8 × 8 m half domain, from 12 m ahead of the front axle to 30 m behind |
| Ground and wheels | Ground moves at car speed. Wheels rotate about their own cambered axes |
| Mesh | snappyHexMesh, 2–3 prism layers on the main surfaces, extra refinement in the wing slots |
| Schemes | Second-order upwind for velocity, first-order upwind for turbulence |
| Coefficients | Half-car reference area of 0.8514 m², so values compare directly with a full car. Negative C<sub>L</sub> is downforce |
| Averaging | Mean over the last iterations of each run, with the window stated beside every result |
| Hardware | Intel i9-11900H laptop, 8 cores, 16 GB (12 GB for WSL2) |

## Results so far

All of these are **preliminary**, on coarse meshes. AirShaper's values are from their Update 2 report, which used the same type
of turbulence model on 72.7 million cells for the full car.

<!-- RESULTS:BEGIN -->
| | Cells | C<sub>D</sub> | C<sub>L</sub> | Front balance |
|---|---|---|---|---|
| Coarse, first attempt (slots sealed) | 1.41M | 0.832 | −1.118 | 31.9% |
| Coarse, refined slots (still running) | 1.56M | 0.880 | −1.366 | 40.7% |
| **AirShaper, Update 2** | 72.7M | **0.910** | **−2.437** | **36.0%** |

Our values are averages of 300 iterations: 1352–1651 for the first run and 420–719 for the second.
<!-- RESULTS:END -->

### Finding 1: a coarse mesh can seal the wing slots

<p align="center"><img src="postprocessing/figures/baseline_coarse_vs_baseline_coarse_slots/wing_slots.png" width="820"></p>

The slots between wing elements are only about 1 cm wide. With 7.8 mm cells, the mesher bridged the rear wing slot and part of the
front wing's second slot, and the flow behind them separated. Refining only the slots to 3.9 mm reopened them for 10% more
cells. Downforce rose by about 36% on the front wing and 20% on the rear wing.

`scripts/find_wing_slots.py` finds the slots from the geometry, so the refinement also follows redesigned wings.

### Open question: downforce from the floor

<p align="center"><img src="postprocessing/figures/baseline_coarse_vs_baseline_coarse_slots/component_breakdown.png" width="820"></p>

Opening the slots barely changed the body and floor, which stay near C<sub>L</sub> = −0.52. Under the floor, the flow loses energy
behind the strakes and partly separates in the diffuser. The lowest part of the floor has only about two cells beneath it, so
resolution is the main suspect, but this is **not yet confirmed**. The next case, `baseline_coarse_floor`, tests it by refining
the floor, its edge and the front tyre wake.

### Force histories

<p align="center"><img src="postprocessing/figures/baseline_coarse_vs_baseline_coarse_slots/force_history.png" width="820"></p>

Every run starts from an idealised, fully attached flow, so downforce starts too high and falls before settling after about 400
iterations. Thin lines are raw values and thick lines are 100-iteration averages.

## Planned grid study

Cells shrink by the same factor each time, and every mesh uses the same refinement zones and settings.

| Mesh | Base cell | Refinement factor |
|---|---|---|
| Coarse | 1.000 m | – |
| Medium | 0.667 m | 1.5 |
| Fine | 0.444 m | 1.5 |

The fine mesh has to fit in about 10 GB of memory, which we expect to limit it to around 8 million cells. If the floor needs
more refinement, the refined regions or the fine base cell will have to be adjusted. `Allmesh` still uses a 0.5 m base cell for `fine`.

`postprocessing/grid_study.py` calculates the GCI following Celik et al. (2008).

## Repository layout

```
f1-aerodynamics/
├── geometry/
│   ├── Voyager-AirShaper-F1-Aero-Update2.*   the published model (never modified)
│   ├── prepared/                             named STLs in metres: full/ and half/, plus manifest and report
│   ├── design/car_design.blend               editable car for design changes
│   └── variants/                             exported designs; body_control is the unedited control
├── scripts/                                  geometry preparation, design export, slot finder, force summary
├── cases/
│   ├── baseline/                             main case, currently holding a 5.43M-cell fine mesh (not solved)
│   ├── baseline_coarse/                      first coarse run, slots sealed (kept for comparison)
│   ├── baseline_coarse_slots/                coarse with refined wing slots
│   └── baseline_coarse_floor/                adds floor, floor edge and tyre wake refinement
└── postprocessing/                           monitoring and report figures (see its README)
    └── figures/                              PDF and PNG output, by case
```

The car geometry (`.stl` and `.blend`), meshes, solver results and logs are not tracked by git. Download the Update 2 model from
AirShaper into `geometry/`; the scripts rebuild the rest, except your own edits to the design file.

## How to run it

**You need:** OpenFOAM v2312 (Linux or WSL2), Blender 4.5, Python 3 with `numpy` and `matplotlib` 3.7 or later, and the system packages
`python3-vtk9`, `python3-scipy` and `python3-matplotlib` for the slot finder and slot figure.

Run these from the project folder.

**1. Prepare the geometry** (already done; only needed if the published model changes)
```bash
blender -b --factory-startup -P scripts/prep_geometry.py
```

**2. Mesh and solve a case**
```bash
cd cases/baseline_coarse_slots
./Allmesh coarse        # coarse, medium or fine (the default)
./Allrun                # run again to continue from the last saved iteration
```
`Allmesh` refuses to overwrite a case that has results, unless you set `FORCE=1`. To try another mesh, copy the case first.

**3. Watch the run and make the figures**
```bash
cd postprocessing
python3 monitor.py ../cases/baseline_coarse_slots --watch 60
python3 plot_forces.py ../cases/baseline_coarse ../cases/baseline_coarse_slots
```
See [`postprocessing/README.md`](postprocessing/README.md) for every script.

**4. Render the geometry**
```bash
blender -b -P postprocessing/blender_geometry.py
```

## Making a design change

1. Open `geometry/design/car_design.blend` in Blender, and save it under a new name.
2. Edit the body and strakes in the `EDIT` collection. The other parts are in `CAR`.
3. Export it. Parts you didn't change are copied exactly, so only your edits differ from the baseline:
   ```bash
   blender -b geometry/design/MY_DESIGN.blend -P scripts/export_design.py -- my_design
   ```
4. Copy the current best baseline case, then mesh it with the new geometry, using the same preset as the baseline:
   ```bash
   GEOMETRY=../../geometry/variants/my_design ./Allmesh coarse
   ```

**Compare body and strake changes with `body_control`, not the published car.** The editable body differs from the published
one by a median of 0.16 mm, and `body_control` cancels that difference out.

## Known limitations

- The coarse meshes under-predict downforce by a wide margin, and the cause is only partly understood.
- Residuals level off instead of falling steadily, because the flow keeps fluctuating slightly. Results are therefore averages.
- On the coarse mesh, average y⁺ on the rims, small details and ground is above the usual 30–300 range for wall functions.
- The half model ignores small left-right differences in the cockpit and front wheel parts.

## Sources and licensing

- **Car model and reference results:** Voyager and AirShaper, from the
  [F1 aerodynamics challenge](https://airshaper.com/f1-aerodynamics-challenge). We found no licence stated for the model files,
  so check with AirShaper before sharing the geometry or anything derived from it.
- **Grid Convergence Index:** I. B. Celik et al., "Procedure for Estimation and Reporting of Uncertainty Due to Discretization in CFD
  Applications," *Journal of Fluids Engineering* 130(7), 078001 (2008).
