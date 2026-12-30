"""Independent CFD check, OpenFOAM-10 version of indep_cfd.py (same physics and mesh settings).

Spalart-Allmaras + Spalding wall function, moving ground, rotating wheels, half car with y = 0 symmetry.
Forces are integrated every iteration by garudaFoam (simpleFoam + pressure/viscous force log).
Usage: python3 run_case.py <case_dir> [iterations]
"""
import json, os, subprocess, sys

U_INF = 20.0
R_WHEEL = 0.01415
ITERS = int(sys.argv[2]) if len(sys.argv) > 2 else 1300

HDR = "FoamFile {{ version 2.0; format ascii; class {cls}; object {obj}; }}\n"


def w(case, path, cls, obj, body):
    p = f"{case}/{path}"
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w").write(HDR.format(cls=cls, obj=obj) + body)


def write_case(case):
    g = {k: v for k, v in json.load(open(f"{case}/geom.json")).items() if isinstance(v, list)}
    x0 = min(v[0] for v in g.values()); x1 = max(v[1] for v in g.values())
    zt = max(v[5] for v in g.values())
    L = x1 - x0
    X0, X1, Y1, Z1 = x0 - 1.5 * L, x1 + 4 * L, 0.25, 0.25
    base = 0.02
    nx, ny, nz = round((X1 - X0) / base), round(Y1 / base), round(Z1 / base)
    w(case, "system/blockMeshDict", "dictionary", "blockMeshDict", f"""
convertToMeters 1;
vertices ( ({X0} 0 0) ({X1} 0 0) ({X1} {Y1} 0) ({X0} {Y1} 0) ({X0} 0 {Z1}) ({X1} 0 {Z1}) ({X1} {Y1} {Z1}) ({X0} {Y1} {Z1}) );
blocks ( hex (0 1 2 3 4 5 6 7) ({nx} {ny} {nz}) simpleGrading (1 1 1) );
boundary (
 inlet {{ type patch; faces ((0 4 7 3)); }}
 outlet {{ type patch; faces ((1 2 6 5)); }}
 ground {{ type wall; faces ((0 3 2 1)); }}
 top {{ type symmetryPlane; faces ((4 5 6 7)); }}
 side {{ type symmetryPlane; faces ((3 7 6 2)); }}
 sym {{ type symmetryPlane; faces ((0 1 5 4)); }}
);
""")
    cx = (x0 + x1) / 2
    w(case, "system/snappyHexMeshDict", "dictionary", "snappyHexMeshDict", f"""
castellatedMesh true; snap true; addLayers false;
geometry {{
 body {{ type triSurfaceMesh; file "body.stl"; }}
 wheelsF {{ type triSurfaceMesh; file "wheelsF.stl"; }}
 wheelsR {{ type triSurfaceMesh; file "wheelsR.stl"; }}
 near {{ type searchableBox; min ({x0 - 0.03} 0 0); max ({x1 + 0.06} {0.07} {zt + 0.03}); }}
 wake {{ type searchableBox; min ({x0 - 0.06} 0 0); max ({x1 + 0.35} {0.10} {zt + 0.06}); }}
}};
castellatedMeshControls {{
 maxLocalCells 3000000; maxGlobalCells 6000000; minRefinementCells 10; maxLoadUnbalance 0.10;
 nCellsBetweenLevels 3; resolveFeatureAngle 30; allowFreeStandingZoneFaces true;
 features ();
 refinementSurfaces {{ body {{ level (5 6); }} wheelsF {{ level (5 5); }} wheelsR {{ level (5 5); }} }}
 refinementRegions {{ near {{ mode inside; levels ((1e15 4)); }} wake {{ mode inside; levels ((1e15 3)); }} }}
 locationInMesh ({X1 - 0.05:.5f} {Y1 - 0.0371:.5f} {Z1 - 0.0413:.5f});
}};
snapControls {{ nSmoothPatch 3; tolerance 2.0; nSolveIter 50; nRelaxIter 5; nFeatureSnapIter 10;
 implicitFeatureSnap true; explicitFeatureSnap false; multiRegionFeatureSnap false; }};
addLayersControls {{ relativeSizes true; layers {{}}; expansionRatio 1.2; finalLayerThickness 0.5; minThickness 0.1;
 nGrow 0; featureAngle 60; nRelaxIter 3; nSmoothSurfaceNormals 1; nSmoothNormals 3; nSmoothThickness 10;
 maxFaceThicknessRatio 0.5; maxThicknessToMedialRatio 0.3; minMedialAxisAngle 90; nBufferCellsNoExtrude 0; nLayerIter 50; }};
meshQualityControls {{ #includeEtc "caseDicts/mesh/generation/meshQualityDict" }};
mergeTolerance 1e-6;
""")
    w(case, "system/controlDict", "dictionary", "controlDict", f"""
application garudaFoam; startFrom latestTime; stopAt endTime; endTime {ITERS}; deltaT 1;
writeControl timeStep; writeInterval {ITERS}; purgeWrite 1; writeFormat binary; writePrecision 8;
runTimeModifiable true;
""")
    w(case, "system/fvSchemes", "dictionary", "fvSchemes", """
ddtSchemes { default steadyState; }
gradSchemes { default Gauss linear; grad(U) cellLimited Gauss linear 1; grad(nuTilda) cellLimited Gauss linear 1; }
divSchemes { default none; div(phi,U) bounded Gauss linearUpwindV grad(U); div(phi,nuTilda) bounded Gauss upwind;
  div((nuEff*dev2(T(grad(U))))) Gauss linear; }
laplacianSchemes { default Gauss linear limited corrected 0.33; }
interpolationSchemes { default linear; }
snGradSchemes { default limited corrected 0.33; }
wallDist { method meshWave; }
""")
    w(case, "system/fvSolution", "dictionary", "fvSolution", """
solvers {
 p { solver GAMG; smoother GaussSeidel; tolerance 1e-7; relTol 0.05; }
 "(U|nuTilda)" { solver smoothSolver; smoother GaussSeidel; tolerance 1e-8; relTol 0.1; nSweeps 1; }
}
SIMPLE { nNonOrthogonalCorrectors 1; consistent yes; }
relaxationFactors { equations { U 0.8; nuTilda 0.7; } fields { p 0.9; } }
""")
    w(case, "system/decomposeParDict", "dictionary", "decomposeParDict", "numberOfSubdomains 2; method scotch;\n")
    w(case, "constant/physicalProperties", "dictionary", "physicalProperties", "viscosityModel constant; nu [0 2 -1 0 0 0 0] 1.5e-05;\n")
    w(case, "constant/momentumTransport", "dictionary", "momentumTransport",
      "simulationType RAS; RAS { model SpalartAllmaras; turbulence on; printCoeffs on; }\n")
    om = -U_INF / R_WHEEL
    fx, rx = g["wheelsF"][0] / 2 + g["wheelsF"][1] / 2, g["wheelsR"][0] / 2 + g["wheelsR"][1] / 2
    zc = (g["wheelsF"][4] + g["wheelsF"][5]) / 2
    walls = f"""
 body {{ type noSlip; }}
 wheelsF {{ type rotatingWallVelocity; origin ({fx} 0 {zc}); axis (0 1 0); omega {om}; }}
 wheelsR {{ type rotatingWallVelocity; origin ({rx} 0 {zc}); axis (0 1 0); omega {om}; }}"""
    w(case, "0/U", "volVectorField", "U", f"""dimensions [0 1 -1 0 0 0 0]; internalField uniform ({U_INF} 0 0);
boundaryField {{ inlet {{ type fixedValue; value uniform ({U_INF} 0 0); }} outlet {{ type inletOutlet; inletValue uniform (0 0 0); value uniform ({U_INF} 0 0); }}
 ground {{ type movingWallVelocity; value uniform ({U_INF} 0 0); }} {walls}
 "(top|side|sym)" {{ type symmetryPlane; }} }}
""".replace("movingWallVelocity; value", "fixedValue; value"))
    w(case, "0/p", "volScalarField", "p", """dimensions [0 2 -2 0 0 0 0]; internalField uniform 0;
boundaryField { inlet { type zeroGradient; } outlet { type fixedValue; value uniform 0; } "(ground|body|wheelsF|wheelsR)" { type zeroGradient; }
 "(top|side|sym)" { type symmetryPlane; } }
""")
    nut_in = 4.5e-5
    w(case, "0/nuTilda", "volScalarField", "nuTilda", f"""dimensions [0 2 -1 0 0 0 0]; internalField uniform {nut_in};
boundaryField {{ inlet {{ type fixedValue; value uniform {nut_in}; }} outlet {{ type inletOutlet; inletValue uniform {nut_in}; value uniform {nut_in}; }}
 "(ground|body|wheelsF|wheelsR)" {{ type fixedValue; value uniform 0; }} "(top|side|sym)" {{ type symmetryPlane; }} }}
""")
    w(case, "0/nut", "volScalarField", "nut", """dimensions [0 2 -1 0 0 0 0]; internalField uniform 0;
boundaryField { inlet { type calculated; value uniform 0; } outlet { type calculated; value uniform 0; }
 "(ground|body|wheelsF|wheelsR)" { type nutUSpaldingWallFunction; value uniform 0; } "(top|side|sym)" { type symmetryPlane; } }
""")



def run(case):
    env = "source ${FOAM_ENV:-/opt/openfoam10/etc/bashrc} >/dev/null 2>&1; export PATH=$FOAM_USER_APPBIN:$PATH; "
    sh = lambda c: subprocess.run(["bash", "-c", env + f"cd {case} && {c}"])
    sh("blockMesh > log.blockMesh 2>&1")
    sh("snappyHexMesh -overwrite > log.snappy 2>&1")
    sh("splitMeshRegions -largestOnly -overwrite > log.split 2>&1; rm -f 0/cellToRegion constant/cellToRegion")  # drop isolated single cells
    sh("garudaFoam > log.solve 2>&1")
    summarise(case)


def summarise(case, tail=250):
    rows = [l.split() for l in open(f"{case}/garudaForces.dat") if not l.startswith("#")]
    rows = rows[-tail:]
    out = {"iterations": int(float(rows[-1][0])) if rows else 0}
    for k, name in enumerate(("body", "wheelsF", "wheelsR")):
        fp = [float(r[2 + 4 * k]) for r in rows]; fv = [float(r[3 + 4 * k]) for r in rows]; fz = [float(r[4 + 4 * k]) for r in rows]
        out[name] = {"Fx_pressure": 2 * sum(fp) / len(fp), "Fx_viscous": 2 * sum(fv) / len(fv), "Fz": 2 * sum(fz) / len(fz)}
    out["Fx_total"] = sum(out[n]["Fx_pressure"] + out[n]["Fx_viscous"] for n in ("body", "wheelsF", "wheelsR"))
    out["Fx_pressure"] = sum(out[n]["Fx_pressure"] for n in ("body", "wheelsF", "wheelsR"))
    out["Fx_viscous"] = sum(out[n]["Fx_viscous"] for n in ("body", "wheelsF", "wheelsR"))
    out["Fz_total"] = sum(out[n]["Fz"] for n in ("body", "wheelsF", "wheelsR"))
    allfx = [sum(float(r[2 + 4 * k]) + float(r[3 + 4 * k]) for k in range(3)) * 2 for r in rows]
    out["Fx_band_last400"] = [min(allfx), max(allfx)]
    g = json.load(open(f"{case}/geom.json"))
    A = g["frontal_area_m2"]; q = 0.5 * 1.204 * U_INF ** 2
    out["frontal_area_mm2"] = A * 1e6
    out["CdA_m2"] = out["Fx_total"] / q
    out["Cd"] = out["Fx_total"] / (q * A)
    out["Cl"] = out["Fz_total"] / (q * A)
    import re
    cells = re.findall(r"cells:\s+(\d+)", open(f"{case}/log.snappy").read())
    out["cells_half"] = int(cells[-1]) if cells else None
    json.dump(out, open(f"{case}/result.json", "w"), indent=1)
    print(json.dumps(out))


if __name__ == "__main__":
    write_case(sys.argv[1]); run(sys.argv[1])
