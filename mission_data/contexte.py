"""Contexte d'une partie : le fichier client, son cadrage et les objets de référence.

Les missions comparent le travail du joueur à des calculs faits ici, sur les
mêmes données et avec les mêmes graines. Les objets coûteux sont calculés à la
demande puis gardés en mémoire.
"""
from __future__ import annotations

from functools import cached_property
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.model_selection import KFold, StratifiedKFold, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn import metrics as M

from . import donnees as D

GRAINE = 42
NOM_FICHIER_CLIENT = "dossier_client.csv"


class CibleRefusee(ValueError):
    """La colonne choisie ne peut pas servir de cible ; `raison` est une phrase du jeu (M-ER-08), jamais le texte
    d'une exception."""

    def __init__(self, raison: str):
        super().__init__(raison)
        self.raison = raison


class Contexte:
    def __init__(self, source: Path, cible: str, dossier: Path, graine: int = GRAINE):
        self.source = Path(source)
        self.dossier = Path(dossier)
        self.cache: dict = {}  # résultats coûteux partagés par les missions (recherche de variables…)
        self.graine = graine
        df, self.fmt = D.lire_csv(self.source)
        self.lignes_source = len(df)
        if len(df) > D.MAX_LIGNES:
            df = df.sample(D.MAX_LIGNES, random_state=graine).sort_index().reset_index(drop=True)
        self.base = df
        self.profil = D.profiler(df)
        if cible not in df.columns:
            raise CibleRefusee("elle n'existe pas dans le fichier")
        self.tache = D.construire_tache(df, cible)
        self.annexe = D.tache_annexe(df, self.profil, self.tache)
        self.pieges = D.pieges(df, self.profil, self.tache)
        self.exclues = [p["colonne"] for p in self.pieges]
        self.num, self.cat = D.colonnes_modele(self.profil, self.tache, self.exclues)
        if not self.num and not self.cat:
            raise CibleRefusee("aucune autre colonne ne permet de la prédire")
        sale, self.salissures = D.salir(df, self.profil, self.tache, graine, decimal_fichier=self.fmt.decimal)
        self.dossier.mkdir(parents=True, exist_ok=True)
        self.chemin_client = self.dossier / NOM_FICHIER_CLIENT
        sale.to_csv(self.chemin_client, sep=self.fmt.separateur, decimal=self.fmt.decimal,
                    encoding=self.fmt.encodage, errors="replace", index=False)
        # référence : exactement ce que le joueur obtient en lisant le fichier correctement
        self.brut = pd.read_csv(self.chemin_client, sep=self.fmt.separateur, decimal=self.fmt.decimal,
                                encoding=self.fmt.encodage)
        self.propre = D.nettoyer_reference(self.brut, self.salissures, self.tache)

    # -- description -------------------------------------------------------
    @property
    def cible(self) -> str:
        return self.tache.cible

    @property
    def regression(self) -> bool:
        return self.tache.type == "regression"

    @property
    def colonnes(self) -> list[str]:
        return self.num + self.cat

    def code_lecture(self, chemin: str = "CHEMIN") -> str:
        opts = self.fmt.options_read_csv()
        return f"pd.read_csv({chemin}{', ' + opts if opts else ''})"

    # -- tâches ------------------------------------------------------------
    def cible_y(self, df: pd.DataFrame, tache: D.Tache | None = None) -> pd.Series:
        t = tache or self.tache
        if t.binaire:
            return (df[t.cible] == t.positive).astype(int)
        return df[t.cible]

    def code_y(self, nom_df: str = "df", tache: D.Tache | None = None) -> str:
        t = tache or self.tache
        if t.binaire:
            return f"({nom_df}[{t.cible!r}] == {t.positive!r}).astype(int)"
        return f"{nom_df}[{t.cible!r}]"

    def metrique(self, tache: D.Tache | None = None) -> dict:
        """Métrique principale : nom affiché, clé, scoring scikit-learn, sens."""
        t = tache or self.tache
        if t.type == "regression":
            return {"nom": "MAE", "cle": "mae", "scoring": "neg_mean_absolute_error", "plus_petit": True}
        if t.binaire:
            return {"nom": "F1", "cle": "f1", "scoring": "f1", "plus_petit": False}
        return {"nom": "F1 macro", "cle": "f1_macro", "scoring": "f1_macro", "plus_petit": False}

    def mesures(self, y_vrai, y_pred, tache: D.Tache | None = None) -> dict:
        t = tache or self.tache
        if t.type == "regression":
            return {
                "mae": float(M.mean_absolute_error(y_vrai, y_pred)),
                "rmse": float(np.sqrt(M.mean_squared_error(y_vrai, y_pred))),
                "r2": float(M.r2_score(y_vrai, y_pred)),
            }
        moy = "binary" if t.binaire else "macro"
        cle = "f1" if t.binaire else "f1_macro"
        return {
            "exactitude": float(M.accuracy_score(y_vrai, y_pred)),
            cle: float(M.f1_score(y_vrai, y_pred, average=moy, zero_division=0)),
        }

    def plis(self, tache: D.Tache | None = None):
        t = tache or self.tache
        if t.type == "regression":
            return KFold(5, shuffle=True, random_state=GRAINE)
        return StratifiedKFold(5, shuffle=True, random_state=GRAINE)

    def code_plis(self, tache: D.Tache | None = None) -> str:
        t = tache or self.tache
        nom = "KFold" if t.type == "regression" else "StratifiedKFold"
        return f"{nom}(n_splits=5, shuffle=True, random_state=42)"

    def modele_lineaire(self, tache: D.Tache | None = None):
        t = tache or self.tache
        return LinearRegression() if t.type == "regression" else LogisticRegression(max_iter=2000)

    def code_modele_lineaire(self, tache: D.Tache | None = None) -> str:
        t = tache or self.tache
        return "LinearRegression()" if t.type == "regression" else "LogisticRegression(max_iter=2000)"

    # -- références : tâche principale --------------------------------------
    @cached_property
    def X(self) -> pd.DataFrame:
        return self.propre[self.colonnes]

    @cached_property
    def y(self) -> pd.Series:
        return self.cible_y(self.propre)

    @cached_property
    def decoupage(self) -> tuple:
        strat = None if self.regression else self.y
        return train_test_split(self.X, self.y, test_size=0.2, random_state=GRAINE, stratify=strat)

    def preparation(self, drop: str | None = None, num: list | None = None, cat: list | None = None) -> ColumnTransformer:
        num = self.num if num is None else num
        cat = self.cat if cat is None else cat
        blocs = []
        if num:
            blocs.append(("num", Pipeline([("imputer", SimpleImputer(strategy="median")),
                                           ("echelle", StandardScaler())]), num))
        if cat:
            blocs.append(("cat", Pipeline([("imputer", SimpleImputer(strategy="most_frequent")),
                                           ("onehot", OneHotEncoder(handle_unknown="ignore", drop=drop,
                                                                    sparse_output=False))]), cat))
        return ColumnTransformer(blocs, verbose_feature_names_out=False)

    def pipeline_reference(self, modele=None, tache: D.Tache | None = None) -> Pipeline:
        t = tache or self.tache
        if t is self.tache:
            prep = self.preparation()
        else:
            prep = self.preparation(num=self.num_annexe, cat=self.cat_annexe)
        return Pipeline([("prep", prep), ("modele", modele if modele is not None else self.modele_lineaire(t))])

    @cached_property
    def prepare(self) -> dict:
        """Données préparées (imputation, one-hot drop='first', standardisation) apprises sur le train."""
        X_train, X_test, y_train, y_test = self.decoupage
        prep = self.preparation(drop="first")
        prep.set_output(transform="pandas")
        Xtr = prep.fit_transform(X_train)
        Xte = prep.transform(X_test)
        return {"prep": prep, "X_train_prep": Xtr, "X_test_prep": Xte, "noms": list(Xtr.columns)}

    @cached_property
    def baseline(self) -> dict:
        X_train, X_test, y_train, y_test = self.decoupage
        p = self.prepare
        modele = self.modele_lineaire().fit(p["X_train_prep"], y_train)
        pred_test = modele.predict(p["X_test_prep"])
        pred_train = modele.predict(p["X_train_prep"])
        return {
            "modele": modele,
            "pred_test": pd.Series(pred_test, index=X_test.index),
            "test": self.mesures(y_test, pred_test),
            "train": self.mesures(y_train, pred_train),
        }

    # -- références : tâche annexe -----------------------------------------
    @cached_property
    def propre_annexe(self) -> pd.DataFrame | None:
        if self.annexe is None:
            return None
        df = D.ajouter_cible_annexe(self.propre, self.annexe)
        return df.dropna(subset=[self.annexe.cible]).reset_index(drop=True)

    @cached_property
    def colonnes_annexe(self) -> tuple[list[str], list[str]]:
        if self.annexe is None:
            return [], []
        # mêmes variables que la tâche principale, sans la colonne d'où vient la cible annexe
        exclues = {self.annexe.cible, self.annexe.derivee_de}
        return [c for c in self.num if c not in exclues], [c for c in self.cat if c not in exclues]

    @property
    def num_annexe(self) -> list[str]:
        return self.colonnes_annexe[0]

    @property
    def cat_annexe(self) -> list[str]:
        return self.colonnes_annexe[1]

    @cached_property
    def decoupage_annexe(self) -> tuple | None:
        if self.annexe is None:
            return None
        df = self.propre_annexe
        X = df[self.num_annexe + self.cat_annexe]
        y = self.cible_y(df, self.annexe)
        strat = y if self.annexe.type == "classification" else None
        return train_test_split(X, y, test_size=0.2, random_state=GRAINE, stratify=strat)

    # -- utilitaires pour les énoncés --------------------------------------
    def colonne_la_plus_liee(self) -> str | None:
        """Variable numérique la plus liée à la cible (corrélation, ou écart de moyennes entre classes)."""
        return self.liens_numeriques().idxmax() if self.num else None

    def liens_numeriques(self) -> pd.Series:
        df = self.propre
        if self.regression:
            return df[self.num].corrwith(df[self.cible]).abs().dropna().sort_values(ascending=False)
        scores = {}
        y = self.cible_y(df)
        for c in self.num:
            moyennes = df.groupby(y)[c].mean()
            ecart = df[c].std()
            if ecart and ecart > 0:
                scores[c] = float((moyennes.max() - moyennes.min()) / ecart)
        return pd.Series(scores).sort_values(ascending=False)

    def format_nombre(self, v: float, decimales: int = 2) -> str:
        if abs(v) >= 1000:
            return f"{v:,.0f}".replace(",", " ")
        return f"{v:.{decimales}f}".replace(".", ",")
