"""Cheminformatics: standardisation, identity, properties, search. Needs RDKit."""
import pytest

pytest.importorskip("rdkit")

from ridgehub.chem import (StructureError, properties, similarity_search,  # noqa: E402
                           standardize, substructure_search)

ASPIRIN = "CC(=O)Oc1ccccc1C(=O)O"


def test_salt_and_charge_give_the_same_parent():
    free = standardize("c1ccccc1C(=O)O")
    salt = standardize("c1ccccc1C(=O)[O-].[Na+]")
    assert free.inchikey == salt.inchikey
    assert salt.removed_fragments            # the sodium is recorded, not silently dropped


def test_same_molecule_written_differently_is_one_structure():
    assert standardize(ASPIRIN).inchikey == standardize("O=C(O)c1ccccc1OC(C)=O").inchikey


def test_invalid_smiles_raises():
    with pytest.raises(StructureError):
        standardize("Cc1ccc(")


def test_properties_and_ro5():
    p = properties(standardize(ASPIRIN).mol)
    assert 179 < p["mw"] < 181 and p["hbd"] == 1 and p["ro5_violations"] == 0


def test_similarity_and_substructure():
    lib = {"A": "Cc1ccc(cc1)C(=O)Nc1ccccc1", "B": "CCc1ccc(cc1)C(=O)Nc1ccccc1", "C": "OCCO"}
    hits = dict(similarity_search("Cc1ccc(cc1)C(=O)Nc1ccccc1", lib, threshold=0.4))
    assert hits["A"] >= 0.99 and "B" in hits and "C" not in hits
    assert set(substructure_search("c1ccccc1C(=O)N", lib)) == {"A", "B"}


def test_bad_smarts_raises():
    with pytest.raises(StructureError):
        substructure_search("c1cc[", {"A": ASPIRIN})
