# Independent CFD check (OpenFOAM-10, Spalart-Allmaras)

A second CFD method, kept separate from the Daedalus pipeline on purpose, so that a drag number is never backed by one setup alone. Daedalus runs k-omega SST with prism layers; this runs Spalart-Allmaras with a Spalding wall function and no layers, a different domain and different mesh levels. When the two agree, the result is more believable; when they disagree, we look for the reason before we trust either.

**Physics:** 20 m/s, air ρ = 1.204 kg/m³, ν = 1.5e-5 m²/s, moving ground, rotating wheels (ω = U/r), half car with a symmetry plane at y = 0, wheels pressed 0.4 mm into the track. Steady SIMPLE (consistent), about 1.4 million cells on the half car.

**Solver:** `garudaFoam` is OpenFOAM-10's `simpleFoam` with one addition (`forces.H`): every iteration it integrates pressure and viscous force on the `body`, `wheelsF` and `wheelsR` patches and writes them to `garudaForces.dat`. That removes the need for the function-object libraries.

## Steps

1. Export the surfaces from a Garuda assembly STEP with the FreeCAD Python:
   `fcpy export_surfaces.py cad/Garuda_NF26_v2_assembly.step v2`
2. Add the frontal area: `python3 frontal_area.py cases/v2`
3. Mesh, solve and summarise: `FOAM_ENV=/path/to/OpenFOAM-10/etc/bashrc python3 run_case.py cases/v2 450`

`run_case.py` runs `blockMesh`, `snappyHexMesh`, `splitMeshRegions -largestOnly` (drops stray single cells trapped between touching parts, which otherwise crash the pressure solver) and `garudaFoam`, then writes `result.json` with drag split into pressure and viscous, per part, lift, Cd, CdA and the frontal area.

**Averaging:** iterations 301–450. For v2 this is within 0.2% of an 800-iteration run (0.3993 N vs 0.4001 N).

`garuda_v3_variants.py` builds the 2026-12-30 design candidates from v2 (narrower wheels, front-wheel deflectors, sidepods) so every number in `docs/proven-changes/` can be rebuilt from the original CAD.
