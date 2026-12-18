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
    ventes()
    print("Jeux écrits dans", JEUX)


def ventes() -> None:
    """Ventes quotidiennes d'une boutique sur trois ans : tendance, saisons hebdomadaire et annuelle, promotions."""
    rng = np.random.default_rng(12)
    jours = pd.date_range("2023-01-01", "2025-12-31", freq="D")
    n = len(jours)
    t = np.arange(n)
    annuel = np.sin(2 * np.pi * (jours.dayofyear.to_numpy() - 80) / 365.25)
    temperature = (13 + 9 * annuel + rng.normal(0, 3, n)).round(1)
    semaine = pd.Series(jours.dayofweek).map({0: -18, 1: -12, 2: -6, 3: 0, 4: 14, 5: 30, 6: -8}).to_numpy()
    promo = (rng.random(n) < 0.12).astype(int)
    meteo = rng.choice(["soleil", "nuages", "pluie"], n, p=[0.45, 0.35, 0.2])
    effet_meteo = pd.Series(meteo).map({"soleil": 6, "nuages": 0, "pluie": -10}).to_numpy()
    ventes_j = (120 + 0.04 * t + semaine + 1.2 * (temperature - 13) + 35 * promo + effet_meteo
                + rng.normal(0, 9, n)).round(0)
    jours_fr = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
    v = pd.DataFrame({"date": jours.strftime("%Y-%m-%d"),
                      "jour": [jours_fr[d] for d in jours.dayofweek],
                      "temperature": temperature, "meteo": meteo, "promo": promo, "ventes": ventes_j})
    v.to_csv(JEUX / "ventes.csv", index=False)
    shutil.copy(JEUX / "ventes.csv", EXEMPLES / "ventes.csv")


if __name__ == "__main__":
    main()
