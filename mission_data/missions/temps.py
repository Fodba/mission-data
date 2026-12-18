"""Séries temporelles (notebook 012) : jouables seulement si le fichier a une colonne de dates.

La série étudiée est la cible (ou le taux de la classe suivie) agrégée par période : jour, semaine ou mois,
la plus fine qui donne une série assez longue et assez remplie.
"""
from __future__ import annotations

import warnings

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.model_selection import KFold, TimeSeriesSplit, cross_val_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from ..verif import Verdict, comparer_dict_nombres, comparer_nombre, nombre
from .base import Mission, code, lire_ou_echec, q_choix
from .outils import code_y_code, fmt, y_code
from .semaine1 import noter_questions

S = "temps"
FREQUENCES = [("D", 7, "jour", "jours", "la semaine"), ("W", 52, "semaine", "semaines", "l'année"),
              ("MS", 12, "mois", "mois", "l'année")]
MIN_POINTS = 60
MAX_RETARDS = 14


# ---------------------------------------------------------------------------
# La série de référence
# ---------------------------------------------------------------------------
def colonne_date(ctx) -> str | None:
    dates = [p["colonne"] for p in ctx.pieges if p["genre"] == "date"]
    return dates[0] if dates else None


def info(ctx) -> dict | None:
    """Colonne de date, fréquence retenue et série ; None si aucune série exploitable."""
    if "ts_info" in ctx.cache:
        return ctx.cache["ts_info"]
    res = None
    col = colonne_date(ctx)
    if col:
        d = pd.to_datetime(ctx.propre[col], errors="coerce")
        y = y_code(ctx, ctx.propre)
        ok = d.notna() & y.notna()
        brute = pd.Series(y[ok].to_numpy(dtype=float), index=pd.DatetimeIndex(d[ok]))
        for f, periode, unite, unites, cycle in FREQUENCES:
            r = brute.resample(f).mean()
            if MIN_POINTS <= len(r) <= 1500 and r.notna().mean() >= 0.6:
                serie = r.interpolate().dropna()
                serie.name = ctx.cible
                res = {"colonne": col, "freq": f, "periode": periode, "unite": unite, "unites": unites,
                       "cycle": cycle, "serie": serie, "remplissage": float(r.notna().mean())}
                break
    ctx.cache["ts_info"] = res
    return res


def disponible_temps(ctx) -> str | None:
    if colonne_date(ctx) is None:
        return "le fichier n'a pas de colonne de dates : une série temporelle a besoin d'un axe du temps"
    if info(ctx) is None:
        return (f"les dates de `{colonne_date(ctx)}` ne donnent pas une série assez longue et régulière "
                f"(il faut au moins {MIN_POINTS} périodes, remplies à 60 %)")
    return None


def serie(ctx) -> pd.Series:
    return info(ctx)["serie"]


def quoi(ctx) -> str:
    if ctx.regression:
        return f"la moyenne de `{ctx.cible}`"
    return f"le taux de `{ctx.cible}` égal à la classe suivie"


def code_serie(ctx, freq: str | None = None) -> str:
    i = info(ctx)
    return (f"dates = pd.to_datetime(df[{i['colonne']!r}], errors='coerce')\n"
            f"y = {code_y_code(ctx, 'df')}\n"
            f"serie = pd.Series(y.to_numpy(dtype=float), index=dates)[dates.notna().to_numpy()]\n"
            f"serie = serie.resample({freq or i['freq']!r}).mean().interpolate().dropna()")


def decoupage(ctx) -> tuple[pd.Series, pd.Series]:
    s = serie(ctx)
    h = len(s) // 5
    return s.iloc[:-h], s.iloc[-h:]


def fournir_serie(ctx) -> dict:
    i = info(ctx)
    return {"serie": (serie(ctx), f"{quoi(ctx).replace('`', '')} par {i['unite']}, index de dates"),
            "periode": (i["periode"], f"longueur du cycle saisonnier ({i['periode']} {i['unites']})")}


def fournir_decoupage(ctx) -> dict:
    tr, te = decoupage(ctx)
    return fournir_serie(ctx) | {"train": (tr, "le passé : les 80 premiers pour cent"),
                                 "test": (te, "l'avenir à prévoir : les 20 derniers pour cent")}


# ---------------------------------------------------------------------------
class Serie(Mission):
    id, chapitre, titre = "ts.serie", S, "Remettre les données dans l'ordre du temps"
    competences = ("ts.serie", "pd.types")

    def disponible(self, ctx):
        return disponible_temps(ctx)

    def fournies(self, ctx):
        return {"df": (ctx.propre, "les données nettoyées (la date est encore du texte)")}

    def enonce(self, ctx):
        i = info(ctx)
        return (f"Le client voudrait **anticiper** {quoi(ctx)}. Pour cela, il faut une **série temporelle** : une valeur "
                f"par période, à intervalles réguliers.\n\n"
                f"1. Convertissez `{i['colonne']}` en dates (`pd.to_datetime`, `errors='coerce'`).\n"
                f"2. Construisez une Series indexée par ces dates, dont les valeurs sont "
                + ("la cible" if ctx.regression else "1 si la cible vaut la classe suivie, 0 sinon")
                + " ; écartez les dates illisibles.\n"
                f"3. Ramenez-la à **une valeur par {i['unite']}** : `resample({i['freq']!r}).mean()`, puis comblez les "
                f"{i['unites']} vides par **interpolation linéaire** et retirez les trous restants aux extrémités. "
                "Résultat dans `serie`.")

    def consigne(self, ctx):
        return "`serie` : Series à index de dates régulier, sans valeur manquante."

    def cellule_initiale(self, ctx):
        return code("dates = ...", "serie = ...", "")

    def indices(self, ctx):
        i = info(ctx)
        return ["`resample` exige un index de dates (`DatetimeIndex`). `pd.Series(valeurs, index=dates)` en fabrique "
                "une.",
                f"`resample({i['freq']!r})` crée une case par {i['unite']}, même vide ; `.interpolate()` remplit les "
                "cases vides par une ligne droite entre les voisines, `.dropna()` retire ce qui reste aux bords.",
                "```\n" + code_serie(ctx) + "\n```"]

    def solution(self, ctx):
        return code(code_serie(ctx), "serie.plot(title='Série étudiée')")

    def fausse(self, ctx):
        autre = "W" if info(ctx)["freq"] == "D" else "D"
        return code_serie(ctx, autre)

    def verifier(self, ctx, noyau):
        s, err = lire_ou_echec(noyau, "serie")
        if err:
            return err
        ref = serie(ctx)
        if not isinstance(s, pd.Series):
            return Verdict.echec(f"`serie` doit être une Series pandas ; reçu : {type(s).__name__}.")
        if not isinstance(s.index, pd.DatetimeIndex):
            return Verdict.echec("L'index de `serie` doit être fait de dates (`DatetimeIndex`).")
        if s.isna().any():
            return Verdict.echec("`serie` contient encore des valeurs manquantes : interpolez, puis `dropna()`.")
        if len(s) != len(ref):
            return Verdict.echec(f"`serie` a {len(s)} points ; on en attend {len(ref)}, un par {info(ctx)['unite']}.")
        if not s.index.equals(ref.index):
            return Verdict.echec("Les dates de `serie` ne sont pas celles attendues : vérifiez la fréquence du resample.")
        if not np.allclose(s.to_numpy(dtype=float), ref.to_numpy(), rtol=1e-6, atol=1e-9):
            return Verdict.echec("Les dates sont bonnes, mais pas les valeurs : moyenne par période, puis interpolation "
                                 "linéaire.")
        i = info(ctx)
        return Verdict.reussite(f"Série de {len(ref)} {i['unites']}, du {ref.index[0]:%d/%m/%Y} au "
                                f"{ref.index[-1]:%d/%m/%Y}.", resultat={"points": len(ref)})

    def bilan(self, ctx):
        i = info(ctx)
        vides = 1 - i["remplissage"]
        return (f"{fmt(100 * vides, 1)} % des {i['unites']} étaient vides et ont été interpolées. Une série temporelle "
                "a une contrainte que les autres données n'ont pas : **l'ordre compte**. On ne mélange plus les "
                "lignes, et tout découpage devra respecter le temps.")


# ---------------------------------------------------------------------------
def forces_ref(ctx) -> dict:
    if "ts_forces" not in ctx.cache:
        from statsmodels.tsa.seasonal import seasonal_decompose
        dec = seasonal_decompose(serie(ctx), model="additive", period=info(ctx)["periode"])
        ok = dec.resid.notna()
        r, t, s = dec.resid[ok], dec.trend[ok], dec.seasonal[ok]
        ctx.cache["ts_forces"] = {"tendance": float(max(0.0, 1 - r.var() / (t + r).var())),
                                  "saison": float(max(0.0, 1 - r.var() / (s + r).var()))}
    return ctx.cache["ts_forces"]


CODE_FORCES = ("ok = dec.resid.notna()\n"
               "r, t, s = dec.resid[ok], dec.trend[ok], dec.seasonal[ok]\n"
               "forces = {'tendance': max(0, 1 - r.var() / (t + r).var()),\n"
               "          'saison': max(0, 1 - r.var() / (s + r).var())}")


class Decomposition(Mission):
    id, chapitre, titre = "ts.decomposition", S, "Tendance et saisonnalité"
    competences = ("ts.decomposition",)

    def disponible(self, ctx):
        r = disponible_temps(ctx)
        if r is None and len(serie(ctx)) < 2 * info(ctx)["periode"] + 1:
            return "la série est trop courte pour observer deux cycles saisonniers complets"
        return r

    def fournies(self, ctx):
        return fournir_serie(ctx)

    def enonce(self, ctx):
        i = info(ctx)
        return ("Avant de prévoir, comprenez ce qui fait bouger la série. La **décomposition additive** l'écrit comme "
                "la somme d'une **tendance** (le fond), d'une **saisonnalité** (un motif qui se répète) et d'un "
                f"**reste** (le bruit). Ici le cycle naturel est {i['cycle']} : `periode` = {i['periode']} {i['unites']}.\n\n"
                "1. Décomposez avec `seasonal_decompose(serie, model='additive', period=periode)`.\n"
                "2. Mesurez la **force** de chaque composante (formule de Hyndman), sur les dates où le reste existe, "
                "et rangez-les dans `forces = {'tendance': …, 'saison': …}` (0 = absente, 1 = toute la série).\n\n"
                "Les deux formules :\n\n"
                "- force de la tendance = max(0, 1 − Var(reste) / Var(tendance + reste)) ;\n"
                "- force de la saison = max(0, 1 − Var(reste) / Var(saison + reste)).")

    def consigne(self, ctx):
        return "`forces` : dictionnaire avec les clés 'tendance' et 'saison'."

    def cellule_initiale(self, ctx):
        return code("from statsmodels.tsa.seasonal import seasonal_decompose", "",
                    "dec = seasonal_decompose(serie, model='additive', period=periode)", "dec.plot();", "",
                    "forces = {'tendance': ..., 'saison': ...}", "")

    def indices(self, ctx):
        return ["La tendance est une moyenne mobile : elle manque sur une demi-période à chaque bout, d'où le filtre "
                "`dec.resid.notna()`.",
                "```\n" + CODE_FORCES + "\n```"]

    def solution(self, ctx):
        return code("from statsmodels.tsa.seasonal import seasonal_decompose",
                    "dec = seasonal_decompose(serie, model='additive', period=periode)", "dec.plot();", CODE_FORCES,
                    "forces")

    def fausse(self, ctx):
        return code("from statsmodels.tsa.seasonal import seasonal_decompose",
                    "dec = seasonal_decompose(serie, model='additive', period=periode)", "ok = dec.resid.notna()",
                    "r, t, s = dec.resid[ok], dec.trend[ok], dec.seasonal[ok]",
                    "forces = {'tendance': t.var() / serie.var(), 'saison': s.var() / serie.var()}")

    def verifier(self, ctx, noyau):
        f, err = lire_ou_echec(noyau, "forces")
        if err:
            return err
        r = comparer_dict_nombres(f, forces_ref(ctx), "forces", rel=1e-4)
        if not r.ok:
            r.message += " Vérifiez `period=periode` et la formule : 1 − Var(reste) / Var(composante + reste)."
        else:
            r.message = "Décomposition mesurée."
            r.resultat = forces_ref(ctx)
        return r

    def bilan(self, ctx):
        f = forces_ref(ctx)

        def niveau(x):
            return "forte" if x > 0.6 else ("modérée" if x > 0.3 else "faible")
        return (f"Tendance {niveau(f['tendance'])} ({fmt(f['tendance'], 2)}), saisonnalité {niveau(f['saison'])} "
                f"({fmt(f['saison'], 2)}). "
                + ("Une saison marquée appelle un modèle qui la connaît (prévision saisonnière naïve, SARIMA, "
                   "retards d'une période). " if f["saison"] > 0.3 else
                   "Sans saison marquée, inutile de compliquer le modèle avec une composante saisonnière. ")
                + "Ces forces se lisent avant de choisir un modèle, pas après.")


# ---------------------------------------------------------------------------
def adf_ref(ctx) -> dict:
    if "ts_adf" not in ctx.cache:
        from statsmodels.tsa.stattools import adfuller
        s = serie(ctx)
        p0 = float(adfuller(s, autolag="AIC")[1])
        p1 = float(adfuller(s.diff().dropna(), autolag="AIC")[1])
        d = 0 if p0 < 0.05 else (1 if p1 < 0.05 else 2)
        ctx.cache["ts_adf"] = {"p_serie": p0, "p_diff": p1, "d": d}
    return ctx.cache["ts_adf"]


class Stationnarite(Mission):
    id, chapitre, titre = "ts.stationnarite", S, "La série est-elle stationnaire ?"
    competences = ("ts.stationnarite",)

    def disponible(self, ctx):
        return disponible_temps(ctx)

    def fournies(self, ctx):
        return fournir_serie(ctx)

    def enonce(self, ctx):
        return ("ARIMA suppose une série **stationnaire** : moyenne et variance stables dans le temps. Le test de "
                "**Dickey-Fuller augmenté** (ADF) part de l'hypothèse inverse (« la série a une racine unitaire, elle "
                "dérive ») : une p-valeur **sous 0,05** permet de la rejeter, donc de conclure à la stationnarité.\n\n"
                "1. `p_serie` : p-valeur de `adfuller(serie, autolag='AIC')`.\n"
                "2. `p_diff` : la même sur la série **différenciée** une fois (`serie.diff()`, sans le premier trou).\n"
                "3. `d` : le nombre de différenciations nécessaires : 0 si la série est déjà stationnaire, 1 si la "
                "différence l'est, 2 sinon.")

    def consigne(self, ctx):
        return "`p_serie`, `p_diff` (deux nombres) et `d` (0, 1 ou 2)."

    def cellule_initiale(self, ctx):
        return code("from statsmodels.tsa.stattools import adfuller", "", "p_serie = ...", "p_diff = ...", "d = ...", "")

    def indices(self, ctx):
        return ["`adfuller` renvoie un tuple ; la p-valeur est le **deuxième** élément (`[1]`).",
                "`p_diff = adfuller(serie.diff().dropna(), autolag='AIC')[1]` ; "
                "`d = 0 if p_serie < 0.05 else (1 if p_diff < 0.05 else 2)`"]

    def solution(self, ctx):
        return code("from statsmodels.tsa.stattools import adfuller",
                    "p_serie = adfuller(serie, autolag='AIC')[1]",
                    "p_diff = adfuller(serie.diff().dropna(), autolag='AIC')[1]",
                    "d = 0 if p_serie < 0.05 else (1 if p_diff < 0.05 else 2)", "p_serie, p_diff, d")

    def fausse(self, ctx):
        return code("from statsmodels.tsa.stattools import adfuller",
                    "p_serie = adfuller(serie, autolag='AIC')[0]",
                    "p_diff = adfuller(serie.diff().dropna(), autolag='AIC')[0]",
                    "d = 1 if p_serie < 0.05 else 0")

    def verifier(self, ctx, noyau):
        ref = adf_ref(ctx)
        valeurs = {}
        for nom in ("p_serie", "p_diff", "d"):
            v, err = lire_ou_echec(noyau, nom)
            if err:
                return err
            valeurs[nom] = v
        for nom in ("p_serie", "p_diff"):
            r = comparer_nombre(valeurs[nom], ref[nom], f"`{nom}`", rel=1e-4, abs_=1e-8, indice_signe=False)
            if not r.ok:
                return Verdict.echec(r.message + " La p-valeur est `adfuller(...)[1]` ; l'élément `[0]` est la "
                                     "statistique du test.")
        r = comparer_nombre(valeurs["d"], ref["d"], "`d`", rel=0, abs_=0.1, indice_signe=False)
        if not r.ok:
            return Verdict.echec(r.message + " p-valeur < 0,05 : stationnaire ; on différencie seulement si besoin.")
        return Verdict.reussite(f"d = {ref['d']}.", resultat=ref)

    def bilan(self, ctx):
        r = adf_ref(ctx)
        lecture = {0: "la série est déjà stationnaire : ARIMA peut la modéliser sans différenciation",
                   1: "la série dérive, mais ses variations d'une période à l'autre sont stables : une différenciation "
                      "suffit (le « I » d'ARIMA, d = 1)",
                   2: "même différenciée une fois, la série dérive encore : c'est rare, vérifiez qu'une rupture ou une "
                      "erreur de données n'explique pas ce résultat"}[r["d"]]
        return (f"p-valeur ADF : {fmt(r['p_serie'], 4)} sur la série, {fmt(r['p_diff'], 4)} sur sa différence ; "
                f"{lecture}. Attention : un test ADF ne voit pas la saisonnalité, qui se traite à part.")


# ---------------------------------------------------------------------------
def references_ref(ctx) -> dict:
    if "ts_ref" not in ctx.cache:
        tr, te = decoupage(ctx)
        p = info(ctx)["periode"]
        h = len(te)
        naive = np.repeat(tr.iloc[-1], h)
        saison = np.array([tr.iloc[-p + (i % p)] for i in range(h)])
        moyenne = np.repeat(tr.mean(), h)
        ctx.cache["ts_ref"] = {k: float(np.mean(np.abs(te.to_numpy() - v)))
                               for k, v in (("naive", naive), ("saisonniere", saison), ("moyenne", moyenne))}
    return ctx.cache["ts_ref"]


class References(Mission):
    id, chapitre, titre = "ts.reference", S, "Des prévisions de référence"
    competences = ("ts.reference", "pipe.baseline")

    def disponible(self, ctx):
        return disponible_temps(ctx)

    def fournies(self, ctx):
        return fournir_decoupage(ctx)

    def enonce(self, ctx):
        i = info(ctx)
        tr, te = decoupage(ctx)
        return (f"La série a été coupée **dans l'ordre du temps** : `train` ({len(tr)} {i['unites']}) puis `test` "
                f"({len(te)} {i['unites']}). On prévoit tout le test d'un coup, comme si on était à la fin du train. "
                "Avant tout modèle, trois prévisions simples :\n\n"
                "- **naïve** : la dernière valeur connue, répétée ;\n"
                f"- **saisonnière naïve** : le dernier cycle connu (`periode` = {i['periode']} {i['unites']}), répété ;\n"
                "- **moyenne** : la moyenne du train, répétée.\n\n"
                "Calculez la MAE de chacune sur le test dans `mae = {'naive': …, 'saisonniere': …, 'moyenne': …}`.")

    def consigne(self, ctx):
        return "`mae` : dictionnaire avec les clés 'naive', 'saisonniere' et 'moyenne'."

    def cellule_initiale(self, ctx):
        return code("h = len(test)", "naive = ...", "saisonniere = ...", "moyenne = ...", "",
                    "mae = {'naive': ..., 'saisonniere': ..., 'moyenne': ...}", "")

    def indices(self, ctx):
        return ["`np.repeat(valeur, h)` répète une valeur ; `np.resize(train.iloc[-periode:].to_numpy(), h)` répète le "
                "dernier cycle jusqu'à la longueur h.",
                "`mae = {nom: np.mean(np.abs(test.to_numpy() - prev)) for nom, prev in [('naive', naive), "
                "('saisonniere', saisonniere), ('moyenne', moyenne)]}`"]

    def solution(self, ctx):
        return code("h = len(test)", "naive = np.repeat(train.iloc[-1], h)",
                    "saisonniere = np.resize(train.iloc[-periode:].to_numpy(), h)",
                    "moyenne = np.repeat(train.mean(), h)",
                    "mae = {nom: np.mean(np.abs(test.to_numpy() - prev))",
                    "       for nom, prev in [('naive', naive), ('saisonniere', saisonniere), ('moyenne', moyenne)]}",
                    "mae")

    def fausse(self, ctx):
        return code("h = len(test)", "naive = test.shift(1).bfill().to_numpy()",
                    "saisonniere = test.shift(periode).bfill().to_numpy()",
                    "moyenne = np.repeat(test.mean(), h)",
                    "mae = {nom: np.mean(np.abs(test.to_numpy() - prev))",
                    "       for nom, prev in [('naive', naive), ('saisonniere', saisonniere), ('moyenne', moyenne)]}")

    def verifier(self, ctx, noyau):
        m, err = lire_ou_echec(noyau, "mae")
        if err:
            return err
        r = comparer_dict_nombres(m, references_ref(ctx), "mae", rel=1e-6)
        if not r.ok:
            r.message += (" Les prévisions n'utilisent **que le train** : à la fin du train, on ne connaît aucune valeur "
                          "du test.")
            return r
        meilleure = min(references_ref(ctx), key=references_ref(ctx).get)
        return Verdict.reussite(f"Référence à battre : la prévision {meilleure}.", r.details,
                                resultat=references_ref(ctx))

    def bilan(self, ctx):
        m = references_ref(ctx)
        meilleure = min(m, key=m.get)
        return (f"MAE : naïve {fmt(m['naive'])}, saisonnière {fmt(m['saisonniere'])}, moyenne {fmt(m['moyenne'])}. "
                f"La meilleure ({meilleure}) est la barre à franchir : un modèle qui ne la bat pas n'apporte rien. "
                "Utiliser une valeur du test pour prévoir le test (décaler la série du test) serait une fuite : en "
                "production, l'avenir n'est pas connu.")


# ---------------------------------------------------------------------------
def ordres(ctx) -> tuple[tuple, tuple]:
    d = min(adf_ref(ctx)["d"], 1)
    p = info(ctx)["periode"]
    saison = forces_ref(ctx)["saison"] if len(serie(ctx)) >= 2 * p + 1 else 0
    if p <= 12 and saison > 0.3:
        return (1, d, 1), (1, 0, 1, p)
    return (1, d, 1), (0, 0, 0, 0)


def arima_ref(ctx) -> float:
    if "ts_arima" not in ctx.cache:
        from statsmodels.tsa.statespace.sarimax import SARIMAX
        tr, te = decoupage(ctx)
        o, so = ordres(ctx)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            res = SARIMAX(tr.to_numpy(), order=o, seasonal_order=so).fit(disp=False)
        prev = res.forecast(len(te))
        ctx.cache["ts_arima"] = float(np.mean(np.abs(te.to_numpy() - prev)))
    return ctx.cache["ts_arima"]


class Arima(Mission):
    id, chapitre, titre = "ts.arima", S, "Un modèle ARIMA"
    competences = ("ts.arima",)
    lourde = True

    def disponible(self, ctx):
        return disponible_temps(ctx)

    def fournies(self, ctx):
        o, so = ordres(ctx)
        return fournir_decoupage(ctx) | {
            "ordre": (o, "ordre (p, d, q) d'ARIMA"), "ordre_saisonnier": (so, "ordre saisonnier (P, D, Q, s)"),
            "meilleure_reference": (min(references_ref(ctx).values()), "MAE de la meilleure prévision de référence")}

    def enonce(self, ctx):
        o, so = ordres(ctx)
        sais = (f"avec une composante saisonnière `ordre_saisonnier` = {so} (un SARIMA)" if so[3] else
                "sans composante saisonnière (`ordre_saisonnier` = (0, 0, 0, 0))")
        return ("ARIMA prévoit une valeur à partir des précédentes (**AR**), des erreurs passées (**MA**), après avoir "
                f"différencié **d** fois (**I**). D'après vos tests, on retient `ordre` = {o}, {sais}.\n\n"
                "1. Ajustez `SARIMAX(train.to_numpy(), order=ordre, seasonal_order=ordre_saisonnier)` (`.fit(disp=False)`).\n"
                "2. Prévoyez toute la durée du test d'un coup (`forecast(len(test))`).\n"
                "3. Calculez la MAE sur le test dans `mae_arima`, et dites dans `bat_reference` (booléen) si elle est "
                "plus petite que la meilleure prévision de référence (`meilleure_reference`, fournie).")

    def consigne(self, ctx):
        return "`mae_arima` (un nombre) et `bat_reference` (True ou False)."

    def cellule_initiale(self, ctx):
        return code("from statsmodels.tsa.statespace.sarimax import SARIMAX", "", "modele = ...", "prevision = ...",
                    "mae_arima = ...", "bat_reference = ...", "")

    def indices(self, ctx):
        return ["On passe `train.to_numpy()` : sans index de dates, statsmodels ne cherche pas de fréquence.",
                "`res = SARIMAX(train.to_numpy(), order=ordre, seasonal_order=ordre_saisonnier).fit(disp=False)` ; "
                "`prevision = res.forecast(len(test))` ; `mae_arima = np.mean(np.abs(test.to_numpy() - prevision))`"]

    def solution(self, ctx):
        return code("from statsmodels.tsa.statespace.sarimax import SARIMAX",
                    "res = SARIMAX(train.to_numpy(), order=ordre, seasonal_order=ordre_saisonnier).fit(disp=False)",
                    "prevision = res.forecast(len(test))",
                    "mae_arima = np.mean(np.abs(test.to_numpy() - prevision))",
                    "bat_reference = bool(mae_arima < meilleure_reference)",
                    "plt.plot(test.index, test.to_numpy(), label='réel'); plt.plot(test.index, prevision, label='ARIMA')",
                    "plt.legend(); plt.title('Prévision sur la période de test')")

    def fausse(self, ctx):
        return code("from statsmodels.tsa.statespace.sarimax import SARIMAX",
                    "res = SARIMAX(serie.to_numpy(), order=ordre, seasonal_order=ordre_saisonnier).fit(disp=False)",
                    "prevision = res.fittedvalues[-len(test):]",
                    "mae_arima = np.mean(np.abs(test.to_numpy() - prevision))",
                    "bat_reference = True")

    def verifier(self, ctx, noyau):
        m, err = lire_ou_echec(noyau, "mae_arima")
        if err:
            return err
        r = comparer_nombre(m, arima_ref(ctx), "`mae_arima`", rel=1e-3, indice_signe=False)
        if not r.ok:
            return Verdict.echec(r.message + " Le modèle s'ajuste sur le **train** seul, puis prévoit `len(test)` "
                                 "périodes d'un coup.")
        b, err = lire_ou_echec(noyau, "bat_reference")
        if err:
            return err
        attendu = arima_ref(ctx) < min(references_ref(ctx).values())
        if not isinstance(b, (bool, np.bool_)) or bool(b) != attendu:
            return Verdict.echec("`bat_reference` doit être True si `mae_arima` est plus petite que "
                                 "`meilleure_reference`, False sinon.")
        return Verdict.reussite(f"MAE ARIMA : {fmt(arima_ref(ctx))}.", resultat={"mae_arima": arima_ref(ctx)})

    def bilan(self, ctx):
        a = arima_ref(ctx)
        ref = min(references_ref(ctx).values())
        return (f"ARIMA : {fmt(a)} contre {fmt(ref)} pour la meilleure référence. "
                + ("Le modèle apporte un gain réel." if a < ref else
                   "Le modèle ne bat pas la référence : c'est fréquent sur un horizon long, où ARIMA revient vite à la "
                   "moyenne. On présente alors honnêtement la référence au client.")
                + " Les ordres se choisissent à partir des tests (ADF), des autocorrélations (ACF/PACF) ou de l'AIC.")


# ---------------------------------------------------------------------------
def n_retards(ctx) -> int:
    return min(info(ctx)["periode"], MAX_RETARDS)


def table_retards(ctx) -> tuple[pd.DataFrame, pd.Series]:
    s = serie(ctx)
    X = pd.concat({f"retard_{k}": s.shift(k) for k in range(1, n_retards(ctx) + 1)}, axis=1).dropna()
    return X, s.loc[X.index]


def retards_ref(ctx) -> dict:
    if "ts_retards" not in ctx.cache:
        X, y = table_retards(ctx)
        modele = make_pipeline(StandardScaler(), Ridge(alpha=1.0))
        res = {}
        for nom, cv in (("temporelle", TimeSeriesSplit(n_splits=5)), ("melangee", KFold(5, shuffle=True, random_state=42))):
            res[nom] = float(-cross_val_score(modele, X, y, cv=cv, scoring="neg_mean_absolute_error").mean())
        ctx.cache["ts_retards"] = res
    return ctx.cache["ts_retards"]


class Retards(Mission):
    id, chapitre, titre = "ts.retards", S, "Le machine learning sur une série"
    competences = ("ts.retards", "ts.validation", "pipe.fuite")

    def disponible(self, ctx):
        return disponible_temps(ctx)

    def fournies(self, ctx):
        return fournir_serie(ctx) | {"n_retards": (n_retards(ctx), "nombre de retards à créer")}

    def enonce(self, ctx):
        i = info(ctx)
        n = n_retards(ctx)
        return ("Un modèle de machine learning ne connaît pas le temps : il faut lui donner le passé comme **variables**. "
                f"Pour prévoir la valeur d'un {i['unite']}, on utilise les {n} valeurs précédentes (**retards**).\n\n"
                f"1. `X` : un DataFrame avec les colonnes `retard_1` … `retard_{n}` (`serie.shift(k)`), sans les "
                "lignes incomplètes du début ; `y` : la série sur les mêmes dates.\n"
                "2. Évaluez `make_pipeline(StandardScaler(), Ridge(alpha=1.0))` par validation croisée (MAE moyenne) "
                "de deux façons : avec `TimeSeriesSplit(n_splits=5)` (on s'entraîne toujours sur le passé et on teste "
                "sur la suite), puis avec `KFold(5, shuffle=True, random_state=42)` (plis mélangés, comme d'habitude).\n\n"
                "Résultats dans `mae_cv = {'temporelle': …, 'melangee': …}`.")

    def consigne(self, ctx):
        return "`X`, `y` et le dictionnaire `mae_cv` (clés 'temporelle' et 'melangee')."

    def cellule_initiale(self, ctx):
        return code("from sklearn.linear_model import Ridge", "from sklearn.pipeline import make_pipeline",
                    "from sklearn.preprocessing import StandardScaler",
                    "from sklearn.model_selection import TimeSeriesSplit, KFold, cross_val_score", "",
                    "X = ...", "y = ...", "mae_cv = {'temporelle': ..., 'melangee': ...}", "")

    def indices(self, ctx):
        return ["`pd.concat({f'retard_{k}': serie.shift(k) for k in range(1, n_retards + 1)}, axis=1).dropna()` ; "
                "`y = serie.loc[X.index]`.",
                "`-cross_val_score(modele, X, y, cv=TimeSeriesSplit(n_splits=5), scoring='neg_mean_absolute_error').mean()`"]

    def solution(self, ctx):
        return code("from sklearn.linear_model import Ridge", "from sklearn.pipeline import make_pipeline",
                    "from sklearn.preprocessing import StandardScaler",
                    "from sklearn.model_selection import TimeSeriesSplit, KFold, cross_val_score",
                    "X = pd.concat({f'retard_{k}': serie.shift(k) for k in range(1, n_retards + 1)}, axis=1).dropna()",
                    "y = serie.loc[X.index]", "modele = make_pipeline(StandardScaler(), Ridge(alpha=1.0))",
                    "mae_cv = {nom: -cross_val_score(modele, X, y, cv=cv, scoring='neg_mean_absolute_error').mean()",
                    "          for nom, cv in [('temporelle', TimeSeriesSplit(n_splits=5)),",
                    "                          ('melangee', KFold(5, shuffle=True, random_state=42))]}", "mae_cv")

    def fausse(self, ctx):
        return code("from sklearn.linear_model import Ridge", "from sklearn.pipeline import make_pipeline",
                    "from sklearn.preprocessing import StandardScaler",
                    "from sklearn.model_selection import TimeSeriesSplit, KFold, cross_val_score",
                    "X = pd.concat({f'retard_{k}': serie.shift(-k) for k in range(1, n_retards + 1)}, axis=1).dropna()",
                    "y = serie.loc[X.index]", "modele = make_pipeline(StandardScaler(), Ridge(alpha=1.0))",
                    "mae_cv = {nom: -cross_val_score(modele, X, y, cv=cv, scoring='neg_mean_absolute_error').mean()",
                    "          for nom, cv in [('temporelle', TimeSeriesSplit(n_splits=5)),",
                    "                          ('melangee', KFold(5, shuffle=True, random_state=42))]}")

    def verifier(self, ctx, noyau):
        X, err = lire_ou_echec(noyau, "X")
        if err:
            return err
        Xr, yr = table_retards(ctx)
        if not isinstance(X, pd.DataFrame) or list(X.columns) != list(Xr.columns):
            return Verdict.echec(f"`X` doit être un DataFrame aux colonnes {list(Xr.columns)}.")
        if len(X) != len(Xr) or not np.allclose(X.to_numpy(dtype=float), Xr.to_numpy(), rtol=1e-6):
            return Verdict.echec("`X` n'a pas les bonnes valeurs : `retard_k` est la valeur **k périodes plus tôt** "
                                 "(`shift(k)`, k positif). Un `shift` négatif donnerait l'avenir au modèle.")
        m, err = lire_ou_echec(noyau, "mae_cv")
        if err:
            return err
        r = comparer_dict_nombres(m, retards_ref(ctx), "mae_cv", rel=1e-4)
        if not r.ok:
            return r
        return Verdict.reussite("Les deux validations sont faites. Laquelle croire ?", r.details, resultat=retards_ref(ctx))

    def bilan(self, ctx):
        m = retards_ref(ctx)
        return (f"MAE {fmt(m['temporelle'])} en validation temporelle, {fmt(m['melangee'])} avec des plis mélangés. "
                "Mélanger fait apprendre sur des dates **postérieures** à celles qu'on teste : l'estimation est "
                "optimiste ou instable, et ne dit rien de la vraie situation (prévoir l'avenir à partir du passé). "
                "Ce modèle prévoit **une période à l'avance** seulement : pour prévoir plus loin, il faut des retards "
                "au moins aussi longs que l'horizon.")


# ---------------------------------------------------------------------------
class Choix(Mission):
    id, chapitre, titre = "ts.choix", S, "Que promettre au client ?"
    competences = ("ts.validation", "ts.reference", "metier.recommandation")
    type = "decision"
    demandeur = "client"
    lourde = True

    def disponible(self, ctx):
        return disponible_temps(ctx)

    def enonce(self, ctx):
        i = info(ctx)
        m = references_ref(ctx)
        a = arima_ref(ctx)
        cv = retards_ref(ctx)
        _, te = decoupage(ctx)
        return (f"Bilan de vos essais pour prévoir les {len(te)} prochains {i['unites']} (MAE, plus petit est meilleur) :\n\n"
                f"| Méthode | MAE sur le test |\n|---|---:|\n"
                f"| Naïve (dernière valeur) | {fmt(m['naive'])} |\n| Saisonnière naïve | {fmt(m['saisonniere'])} |\n"
                f"| Moyenne du passé | {fmt(m['moyenne'])} |\n| ARIMA | {fmt(a)} |\n\n"
                f"Et pour le modèle à retards (prévision à **une** {i['unite']}) : MAE {fmt(cv['temporelle'])} en "
                f"validation temporelle, {fmt(cv['melangee'])} avec des plis mélangés.\n\nLe client pose ses questions.")

    def questions(self, ctx):
        m = references_ref(ctx)
        a = arima_ref(ctx)
        noms = {"naive": "La prévision naïve", "saisonniere": "La prévision saisonnière naïve",
                "moyenne": "La moyenne du passé", "arima": "ARIMA"}
        tous = dict(m) | {"arima": a}
        bon1 = noms[min(tous, key=tous.get)]
        q1 = q_choix("methode", "« Pour l'horizon complet du test, quelle méthode retenez-vous ? »", list(noms.values()))
        bon2 = "La validation temporelle : elle n'utilise que le passé pour prévoir"
        q2 = q_choix("validation", "« Quelle estimation de l'erreur du modèle à retards faut-il croire ? »",
                     [bon2, "Les plis mélangés : ils utilisent plus de données",
                      "La plus petite des deux, c'est la plus favorable"])
        i = info(ctx)
        bon3 = f"Non : à 14 {i['unites']} d'avance, la valeur de la veille n'est pas encore connue"
        q3 = q_choix("horizon", f"« Ce modèle à retards peut-il prévoir à 14 {i['unites']} avec `retard_1` ? »",
                     [bon3, "Oui : il suffit de lui donner la date à prévoir",
                      "Oui, si la validation croisée est bonne"])
        bon4 = "Non : l'ordre des lignes porte l'information, on coupe toujours passé / avenir"
        q4 = q_choix("melange", "« Pourquoi ne pas faire un train_test_split classique, au hasard ? »",
                     [bon4, "On peut, à condition de fixer random_state",
                      "On peut, si la série est stationnaire"])
        return [(q1, bon1), (q2, bon2), (q3, bon3), (q4, bon4)]

    def formulaire(self, ctx, resultats=None):
        return [q for q, _ in self.questions(ctx)]

    def solution(self, ctx):
        return {q["id"]: bon for q, bon in self.questions(ctx)}

    def fausse(self, ctx):
        return {q["id"]: next(o for o in q["options"] if o != bon) for q, bon in self.questions(ctx)}

    def verifier_decision(self, ctx, reponses, resultats=None):
        return noter_questions(self.questions(ctx), reponses, seuil=4)

    def bilan(self, ctx):
        return ("En séries temporelles, tout se juge **dans l'ordre du temps** : découpage, validation, variables. La "
                "méthode la plus simple qui bat les autres sur l'horizon demandé est la bonne réponse, même si c'est "
                "une prévision naïve ; promettre l'erreur des plis mélangés serait promettre ce qu'on ne tiendra pas.")


def prechauffer(ctx) -> None:
    if disponible_temps(ctx) is None:
        for f in (adf_ref, references_ref, retards_ref, arima_ref):
            f(ctx)


MISSIONS = [Serie(), Decomposition(), Stationnarite(), References(), Arima(), Retards(), Choix()]
