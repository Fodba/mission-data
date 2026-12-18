"""Fabrique les CSV de test (tests/jeux/) et les exemples livrés (exemples/).

Usage : python outils/fabriquer_jeux_test.py
"""
from pathlib import Path
import shutil

import numpy as np
import pandas as pd
from sklearn import datasets

RACINE = Path(__file__).resolve().parent.parent
ML = Path.home() / "Documents" / "DevIA" / "ML"
JEUX = RACINE / "tests" / "jeux"
EXEMPLES = RACINE / "exemples"


def main() -> None:
    JEUX.mkdir(parents=True, exist_ok=True)
    EXEMPLES.mkdir(exist_ok=True)
    for nom_source, nom in [("insurance.csv", "assurance.csv"), ("Titanic-Dataset.csv", "titanic.csv")]:
        source = ML / nom_source
        shutil.copy(source, JEUX / nom)
        shutil.copy(source, EXEMPLES / nom)

    d = datasets.load_diabetes(as_frame=True, scaled=False).frame.rename(columns={"target": "progression"})
    d.to_csv(JEUX / "diabete.csv", index=False)

    w = datasets.load_wine(as_frame=True).frame
    w["target"] = w["target"].map({0: "cepage_a", 1: "cepage_b", 2: "cepage_c"})
    w.rename(columns={"target": "cepage"}).to_csv(JEUX / "vins.csv", index=False)

    b = datasets.load_breast_cancer(as_frame=True).frame.iloc[:, list(range(8)) + [30]]
    b.columns = [c.replace(" ", "_") for c in b.columns]
    b.to_csv(JEUX / "tumeurs.csv", index=False)

    # Fichier « à la française » : point-virgule, virgule décimale, cp1252, pièges
    rng = np.random.default_rng(7)
    n = 400
    surface = rng.normal(70, 25, n).clip(15, 250).round(1)
    pieces = (surface / 22 + rng.normal(0, 0.7, n)).round().clip(1, 9).astype(int)
    ville = rng.choice(["Lyon", "Saint-Étienne", "Grenoble", "Annecy"], n, p=[0.4, 0.25, 0.2, 0.15])
    etat = rng.choice(["à rénover", "correct", "très bon"], n)
    bonus = pd.Series(ville).map({"Lyon": 1.35, "Saint-Étienne": 0.6, "Grenoble": 0.95, "Annecy": 1.5}).to_numpy()
    prix = (surface * 3200 * bonus * pd.Series(etat).map({"à rénover": 0.8, "correct": 1, "très bon": 1.15}).to_numpy()
            + rng.normal(0, 20000, n)).round(-2)
    f = pd.DataFrame({
        "ref_annonce": np.arange(1001, 1001 + n),
        "date_mise_en_vente": pd.date_range("2025-01-01", periods=n, freq="D").strftime("%Y-%m-%d"),
        "surface_m2": surface,
        "nb_pieces": pieces,
        "ville": ville,
        "etat": etat,
        "pays": "France",
        "prix_eur": prix,
    })
    f.to_csv(JEUX / "logements_fr.csv", sep=";", decimal=",", index=False, encoding="cp1252")
    print("Jeux écrits dans", JEUX)


if __name__ == "__main__":
    main()
