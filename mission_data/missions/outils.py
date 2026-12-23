"""Calculs partagés par les énoncés : quelle variable, quel groupe, quelle statistique."""
from __future__ import annotations

import numpy as np
import pandas as pd

from ..contexte import Contexte


def classe_reference(ctx: Contexte):
    """Classe suivie en classification : la positive (binaire) ou la première (multiclasse)."""
    t = ctx.tache
    return t.positive if t.binaire else t.classes[0]


def y_code(ctx: Contexte, df: pd.DataFrame) -> pd.Series:
    """Cible numérique pour les statistiques : la valeur (régression) ou 1/0 pour la classe suivie."""
    if ctx.regression:
        return df[ctx.cible]
    return (df[ctx.cible] == classe_reference(ctx)).astype(int)


def code_y_code(ctx: Contexte, nom_df: str = "df") -> str:
    if ctx.regression:
        return f"{nom_df}[{ctx.cible!r}]"
    return f"({nom_df}[{ctx.cible!r}] == {classe_reference(ctx)!r}).astype(int)"


def nom_statistique(ctx: Contexte) -> str:
    if ctx.regression:
        return f"la moyenne de `{ctx.cible}`"
    return f"le taux de `{ctx.cible} = {classe_reference(ctx)}` (part des lignes de cette classe)"


def ecarts_groupes(ctx: Contexte, df: pd.DataFrame | None = None) -> pd.Series:
    """Pour chaque variable catégorielle : écart entre la plus haute et la plus basse moyenne de groupe."""
    df = ctx.propre if df is None else df
    y = y_code(ctx, df)
    res = {}
    for c in ctx.cat:
        moy = y.groupby(df[c]).mean()
        if len(moy) >= 2:
            res[c] = float(moy.max() - moy.min())
    return pd.Series(res, dtype=float).sort_values(ascending=False)


def meilleure_categorie(ctx: Contexte) -> str | None:
    e = ecarts_groupes(ctx)
    return e.index[0] if len(e) else None


def variable_asymetrique(ctx: Contexte) -> str:
    """La cible en régression ; sinon la variable numérique la plus asymétrique."""
    if ctx.regression:
        return ctx.cible
    skews = ctx.propre[ctx.num].skew().abs().dropna()
    return skews.idxmax() if len(skews) else ctx.num[0]


def liens(ctx: Contexte) -> pd.Series:
    """Corrélation (valeur absolue) de chaque variable numérique avec la cible codée."""
    df = ctx.propre
    y = y_code(ctx, df)
    return df[ctx.num].corrwith(y).abs().dropna().sort_values(ascending=False)


def fmt(v: float, dec: int = 2) -> str:
    """Nombre lisible en français : espace des milliers, virgule décimale."""
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return "—"
    if abs(v) >= 1000:
        return f"{v:,.0f}".replace(",", " ")
    return f"{v:,.{dec}f}".replace(",", " ").replace(".", ",")


def liste_code(noms: list[str]) -> str:
    return "[" + ", ".join(repr(n) for n in noms) + "]"


def variable_continue(ctx: Contexte) -> str | None:
    """Variable numérique la plus liée à la cible parmi celles qu'on peut découper en tranches."""
    for v in ctx.liens_numeriques().index:
        if ctx.propre[v].nunique() >= 10:
            return v
    return None


def decoupable(ctx: Contexte, v: str, n: int) -> bool:
    """Vrai si `pd.qcut` peut découper `v` en `n` groupes de même effectif (R-MI-03).

    Il faut une variable continue (au moins 10 valeurs différentes, comme `variable_continue`) et des limites toutes
    différentes : quand une valeur se répète trop, deux limites se confondent et `pd.qcut` lève une erreur. Les
    limites sont calculées comme le fait `pd.qcut`, pour que les deux ne puissent pas se contredire.
    """
    s = ctx.propre[v].dropna()
    return s.nunique() >= 10 and s.quantile(np.linspace(0, 1, n + 1)).is_unique


def variable_decoupable(ctx: Contexte, n: int) -> str | None:
    """Variable la plus liée à la cible parmi celles qui se découpent en `n` groupes de même effectif, ou None."""
    return next((v for v in ctx.liens_numeriques().index if decoupable(ctx, v, n)), None)
