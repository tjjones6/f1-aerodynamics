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

> **Status (30 December 2026): baseline in progress.** The geometry, meshing, design and post-processing tools work. The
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
| Coarse, first attempt (slots sealed) | 1.41M | 0.830 | −1.119 | 31.8% |
| Coarse, refined slots | 1.56M | 0.878 | −1.365 | 40.3% |
| Coarse, refined slots and floor | 2.39M | 0.872 | −1.423 | 38.9% |
| … with second-order turbulence | 2.39M | 0.869 | −1.416 | 36.1% |
| … and a looser gradient limiter | 2.39M | 0.864 | −1.390 | 37.5% |
| … and refined wings | 3.55M | 0.872 | −1.393 | 39.1% |
| **AirShaper, Update 2** | 72.7M | **0.910** | **−2.437** | **36.0%** |

Our values are averages of the last 500 iterations: 1152–1651 for the first run, 1001–1500 for the refined
wings run and 501–1000 for the others.
The three 2.39M-cell runs were still drifting during that window. Over the last 200 iterations they average C<sub>L</sub> = −1.388, −1.390 and
−1.363, against −1.371 for the slots run. The refined wings run was therefore extended to 1,500 iterations; its last 200 average −1.370.
<!-- RESULTS:END -->

### Finding 1: a coarse mesh can seal the wing slots

<p align="center"><img src="postprocessing/figures/baseline_coarse_vs_baseline_coarse_slots/wing_slots.png" width="820"></p>

The slots between wing elements are only about 1 cm wide. With 7.8 mm cells, the mesher bridged the rear wing slot and part of the
front wing's second slot, and the flow behind them separated. Refining only the slots to 3.9 mm reopened them for 10% more
cells. Downforce rose by about 35% on the front wing and 20% on the rear wing.

`scripts/find_wing_slots.py` finds the slots from the geometry, so the refinement also follows redesigned wings.

### Finding 2: refining the floor barely changed its downforce

<p align="center"><img src="postprocessing/figures/baseline_coarse_vs_baseline_coarse_slots_vs_baseline_coarse_floor/component_breakdown.png" width="820"></p>

Opening the slots left the body and floor almost unchanged (C<sub>L</sub> = −0.51 to −0.53). The next suspect was resolution, since only about
two cells fitted under the lowest part of the floor. `baseline_coarse_floor` halved the cell size under the floor and in the diffuser,
and refined the floor edge and front tyre wake, for 53% more cells.

The floor made more downforce at first, but the gain faded. Over the last 200 iterations the body and floor average
C<sub>L</sub> = −0.550, against −0.543 for the slots run. The finer mesh shows the strake vortices more clearly, but the flow still loses energy
behind the strakes and still breaks down in the diffuser.

### Finding 3: the numerical schemes are not the cause either

<p align="center"><img src="postprocessing/figures/baseline_coarse_floor_vs_baseline_coarse_floor_turb2nd_vs_baseline_coarse_floor_turb2nd_gradlim/force_history.png" width="820"></p>

Two runs on the floor mesh each changed one more setting: second-order instead of first-order convection for k and omega, then a velocity
gradient limiter of 0.5 instead of 1. Total downforce over the last 200 iterations stayed within about 2%, which is no larger
than the drift within each run.

With second-order convection, the solver sometimes had to correct negative k or omega values, which never happened with the first-order
scheme. In the last 500 iterations it corrected k in about 60% of iterations with the stricter limiter and 12% with the looser one.

### Finding 4: refining the wings moved downforce around, but added little

<p align="center"><img src="postprocessing/figures/baseline_coarse_floor_turb2nd_gradlim_vs_baseline_coarse_wings/force_history.png" width="820"></p>

`baseline_coarse_wings` refines the space around both wings and raises their wall layer coverage from 68% to 83% (front) and from 79% to
87% (rear), for 48% more cells. Averages over iterations 801–1000 of both runs:

| | Before | Refined wings | Change in size |
|---|---|---|---|
| C<sub>L</sub>, front wing | −0.555 | −0.580 | +5% |
| C<sub>L</sub>, rear wing | −0.411 | −0.443 | +8% |
| C<sub>L</sub>, body and floor | −0.565 | −0.535 | −5% |
| **C<sub>L</sub>, total** | −1.363 | −1.395 | +2% |
| C<sub>D</sub>, total | 0.857 | 0.875 | +2% |

Both wings gained, but the body and floor lost about half of it. The total gain is about the size of the fluctuations within each run.

The solver still corrected negative k in about 80% of iterations. In the saved fields at iterations 500 and 1500, only two cells out of 3.55 million
had just been corrected each time. One of them, beside the outer front wing, was the same both times. This check leaves out the 2% of cells on
processor boundaries.

### Open question: what limits the downforce?

All the runs since the slots were refined are about 43% short of AirShaper's downforce, at both the front and rear axles. Refining the slots, floor and wings separately,
and changing the numerical schemes, has not closed the gap. The main remaining suspect is overall resolution, including the wheel wakes and the
flow along the sidepods. The near-wall treatment and the turbulence model are not ruled out.

**Geometry and setup check.** The prepared car matches AirShaper's published size (5.35 × 2.02 × 1.08 m) and frontal area (1.70 m²). The solved mesh
follows the front wing, rear wing and strakes closely; the parts it leaves out are buried inside the body. AirShaper used the same
turbulence model (k-omega SST), speed, moving ground and rotating wheels. The clear differences are its mesh (72.7M cells for the
full car) and its run length: it detected convergence after 3,078 iterations and averaged the next 2,227.

The next step is the medium mesh, `baseline_medium_wings`, which shrinks every cell by a factor of 1.5.

### Force histories

<p align="center"><img src="postprocessing/figures/baseline_coarse_vs_baseline_coarse_slots_vs_baseline_coarse_floor/force_history.png" width="820"></p>

Every run starts from an idealised, fully attached flow, so downforce starts too high and falls before settling. That took about 400
iterations in the first two runs and about 800 in the floor run. Thin lines are raw values and thick lines are 100-iteration averages.

## Planned grid study

Cells shrink by the same factor each time, and every mesh uses the same refinement zones and settings.

| Mesh | Base cell | Refinement factor |
|---|---|---|
| Coarse | 1.000 m | – |
| Medium | 0.667 m | 1.5 |
| Fine | 0.444 m | 1.5 |

The coarse mesh of the study is `baseline_coarse_wings` (3.55 million cells). The medium mesh, `baseline_medium_wings`, reached 7.59 million cells before
its wall layers were added, so we expect about 10 million in total. The solver needs about 1.4 GB per million cells, which is more than the laptop has, so
medium will run on a 32 GB PC: see [RUNNING.md](RUNNING.md).

At the same growth rate, the fine mesh would have about 26 million cells and need about 37 GB. That is too big for that PC, so the fine cell size or the
refined regions will be settled once the medium mesh is done. `Allmesh` still uses a 0.5 m base cell for `fine`.

`postprocessing/grid_study.py` calculates the GCI following Celik et al. (2008).

## Repository layout

```
f1-aerodynamics/
├── geometry/
│   ├── Voyager-AirShaper-F1-Aero-Update2.*   the published model (never modified)
│   ├── prepared/                             named STLs in metres: full/ and half/, plus manifest and report
│   ├── design/car_design.blend               editable car for design changes
│   └── variants/                             exported designs; body_control is the unedited control
├── RUNNING.md                                step-by-step guide for running a case on another computer
├── scripts/                                  geometry preparation, design export, slot finder, force summary
├── cases/
│   ├── baseline/                             main case, currently holding a 5.43M-cell fine mesh (not solved)
│   ├── baseline_coarse/                      first coarse run, slots sealed (kept for comparison)
│   ├── baseline_coarse_slots/                coarse with refined wing slots
│   ├── baseline_coarse_floor/                adds floor, floor edge and tyre wake refinement
│   ├── baseline_coarse_floor_turb2nd/        floor mesh, second-order turbulence convection
│   ├── baseline_coarse_floor_turb2nd_gradlim/  as above, with a looser velocity gradient limiter
│   ├── baseline_coarse_floor_SA/             as above, with the Spalart-Allmaras turbulence model
│   ├── baseline_coarse_wings/                3.55M cells: finer cells and more wall layers on both wings
│   └── baseline_medium_wings/                the same settings with every cell 1.5 times smaller
└── postprocessing/                           monitoring and report figures (see its README)
    └── figures/                              PDF and PNG output, by case
```

The car geometry (`.stl` and `.blend`), meshes, solver results and logs are not tracked by git. Download the Update 2 model from
AirShaper into `geometry/`; the scripts rebuild the rest, except your own edits to the design file. `geometry/prepared/half.sha256` checks that a copied
set of prepared parts is identical to ours.

## How to run it

**Setting up a new computer, or running the medium mesh?** Follow the step-by-step guide in [RUNNING.md](RUNNING.md).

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
