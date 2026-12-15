"""Cheminformatics helpers on top of RDKit: standardisation, identity, properties, similarity."""
from __future__ import annotations

from dataclasses import dataclass

from rdkit import Chem, DataStructs
from rdkit.Chem import Crippen, Descriptors, Lipinski, rdMolDescriptors
from rdkit.Chem.MolStandardize import rdMolStandardize
from rdkit.Chem import rdFingerprintGenerator

_MORGAN = rdFingerprintGenerator.GetMorganGenerator(radius=2, fpSize=2048)


class StructureError(ValueError):
    pass


@dataclass
class Standardized:
    smiles: str          # canonical parent SMILES (salts removed, neutralised)
    inchikey: str
    mol: Chem.Mol
    removed_fragments: list[str]


def standardize(smiles: str) -> Standardized:
    """Cleanup -> keep largest organic fragment (strip salts/solvents) -> neutralise -> canonical tautomer."""
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        raise StructureError(f"cannot parse SMILES: {smiles!r}")
    frags = [Chem.MolToSmiles(f) for f in Chem.GetMolFrags(mol, asMols=True)]
    mol = rdMolStandardize.Cleanup(mol)
    kept = rdMolStandardize.LargestFragmentChooser(preferOrganic=True).choose(mol)
    kept_smiles = Chem.MolToSmiles(kept)
    removed = [f for f in frags if f != kept_smiles]
    mol = rdMolStandardize.Uncharger().uncharge(kept)
    mol = rdMolStandardize.TautomerEnumerator().Canonicalize(mol)
    return Standardized(Chem.MolToSmiles(mol), Chem.MolToInchiKey(mol), mol, removed)


def properties(mol: Chem.Mol) -> dict:
    p = {
        "mw": round(Descriptors.MolWt(mol), 2),
        "clogp": round(Crippen.MolLogP(mol), 2),
        "tpsa": round(rdMolDescriptors.CalcTPSA(mol), 1),
        "hbd": Lipinski.NumHDonors(mol),
        "hba": Lipinski.NumHAcceptors(mol),
        "rotb": Lipinski.NumRotatableBonds(mol),
        "heavy_atoms": mol.GetNumHeavyAtoms(),
    }
    p["ro5_violations"] = sum([p["mw"] > 500, p["clogp"] > 5, p["hbd"] > 5, p["hba"] > 10])
    return p


def fingerprint(mol: Chem.Mol):
    return _MORGAN.GetFingerprint(mol)


def similarity_search(query_smiles: str, library: dict[str, str], threshold: float = 0.4) -> list[tuple[str, float]]:
    """Tanimoto similarity (Morgan r=2) of a query against {compound_id: smiles}."""
    q = fingerprint(standardize(query_smiles).mol)
    ids = list(library)
    fps = [fingerprint(Chem.MolFromSmiles(library[i])) for i in ids]
    sims = DataStructs.BulkTanimotoSimilarity(q, fps)
    hits = [(i, round(s, 3)) for i, s in zip(ids, sims) if s >= threshold]
    return sorted(hits, key=lambda x: -x[1])


def substructure_search(smarts: str, library: dict[str, str]) -> list[str]:
    patt = Chem.MolFromSmarts(smarts)
    if patt is None:
        raise StructureError(f"invalid SMARTS: {smarts!r}")
    return [cid for cid, smi in library.items() if Chem.MolFromSmiles(smi).HasSubstructMatch(patt)]


def svg(smiles: str, size: int = 160) -> str:
    from rdkit.Chem.Draw import rdMolDraw2D
    d = rdMolDraw2D.MolDraw2DSVG(size, size)
    d.DrawMolecule(Chem.MolFromSmiles(smiles))
    d.FinishDrawing()
    return d.GetDrawingText().split("?>", 1)[-1]
