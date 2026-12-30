// Garuda: integrated pressure + viscous force on named wall patches, every iteration.
{
    const volSymmTensorField devSigma(turbulence->devSigma());
    const scalar rhoInf = 1.204;
    OStringStream line;
    line << runTime.timeName();
    forAll(forcePatchNames, k)
    {
        const label pI = mesh.boundaryMesh().findPatchID(forcePatchNames[k]);
        vector Fp(Zero), Fv(Zero);
        if (pI >= 0)
        {
            const vectorField& Sf = mesh.Sf().boundaryField()[pI];
            Fp = rhoInf*gSum(Sf*p.boundaryField()[pI]);
            Fv = rhoInf*gSum(Sf & devSigma.boundaryField()[pI]);
        }
        line << ' ' << forcePatchNames[k] << ' ' << Fp.x() << ' ' << Fv.x() << ' ' << Fp.z() + Fv.z();
    }
    if (Pstream::master()) { forceFile() << line.str().c_str() << endl; }
}
