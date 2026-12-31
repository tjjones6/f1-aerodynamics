# Running a case on another computer

How to set up a Windows PC from scratch, build the **medium mesh** (`cases/baseline_medium_wings`), run it, and bring the
results back. No Linux experience needed: copy each command as written, and replace anything in `CAPITALS`.

## What you need

| | |
|---|---|
| Memory | **32 GB**. We estimate 13–14 GB to solve about 10 million cells, plus some for the system |
| Processor | 8 physical cores is ideal; fewer works, but takes longer |
| Disk | About 60 GB free, including room for a swap file |
| System | Windows 11, or an up-to-date Windows 10, with administrator access |
| Car geometry | Copied separately: **it is not in this repository** (step 4) |
| Time | About 30 minutes of setup, then expect the mesh to take a few hours and the solver most of a day |

## 1. Install Linux inside Windows

Open **PowerShell as administrator** and run:

```powershell
wsl --install -d Ubuntu-24.04
```

Restart if asked, open **Ubuntu 24.04** from the Start menu, and choose a username and password. If Windows says virtualisation is
off, enable it in the BIOS (Intel VT-x or AMD SVM).

## 2. Give Linux enough memory

By default, Linux gets only half of the PC's memory. In PowerShell:

```powershell
notepad $env:USERPROFILE\.wslconfig
```

Paste this, save and close. It is for a 32 GB PC. If the file already has a `[wsl2]` section, change the values there instead.

```ini
[wsl2]
memory=27GB
swap=24GB
```

Check that Notepad did not save it as `.wslconfig.txt`. Then restart Linux from PowerShell:

```powershell
wsl --shutdown
```

Open Ubuntu again and run `free -g`. The `Mem` total should be about 26.

**All the remaining commands go in the Ubuntu window**, unless a step says otherwise.

## 3. Install the software

```bash
sudo apt update
sudo apt install -y curl git tmux python3-vtk9 python3-scipy python3-venv
curl -s https://dl.openfoam.com/add-debian-repo.sh | sudo bash
sudo apt install -y openfoam2312-default
```

Use this version, 2312 from openfoam.com. Versions from openfoam.org (such as 12 or 13) will not work with these files.

The figure scripts need a newer matplotlib than Ubuntu's:

```bash
python3 -m venv ~/f1-venv
~/f1-venv/bin/pip install numpy matplotlib
```

## 4. Get the project and the car geometry

Clone it inside Ubuntu's own home folder. Windows folders (`/mnt/c/...`) are much slower, and cloning with Windows git can break the scripts.

```bash
cd ~
git clone https://github.com/tjjones6/f1-aerodynamics.git
```

The car geometry is AirShaper's and has no stated licence, so it is not on GitHub. Copy it privately, for example on a USB stick.

**On the original computer**, from the project folder in Ubuntu:

```bash
tar czf /mnt/c/Users/WINDOWS_NAME/Downloads/f1_geometry.tar.gz -C geometry/prepared half
```

Move `f1_geometry.tar.gz` to the new PC's Downloads folder. **On the new PC:**

```bash
cd ~/f1-aerodynamics
tar xzf /mnt/c/Users/WINDOWS_NAME/Downloads/f1_geometry.tar.gz -C geometry/prepared
(cd geometry/prepared/half && sha256sum -c ../half.sha256)
```

All 18 files should say `OK`. This proves that both computers use exactly the same car.

## 5. Set the number of cores

```bash
lscpu | grep -E 'Core|Socket'
```

Multiply cores per socket by sockets. The case is set to 8. If the PC has **fewer than 8** physical cores, change it before
meshing (this example sets 6):

```bash
sed -i 's/^numberOfSubdomains .*/numberOfSubdomains 6;/' cases/baseline_medium_wings/system/decomposeParDict
```

With more than 8 cores, leave it at 8 for the first run: extra cores often help little, because memory speed becomes the limit.

## 6. Build the mesh

Stop the PC from sleeping, in PowerShell: `powercfg /change standby-timeout-ac 0`. Pause Windows updates, and close games and browsers.

`tmux` keeps the job running if you close its window by accident:

```bash
tmux new -s f1
cd ~/f1-aerodynamics/cases/baseline_medium_wings
./Allmesh medium
```

**Always type `medium`.** Without it, the script builds the `fine` mesh.

- **To leave it running:** press `Ctrl+B`, then `D`. To come back: `tmux attach -t f1`.
- **Keep one Ubuntu window open.** Windows can shut Linux down once they are all closed, which stops the job.
- **To check progress** from a second Ubuntu window: `tail -f ~/f1-aerodynamics/cases/baseline_medium_wings/log.snappyHexMesh`
  (`Ctrl+C` stops watching, not the job).

**When it finishes, check the summary it prints:**

| Look for | Good | If not |
|---|---|---|
| `Mesh OK.` | Present | Do not run it; keep the `log.*` files |
| `cells` | About 10 million (our estimate) | At or near 13 million means it hit the cell limit and stopped refining early |
| `non-orthogonality Max` | Below about 75 | The coarse mesh had 73.1. Much higher can make the solver unstable |

## 7. Run the solver

In the same `tmux` window:

```bash
./Allrun
```

It prints nothing until it finishes its 1,500 iterations, then prints the average forces. To see how it is doing, from a second Ubuntu window:

```bash
cd ~/f1-aerodynamics/postprocessing
~/f1-venv/bin/python monitor.py ../cases/baseline_medium_wings
```

This shows the iteration, time left and forces, and draws the figures in `postprocessing/figures/baseline_medium_wings/`. Run
`explorer.exe .` in that folder to open it in Windows. The first 800 iterations are start-up, so ignore the forces until then.

Results are saved every 500 iterations. **If the run is interrupted, run `./Allrun` again** and it continues from the last save. Do not run
`./Allmesh` again.

## 8. Bring the results back

**On the new PC**, for the forces, figures and logs (small):

```bash
cd ~/f1-aerodynamics/cases
tar czf /mnt/c/Users/WINDOWS_NAME/Downloads/medium_results.tar.gz baseline_medium_wings/postProcessing baseline_medium_wings/log.*
```

To look at the flow in ParaView as well, pack the whole case instead (several GB):

```bash
tar czf /mnt/c/Users/WINDOWS_NAME/Downloads/medium_full.tar.gz baseline_medium_wings
```

**On the original computer**, from the project folder:

```bash
tar xzf /mnt/c/Users/WINDOWS_NAME/Downloads/medium_results.tar.gz -C cases
cd postprocessing
python3 plot_forces.py ../cases/baseline_coarse_wings ../cases/baseline_medium_wings
```

Do not commit the results or the geometry. Git already ignores both.

## If something goes wrong

| Problem | What to do |
|---|---|
| `No STL files in ../../geometry/prepared/half` | The geometry is missing: repeat step 4 |
| `No module named vtkmodules` or `scipy` | Repeat the `apt install` line in step 3 |
| `not enough slots available` | More processes than cores: repeat step 5, then the mesh |
| `Killed`, `signal 9`, or everything is extremely slow | Out of memory. Check `free -g`, step 2, and what else is open |
| `This case has solver results, which remeshing would delete` | The script is protecting a finished run. Copy the case folder if you want another mesh |
| `Permission denied` on `./Allmesh` | `chmod +x Allmesh Allrun` |
| `bad interpreter: /bin/bash^M` | It was cloned with Windows git: clone it again inside Ubuntu |
| Anything else | Keep the `log.*` files. The last lines of the newest one usually show the cause |
