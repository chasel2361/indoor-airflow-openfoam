"""Compare saved velocity fields on the original 01-empty-room blockMesh."""
from pathlib import Path
from math import sqrt
import re
import argparse
from array import array

case = Path(__file__).resolve().parents[1] / "cases/01-empty-room"
parser = argparse.ArgumentParser(description=__doc__)
mode = parser.add_mutually_exclusive_group()
mode.add_argument("--second-order", action="store_true", help="warm start")
mode.add_argument("--cold", action="store_true", help="second order from iteration 0")
args = parser.parse_args()
if args.second_order or args.cold:
    case = case / ("linearUpwindCold" if args.cold else "linearUpwind")
    if not any(case.glob("[1-9]*/U")):
        parser.error(f"No saved velocities in {case}")
# blockMesh numbers cells with X fastest, then Y, then Z within each block.
jet = 80 * (60 * 46 + 22 * 4 + 16 + 8) + 59
room = 80 * (22 * 46 + 23 * 16 + 8) + 39
thin_start = 80 * 60 * 46
thin_end = thin_start + 80 * 60 * 4


def velocity(path):
    field = path.read_text().split("internalField", 1)[1].split("\n(\n", 1)[1]
    data = field.split("\n)", 1)[0].replace("(", "").replace(")", "")
    values = array("d", map(float, data.split()))
    if len(values) != 3 * 278400:
        raise ValueError(f"Unexpected mesh or incomplete field: {path}")
    return values


def change(old, new):
    # Cells in the 10 cm supply band have half the volume of the others.
    delta = norm = 0.0
    for i, (a, b) in enumerate(zip(old, new)):
        weight = 0.5 if 3 * thin_start <= i < 3 * thin_end else 1.0
        delta += weight * (b - a) ** 2
        norm += weight * a ** 2
    return 100 * sqrt(delta / norm)


def flow(path, patch):
    body = path.split(patch, 1)[1].split("}", 1)[0]
    uniform = re.search(r"\bvalue\s+uniform\s+([^;]+);", body)
    if uniform:
        # Both openings span 16 x 4 faces on this mesh.
        return float(uniform.group(1)) * 64 * 3600
    faces = body.split("(", 1)[1].split(")", 1)[0].split()
    if len(faces) != 64:
        raise ValueError(f"Unexpected face count for {patch}")
    return sum(map(float, faces)) * 3600


residuals = {}
for log in sorted(case.glob("log.foamRun*")):
    for step in re.split(r"^Time = ", log.read_text(), flags=re.M)[1:]:
        if "Initial residual" not in step:
            continue  # reconstructPar repeats time labels without solving
        iteration = int(step.split("s", 1)[0])
        residuals[iteration] = dict(re.findall(r"Solving for (\w+), Initial residual = ([^,]+)", step))

def jet_section(values):
    """Area centroid of Ux >= 0.6 m/s at X=2.975 m in original block order."""
    ux = iter(values[3 * 59::3 * 80])
    area = y_sum = z_sum = 0.0
    peak = float("-inf")
    for z0, dz, nz in [(0, .05, 46), (2.3, .025, 4), (2.4, .05, 8)]:
        for y0, ny in [(0, 22), (1.1, 16), (1.9, 22)]:
            for k in range(nz):
                for j in range(ny):
                    speed = next(ux)
                    peak = max(peak, speed)
                    if speed >= 0.6:
                        face = .05 * dz
                        area += face
                        y_sum += face * (y0 + .05 * (j + .5))
                        z_sum += face * (z0 + dz * (k + .5))
    if not area:
        return peak, float("nan"), float("nan")
    return peak, y_sum / area, z_sum / area


print("iter   jet_Ux  room_Ux  deltaU%  inlet_m3/h outlet_m3/h   p_initial  Ux_initial   peak_Ux   Yc_m   Zc_m")
previous = None
for folder in sorted((p for p in case.iterdir() if p.name.isdigit() and int(p.name)), key=lambda p: int(p.name)):
    current = velocity(folder / "U")
    peak, yc, zc = jet_section(current)
    flux = (folder / "phi").read_text()
    diff = change(previous, current) if previous is not None else float("nan")
    row = residuals.get(int(folder.name), {})
    print(f"{folder.name:>4} {current[3*jet]:8.4f} {current[3*room]:8.4f} {diff:8.2f}"
          f" {-flow(flux, 'supply'):11.3f} {flow(flux, 'returnAir'):11.3f}"
          f" {row.get('p', '-'):>12} {row.get('Ux', '-'):>12}"
          f" {peak:9.4f} {yc:6.3f} {zc:6.3f}")
    previous = current
