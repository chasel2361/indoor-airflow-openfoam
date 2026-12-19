"""Compare saved velocity fields on the original 01-empty-room blockMesh."""
from pathlib import Path
from math import sqrt
import re
from array import array

case = Path(__file__).resolve().parents[1] / "cases/01-empty-room"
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
    faces = body.split("(", 1)[1].split(")", 1)[0].split()
    if len(faces) != 64:
        raise ValueError(f"Unexpected face count for {patch}")
    return sum(map(float, faces)) * 3600


residuals = {}
for log in sorted(case.glob("log.foamRun*")):
    for step in re.split(r"^Time = ", log.read_text(), flags=re.M)[1:]:
        iteration = int(step.split("s", 1)[0])
        residuals[iteration] = dict(re.findall(r"Solving for (\w+), Initial residual = ([^,]+)", step))

print("iter   jet_Ux  room_Ux  deltaU%  inlet_m3/h outlet_m3/h   p_initial  Ux_initial")
previous = None
for folder in sorted((p for p in case.iterdir() if p.name.isdigit() and int(p.name)), key=lambda p: int(p.name)):
    current = velocity(folder / "U")
    flux = (folder / "phi").read_text()
    diff = change(previous, current) if previous is not None else float("nan")
    row = residuals.get(int(folder.name), {})
    print(f"{folder.name:>4} {current[3*jet]:8.4f} {current[3*room]:8.4f} {diff:8.2f}"
          f" {-flow(flux, 'supply'):11.3f} {flow(flux, 'returnAir'):11.3f}"
          f" {row.get('p', '-'):>12} {row.get('Ux', '-'):>12}")
    previous = current
