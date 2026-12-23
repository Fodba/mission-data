"""En production (notebooks 009 et 011) : contrôler un nouveau lot, détecter la dérive, réentraîner.

Le jeu fabrique un « lot de production » à partir du test : même population, mais un changement de saisie
décale une variable, en étale une autre, ajoute des trous et une modalité inconnue. Le modèle de référence
(pipeline linéaire de la semaine 3) n'a jamais vu ces changements.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import ks_2samp
from sklearn.base import clone

from ..noyau import ObjetNonTransmis
from ..verif import (Verdict, comparer_dict_nombres, comparer_ensemble, comparer_nombre, comparer_series, erreur_de,
                     nombre)
from .base import Mission, code, fonction_definie, lire_ou_echec, q_choix
from .outils import classe_reference, fmt
from .semaine1 import noter_questions
from .semaine3 import pipeline_final

S = "prod"
SEUIL_P = 0.05
SEUIL_PSI = 0.2
SEUIL_MANQUANTS = 0.10
SEUIL_PART_DERIVE = 0.3
NOUVELLE_MODALITE = "non renseigné"


# ---------------------------------------------------------------------------
# Le lot de production
# ---------------------------------------------------------------------------
def variables_continues(ctx) -> list[str]:
    return [v for v in ctx.liens_numeriques().index if ctx.propre[v].nunique() >= 10]


def disponible_prod(ctx) -> str | None:
    if not variables_continues(ctx):
        return "il faut au moins une variable numérique continue pour simuler une dérive"
    if len(ctx.decoupage[1]) < 40:
        return "le jeu de test est trop petit pour former un lot de production"
    return None


def scenario(ctx) -> dict:
    """Ce que le jeu a changé dans le lot (connu du jeu, à découvrir par le joueur)."""
    if "prod_scenario" in ctx.cache:
        return ctx.cache["prod_scenario"]
    cont = variables_continues(ctx)
    decalee = cont[0]
    etalee = cont[1] if len(cont) > 1 else None
    nouvelle = ctx.cat[0] if ctx.cat else None
    autres = [c for c in ctx.num + ctx.cat if c not in (decalee, etalee, nouvelle)]
    trouee = autres[0] if autres else (nouvelle or etalee or decalee)
    ctx.cache["prod_scenario"] = {"decalee": decalee, "etalee": etalee, "nouvelle": nouvelle, "trouee": trouee}
    return ctx.cache["prod_scenario"]


def lot(ctx) -> tuple[pd.DataFrame, pd.Series]:
    if "prod_lot" in ctx.cache:
        return ctx.cache["prod_lot"]
    X_train, X_test, _, y_test = ctx.decoupage
    sc = scenario(ctx)
    rng = np.random.default_rng(42)
    L = X_test.copy()
    n = len(L)
    v = sc["decalee"]
    L[v] = L[v].astype(float) + 0.8 * float(X_train[v].std())
    if sc["etalee"]:
        e = sc["etalee"]
        m = float(X_train[e].mean())
        L[e] = m + (L[e].astype(float) - m) * 1.6
    if sc["nouvelle"]:
        c = sc["nouvelle"]
        L[c] = L[c].astype(object)
        idx = rng.choice(n, size=max(2, int(0.1 * n)), replace=False)
        L.iloc[idx, L.columns.get_loc(c)] = NOUVELLE_MODALITE
    t = sc["trouee"]
    if pd.api.types.is_numeric_dtype(L[t]):
        L[t] = L[t].astype(float)
    else:
        L[t] = L[t].astype(object)
    idx = rng.choice(n, size=max(2, int(0.15 * n)), replace=False)
    L.iloc[idx, L.columns.get_loc(t)] = np.nan
    ctx.cache["prod_lot"] = (L, y_test.copy())
    return ctx.cache["prod_lot"]


def reference(ctx) -> pd.DataFrame:
    return ctx.decoupage[0]


def fournir_lot(ctx, avec_cible: bool = False) -> dict:
    L, y = lot(ctx)
    d = {"reference": (reference(ctx), "variables du jeu d'entraînement : la référence"),
         "lot": (L, "le lot reçu ce mois-ci, mêmes colonnes"),
         "colonnes_num": (list(ctx.num), "variables numériques"), "colonnes_cat": (list(ctx.cat), "variables catégorielles")}
    if avec_cible:
        d["y_lot"] = (y, "la vraie cible du lot, connue un mois plus tard")
    return d


INTRO = ("Le modèle est en production depuis un mois. Le client envoie le **lot** des dossiers traités ce mois-ci. "
         "Avant de faire confiance aux prédictions, on compare ce lot à la **référence** : les données "
         "d'entraînement.")


# ---------------------------------------------------------------------------
def qualite_ref(ctx) -> tuple[pd.Series, dict]:
    ref = reference(ctx)
    L, _ = lot(ctx)
    manq = (L.isna().mean() - ref.isna().mean()).astype(float)
    nouvelles = {}
    for c in ctx.cat:
        n = sorted(set(L[c].dropna().astype(str)) - set(ref[c].dropna().astype(str)))
        if n:
            nouvelles[c] = n
    return manq, nouvelles


class Qualite(Mission):
    id, chapitre, titre = "prod.qualite", S, "Le lot du mois est-il propre ?"
    competences = ("prod.qualite", "pd.manquants")

    def disponible(self, ctx):
        return disponible_prod(ctx)

    def fournies(self, ctx):
        return fournir_lot(ctx)

    def enonce(self, ctx):
        return (INTRO + "\n\nPremier contrôle, la **qualité** (ce que fait le `DataQualityPreset` d'Evidently) :\n\n"
                "1. Pour chaque colonne, la **part** de valeurs manquantes dans le lot **moins** la part dans la "
                "référence : Series `manquants` (positive si le lot est plus troué).\n"
                "2. Pour chaque variable catégorielle, les modalités présentes dans le lot mais **jamais vues** dans la "
                "référence : dictionnaire `nouvelles` (colonne → liste triée des modalités), sans les colonnes qui "
                "n'en ont pas.")

    def consigne(self, ctx):
        return "`manquants` : Series colonne → écart de part manquante ; `nouvelles` : dict colonne → liste triée."

    def cellule_initiale(self, ctx):
        return code("manquants = ...", "nouvelles = {}", "")

    def indices(self, ctx):
        return ["`df.isna().mean()` donne la part de manquants par colonne ; deux Series s'alignent sur leurs noms.",
                "Pour une colonne `c` : `sorted(set(lot[c].dropna()) - set(reference[c].dropna()))`, gardé seulement "
                "s'il n'est pas vide."]

    def solution(self, ctx):
        return code("manquants = lot.isna().mean() - reference.isna().mean()", "nouvelles = {}",
                    "for c in colonnes_cat:",
                    "    n = sorted(set(lot[c].dropna()) - set(reference[c].dropna()))",
                    "    if n:", "        nouvelles[c] = n",
                    "manquants.sort_values(ascending=False).head()")

    def fausse(self, ctx):
        return code("manquants = lot.isna().sum() - reference.isna().sum()", "nouvelles = {}")

    def verifier(self, ctx, noyau):
        attendu_m, attendu_n = qualite_ref(ctx)
        m, err = lire_ou_echec(noyau, "manquants")
        if err:
            return err
        r = comparer_series(m, attendu_m, "`manquants`", rel=1e-6)
        if not r.ok:
            return Verdict.echec(r.message + " Comparez des **parts** (`mean`), pas des nombres : le lot et la "
                                 "référence n'ont pas la même taille.")
        n, err = lire_ou_echec(noyau, "nouvelles")
        if err:
            return err
        if not isinstance(n, dict):
            return Verdict.echec("`nouvelles` doit être un dictionnaire colonne → liste de modalités.")
        if {str(k) for k in n} != set(attendu_n):
            manque = set(attendu_n) - {str(k) for k in n}
            return Verdict.echec(("Il manque des colonnes dans `nouvelles` : " + ", ".join(sorted(manque)) + "."
                                  if manque else "`nouvelles` contient des colonnes sans modalité nouvelle."))
        for c, mods in attendu_n.items():
            rr = comparer_ensemble(n[c], mods, f"la liste de `{c}`")
            if not rr.ok:
                return rr
        pire = attendu_m.idxmax()
        return Verdict.reussite(f"Contrôle fait : `{pire}` a {fmt(100 * attendu_m.max(), 1)} points de manquants en "
                                "plus" + (f", et {len(attendu_n)} colonne(s) ont des modalités inconnues." if attendu_n
                                          else "."), resultat={"pire": pire})

    def bilan(self, ctx):
        sc = scenario(ctx)
        txt = f"Le lot a des trous nouveaux dans `{sc['trouee']}`"
        if sc["nouvelle"]:
            txt += f" et une modalité jamais vue dans `{sc['nouvelle']}` (« {NOUVELLE_MODALITE} »)"
        return (txt + ". Le pipeline ne plantera pas (imputation, `handle_unknown='ignore'`), mais il prédira à "
                "l'aveugle sur ces lignes : un problème de qualité se corrige à la source (le formulaire, l'export), "
                "pas dans le modèle.")


# ---------------------------------------------------------------------------
def ks_ref(ctx) -> pd.Series:
    ref = reference(ctx)
    L, _ = lot(ctx)
    return pd.Series({c: float(ks_2samp(ref[c].dropna(), L[c].dropna()).pvalue) for c in ctx.num})


class KS(Mission):
    id, chapitre, titre = "prod.ks", S, "Quelles variables ont dérivé ?"
    competences = ("prod.ks",)

    def disponible(self, ctx):
        return disponible_prod(ctx)

    def fournies(self, ctx):
        return fournir_lot(ctx)

    def enonce(self, ctx):
        return (INTRO + "\n\nDeuxième contrôle, la **dérive** : la distribution d'une variable a-t-elle changé ? Le test "
                "de **Kolmogorov-Smirnov** compare deux échantillons ; une p-valeur sous 0,05 signale une différence "
                "peu compatible avec le hasard.\n\n"
                "1. Pour chaque variable numérique, la p-valeur de `ks_2samp` entre la référence et le lot (sans les "
                "valeurs manquantes) : Series `p_valeurs`.\n"
                "2. La liste `derivees` des variables dont la p-valeur est **inférieure à 0,05**.")

    def consigne(self, ctx):
        return "`p_valeurs` : Series variable → p-valeur ; `derivees` : liste de noms."

    def cellule_initiale(self, ctx):
        return code("from scipy.stats import ks_2samp", "", "p_valeurs = ...", "derivees = ...", "")

    def indices(self, ctx):
        return ["`ks_2samp(a, b).pvalue` ; retirez les trous avec `.dropna()` sinon le test renvoie NaN.",
                "`p_valeurs = pd.Series({c: ks_2samp(reference[c].dropna(), lot[c].dropna()).pvalue for c in colonnes_num})` ; "
                "`derivees = list(p_valeurs[p_valeurs < 0.05].index)`"]

    def solution(self, ctx):
        return code("from scipy.stats import ks_2samp",
                    "p_valeurs = pd.Series({c: ks_2samp(reference[c].dropna(), lot[c].dropna()).pvalue for c in colonnes_num})",
                    "derivees = list(p_valeurs[p_valeurs < 0.05].index)", "p_valeurs.sort_values()")

    def fausse(self, ctx):
        return code("from scipy.stats import ks_2samp",
                    "p_valeurs = pd.Series({c: ks_2samp(reference[c].dropna(), lot[c].dropna()).statistic for c in colonnes_num})",
                    "derivees = list(p_valeurs[p_valeurs > 0.05].index)")

    def verifier(self, ctx, noyau):
        attendu = ks_ref(ctx)
        p, err = lire_ou_echec(noyau, "p_valeurs")
        if err:
            return err
        s = p if isinstance(p, pd.Series) else (pd.Series(p) if isinstance(p, dict) else None)
        if s is not None and s.isna().any():
            return Verdict.echec("Des p-valeurs valent NaN : retirez les valeurs manquantes avant le test (`dropna`).")
        r = comparer_series(p, attendu, "`p_valeurs`", rel=1e-4)
        if not r.ok:
            return Verdict.echec(r.message + " Gardez la **p-valeur** (`.pvalue`), pas la statistique du test.")
        d, err = lire_ou_echec(noyau, "derivees")
        if err:
            return err
        rd = comparer_ensemble(d, list(attendu[attendu < SEUIL_P].index), "`derivees`")
        if not rd.ok:
            return Verdict.echec(rd.message + " Une dérive, c'est une p-valeur **inférieure** à 0,05.")
        n = int((attendu < SEUIL_P).sum())
        return Verdict.reussite(f"{n} variable(s) en dérive sur {len(attendu)}.",
                                resultat={"derivees": list(attendu[attendu < SEUIL_P].index)})

    def bilan(self, ctx):
        sc = scenario(ctx)
        p = ks_ref(ctx)
        vraies = [v for v in (sc["decalee"], sc["etalee"]) if v]
        fausses = [c for c in p[p < SEUIL_P].index if c not in vraies]
        txt = (f"Le jeu avait décalé `{sc['decalee']}`" + (f" et étalé `{sc['etalee']}`" if sc["etalee"] else "") + ". ")
        if fausses:
            txt += (f"{', '.join(f'`{c}`' for c in fausses)} ressort aussi sans avoir été modifiée : avec un seuil de "
                    "5 % et beaucoup de variables, de fausses alertes sont attendues. ")
        return txt + ("Sur de gros volumes, KS signale des écarts minuscules sans importance : on le complète par une "
                      "mesure de l'**ampleur** du changement, comme le PSI.")


# ---------------------------------------------------------------------------
def psi_ref(reference_s: pd.Series, courant: pd.Series, n_bins: int = 10) -> float:
    r = reference_s.dropna().astype(float)
    c = courant.dropna().astype(float)
    bords = np.unique(np.quantile(r, np.linspace(0, 1, n_bins + 1)))
    bords[0], bords[-1] = -np.inf, np.inf
    p = np.histogram(r, bords)[0] / len(r)
    q = np.histogram(c, bords)[0] / len(c)
    p, q = np.clip(p, 1e-4, None), np.clip(q, 1e-4, None)
    return float(np.sum((q - p) * np.log(q / p)))


def psis(ctx) -> pd.Series:
    ref = reference(ctx)
    L, _ = lot(ctx)
    return pd.Series({c: psi_ref(ref[c], L[c]) for c in ctx.num})


CODE_PSI = (
    "def psi(reference, courant, n_bins=10):\n"
    "    r, c = reference.dropna(), courant.dropna()\n"
    "    bords = np.unique(np.quantile(r, np.linspace(0, 1, n_bins + 1)))\n"
    "    bords[0], bords[-1] = -np.inf, np.inf\n"
    "    p = np.histogram(r, bords)[0] / len(r)\n"
    "    q = np.histogram(c, bords)[0] / len(c)\n"
    "    p, q = np.clip(p, 1e-4, None), np.clip(q, 1e-4, None)\n"
    "    return float(np.sum((q - p) * np.log(q / p)))")


class PSI(Mission):
    id, chapitre, titre = "prod.psi", S, "Mesurer l'ampleur : le PSI"
    competences = ("prod.psi", "np.vectorisation")

    def disponible(self, ctx):
        return disponible_prod(ctx)

    def fournies(self, ctx):
        return fournir_lot(ctx)

    def enonce(self, ctx):
        return ("Le test KS dit **si** une variable a bougé, pas **de combien**. L'indice de stabilité de population "
                "(**PSI**), très utilisé en banque et en assurance, mesure l'ampleur :\n\n"
                "1. découpez la référence en 10 tranches de même effectif (déciles) ; ouvrez la première et la "
                "dernière tranche vers −∞ et +∞ pour accueillir les valeurs nouvelles ;\n"
                "2. calculez la part `p` de la référence et la part `q` du lot dans chaque tranche (sans les trous), "
                "en remplaçant les parts nulles par 0,0001 ;\n"
                "3. PSI = Σ (q − p) × ln(q / p).\n\n"
                "Écrivez la fonction `psi(reference, courant, n_bins=10)` (deux Series), calculez-la pour chaque "
                "variable numérique (Series `psi_valeurs`) et listez dans `alertes` les variables au **PSI supérieur "
                "à 0,2** (seuil usuel d'un changement important).")

    def consigne(self, ctx):
        return "La fonction `psi`, la Series `psi_valeurs` et la liste `alertes`. Le jeu essaie aussi votre fonction."

    def cellule_initiale(self, ctx):
        return code("def psi(reference, courant, n_bins=10):", "    ...", "", "psi_valeurs = ...", "alertes = ...", "")

    def indices(self, ctx):
        return ["Les bords : `np.quantile(r, np.linspace(0, 1, n_bins + 1))`, passés dans `np.unique` (une variable "
                "à peu de valeurs a des déciles répétés). `np.histogram(valeurs, bords)[0]` compte les valeurs par "
                "tranche.",
                "Lecture usuelle : PSI < 0,1 stable ; 0,1 à 0,2 à surveiller ; > 0,2 changement important.",
                "```\n" + CODE_PSI + "\n```"]

    def solution(self, ctx):
        return code(CODE_PSI, "", "psi_valeurs = pd.Series({c: psi(reference[c], lot[c]) for c in colonnes_num})",
                    "alertes = list(psi_valeurs[psi_valeurs > 0.2].index)", "psi_valeurs.sort_values(ascending=False)")

    def fausse(self, ctx):
        return code(CODE_PSI.replace("np.log(q / p)", "np.log(p / q)").replace("(q - p)", "(q + p)"), "",
                    "psi_valeurs = pd.Series({c: psi(reference[c], lot[c]) for c in colonnes_num})",
                    "alertes = list(psi_valeurs[psi_valeurs > 0.2].index)")

    def verifier(self, ctx, noyau):
        if not fonction_definie(noyau, "psi"):
            return Verdict.echec("La fonction `psi` n'est pas définie (`def psi(reference, courant, n_bins=10): ...`).")
        ref = reference(ctx)
        L, _ = lot(ctx)
        # la fonction, essayée par le jeu sur une variable décalée et sur une variable inchangée
        sc = scenario(ctx)
        essais = [sc["decalee"]] + [c for c in ctx.num if c != sc["decalee"]][:1]
        for c in essais:
            try:
                v = noyau.evaluer("psi(_r, _c)", _r=ref[c], _c=L[c])
            except ObjetNonTransmis:
                raise  # M-NO-06 : l'essai n'est pas compté (R-NO-10)
            except Exception as exc:  # noqa: BLE001
                return Verdict.echec(f"Votre fonction `psi` lève une erreur sur `{c}`.", erreur=erreur_de(exc))
            r = comparer_nombre(v, psi_ref(ref[c], L[c]), f"le PSI de `{c}`", rel=1e-4, abs_=1e-6)
            if not r.ok:
                return Verdict.echec(r.message + " Relisez la formule : Σ (q − p) × ln(q / p), parts nulles remplacées "
                                     "par 0,0001, bords extrêmes ouverts.")
        attendu = psis(ctx)
        pv, err = lire_ou_echec(noyau, "psi_valeurs")
        if err:
            return err
        r = comparer_series(pv, attendu, "`psi_valeurs`", rel=1e-4)
        if not r.ok:
            return r
        a, err = lire_ou_echec(noyau, "alertes")
        if err:
            return err
        ra = comparer_ensemble(a, list(attendu[attendu > SEUIL_PSI].index), "`alertes`")
        if not ra.ok:
            return ra
        return Verdict.reussite(f"PSI le plus fort : `{attendu.idxmax()}` ({fmt(attendu.max(), 3)}).",
                                resultat={"alertes": list(attendu[attendu > SEUIL_PSI].index)})

    def bilan(self, ctx):
        p = psis(ctx)
        sc = scenario(ctx)
        return (f"`{sc['decalee']}` : PSI {fmt(p[sc['decalee']], 3)}"
                + (f" ; `{sc['etalee']}` : {fmt(p[sc['etalee']], 3)}" if sc["etalee"] else "")
                + ". Le PSI ne dépend pas de la taille du lot comme une p-valeur : il se compare d'un mois sur l'autre "
                "et se prête bien à un seuil d'alerte métier. Evidently calcule KS, PSI et d'autres distances dans "
                "son `DataDriftPreset`.")


# ---------------------------------------------------------------------------
def code_moyenne_pred(ctx, pred: str) -> str:
    if ctx.regression:
        return f"float(np.mean({pred}))"
    return f"float(np.mean({pred} == {(1 if ctx.tache.binaire else classe_reference(ctx))!r}))"


def moyenne_pred(ctx, pred) -> float:
    pred = np.asarray(pred)
    if ctx.regression:
        return float(np.mean(pred))
    return float(np.mean(pred == (1 if ctx.tache.binaire else classe_reference(ctx))))


def prediction_ref(ctx) -> dict:
    if "prod_prediction" not in ctx.cache:
        modele = pipeline_final(ctx)
        _, X_test, _, y_test = ctx.decoupage
        L, y = lot(ctx)
        cle = ctx.metrique()["cle"]
        pt, pl = modele.predict(X_test), modele.predict(L)
        ctx.cache["prod_prediction"] = {
            "moyennes": {"test": moyenne_pred(ctx, pt), "lot": moyenne_pred(ctx, pl)},
            "perf": {"test": ctx.mesures(y_test, pt)[cle], "lot": ctx.mesures(y, pl)[cle]}}
    return ctx.cache["prod_prediction"]


class Prediction(Mission):
    id, chapitre, titre = "prod.prediction", S, "Le modèle se trompe-t-il davantage ?"
    competences = ("prod.prediction",)

    def disponible(self, ctx):
        return disponible_prod(ctx)

    def fournies(self, ctx):
        _, X_test, _, y_test = ctx.decoupage
        return fournir_lot(ctx, avec_cible=True) | {
            "modele": (pipeline_final(ctx), "le pipeline en production (entraîné sur la référence)"),
            "X_test": (X_test, "le test d'origine"), "y_test": (y_test, "sa cible")}

    def quoi(self, ctx):
        if ctx.regression:
            return "la **moyenne des prédictions**"
        return f"la **part des prédictions égales à `{1 if ctx.tache.binaire else classe_reference(ctx)!r}`**"

    def enonce(self, ctx):
        m = ctx.metrique()
        return ("Un mois plus tard, la vraie cible du lot est connue (`y_lot`). Deux questions : les **prédictions** "
                "ont-elles changé (dérive de la prédiction, visible tout de suite) ? Et le modèle est-il devenu **moins "
                "bon** (visible seulement quand la vérité arrive) ?\n\n"
                f"1. `moyennes = {{'test': …, 'lot': …}}` : {self.quoi(ctx)} du `modele` sur `X_test` puis sur `lot`.\n"
                f"2. `perf = {{'test': …, 'lot': …}}` : la **{m['nom']}** sur chacun des deux jeux.")

    def consigne(self, ctx):
        return "Deux dictionnaires `moyennes` et `perf`, chacun avec les clés 'test' et 'lot'."

    def cellule_initiale(self, ctx):
        imp = ("from sklearn.metrics import mean_absolute_error" if ctx.regression else "from sklearn.metrics import f1_score")
        return code(imp, "", "pred_test = modele.predict(X_test)", "pred_lot = modele.predict(lot)", "",
                    "moyennes = {'test': ..., 'lot': ...}", "perf = {'test': ..., 'lot': ...}", "")

    def code_metrique(self, ctx, y, pred):
        if ctx.regression:
            return f"mean_absolute_error({y}, {pred})"
        moy = "" if ctx.tache.binaire else ", average='macro'"
        return f"f1_score({y}, {pred}{moy})"

    def indices(self, ctx):
        return [f"`moyennes['test'] = {code_moyenne_pred(ctx, 'pred_test')}`",
                f"`perf['lot'] = {self.code_metrique(ctx, 'y_lot', 'pred_lot')}`"]

    def solution(self, ctx):
        imp = ("from sklearn.metrics import mean_absolute_error" if ctx.regression else "from sklearn.metrics import f1_score")
        return code(imp, "pred_test = modele.predict(X_test)", "pred_lot = modele.predict(lot)",
                    f"moyennes = {{'test': {code_moyenne_pred(ctx, 'pred_test')}, 'lot': {code_moyenne_pred(ctx, 'pred_lot')}}}",
                    f"perf = {{'test': {self.code_metrique(ctx, 'y_test', 'pred_test')}, "
                    f"'lot': {self.code_metrique(ctx, 'y_lot', 'pred_lot')}}}", "moyennes, perf")

    def fausse(self, ctx):
        imp = ("from sklearn.metrics import mean_absolute_error" if ctx.regression else "from sklearn.metrics import f1_score")
        return code(imp, "pred_test = modele.predict(X_test)", "pred_lot = modele.predict(lot)",
                    f"moyennes = {{'test': {code_moyenne_pred(ctx, 'pred_test')}, 'lot': {code_moyenne_pred(ctx, 'pred_test')}}}",
                    f"perf = {{'test': {self.code_metrique(ctx, 'y_test', 'pred_test')}, "
                    f"'lot': {self.code_metrique(ctx, 'y_test', 'pred_test')}}}")

    def verifier(self, ctx, noyau):
        ref = prediction_ref(ctx)
        m, err = lire_ou_echec(noyau, "moyennes")
        if err:
            return err
        r = comparer_dict_nombres(m, ref["moyennes"], "moyennes", rel=1e-6)
        if not r.ok:
            return r
        p, err = lire_ou_echec(noyau, "perf")
        if err:
            return err
        r2 = comparer_dict_nombres(p, ref["perf"], "perf", rel=1e-6)
        if not r2.ok:
            r2.message += " La performance du lot se calcule avec `y_lot` et les prédictions sur `lot`."
            return r2
        return Verdict.reussite("Dérive de la prédiction et performance mesurées.", r.details + r2.details,
                                resultat=ref)

    def bilan(self, ctx):
        ref = prediction_ref(ctx)
        m = ctx.metrique()
        t, l = ref["perf"]["test"], ref["perf"]["lot"]
        pire = l > t if m["plus_petit"] else l < t
        return (f"{m['nom']} : {fmt(t, 4)} sur le test, {fmt(l, 4)} sur le lot : le modèle "
                + ("s'est **dégradé**" if pire else "a tenu") + ". La dérive de la prédiction ("
                f"{fmt(ref['moyennes']['test'], 3)} → {fmt(ref['moyennes']['lot'], 3)}) se voit le jour même ; la "
                "dégradation, seulement quand la vérité arrive. C'est pourquoi on surveille les deux.")


# ---------------------------------------------------------------------------
def controle_ref(ctx, df: pd.DataFrame) -> dict:
    ref = reference(ctx)
    manq = float(df.isna().mean().max())
    pv = [ks_2samp(ref[c].dropna(), df[c].dropna()).pvalue for c in ctx.num]
    part = float(np.mean([p < SEUIL_P for p in pv])) if pv else 0.0
    nouvelles = any(set(df[c].dropna().astype(str)) - set(ref[c].dropna().astype(str)) for c in ctx.cat)
    d = {"manquants_ok": manq <= SEUIL_MANQUANTS, "derive_ok": part <= SEUIL_PART_DERIVE, "modalites_ok": not nouvelles}
    d["valide"] = all(d.values())
    return d


CODE_CONTROLE = (
    "def controler(df):\n"
    "    manquants_ok = df.isna().mean().max() <= 0.10\n"
    "    p = [ks_2samp(reference[c].dropna(), df[c].dropna()).pvalue for c in colonnes_num]\n"
    "    derive_ok = np.mean([x < 0.05 for x in p]) <= 0.3 if p else True\n"
    "    modalites_ok = not any(set(df[c].dropna()) - set(reference[c].dropna()) for c in colonnes_cat)\n"
    "    return {'manquants_ok': bool(manquants_ok), 'derive_ok': bool(derive_ok), 'modalites_ok': bool(modalites_ok),\n"
    "            'valide': bool(manquants_ok and derive_ok and modalites_ok)}")


class Tests(Mission):
    id, chapitre, titre = "prod.tests", S, "Automatiser les contrôles"
    competences = ("prod.tests", "pipe.api")

    def disponible(self, ctx):
        return disponible_prod(ctx)

    def fournies(self, ctx):
        _, X_test, _, _ = ctx.decoupage
        return fournir_lot(ctx) | {"X_test": (X_test, "un lot sain : le test d'origine")}

    def enonce(self, ctx):
        return ("Faire ces contrôles à la main chaque mois ne tiendra pas. Écrivez une **suite de tests** (l'équivalent "
                "des `TestSuite` d'Evidently) : une fonction `controler(df)` qui compare un lot à `reference` et renvoie "
                "un dictionnaire de booléens :\n\n"
                "- `manquants_ok` : aucune colonne n'a plus de **10 %** de valeurs manquantes ;\n"
                "- `derive_ok` : au plus **30 %** des variables numériques ont une p-valeur KS **inférieure à 0,05** ;\n"
                "- `modalites_ok` : aucune variable catégorielle n'a de modalité jamais vue dans la référence ;\n"
                "- `valide` : les trois à la fois.\n\n"
                "Le jeu l'essaiera sur un lot sain (`X_test`) et sur le lot du mois.")

    def consigne(self, ctx):
        return "La fonction `controler(df)` ; le jeu l'appelle sur `X_test` et sur `lot`."

    def cellule_initiale(self, ctx):
        return code("from scipy.stats import ks_2samp", "", "def controler(df):", "    ...", "",
                    "controler(X_test), controler(lot)", "")

    def indices(self, ctx):
        return ["Une colonne sans valeur nouvelle donne un ensemble vide, qui est « faux » : `any(...)` sur la liste des "
                "ensembles dit si au moins une colonne en a.",
                "Renvoyez de vrais booléens Python (`bool(...)`) : c'est ce qu'un outil d'alerte attend.",
                "```\n" + CODE_CONTROLE + "\n```"]

    def solution(self, ctx):
        return code("from scipy.stats import ks_2samp", CODE_CONTROLE, "", "controler(X_test), controler(lot)")

    def fausse(self, ctx):
        return code("from scipy.stats import ks_2samp", CODE_CONTROLE.replace("x < 0.05", "x > 0.05"), "")

    def verifier(self, ctx, noyau):
        if not fonction_definie(noyau, "controler"):
            return Verdict.echec("La fonction `controler(df)` n'est pas définie.")
        _, X_test, _, _ = ctx.decoupage
        L, _ = lot(ctx)
        details = []
        for nom, df in (("le lot sain (X_test)", X_test), ("le lot du mois", L)):
            try:
                obtenu = noyau.evaluer("controler(_df)", _df=df)
            except ObjetNonTransmis:
                raise  # M-NO-06 : l'essai n'est pas compté (R-NO-10)
            except Exception as exc:  # noqa: BLE001
                return Verdict.echec(f"`controler` lève une erreur sur {nom}.", erreur=erreur_de(exc))
            if not isinstance(obtenu, dict):
                return Verdict.echec(f"`controler` doit renvoyer un dictionnaire ; reçu : {type(obtenu).__name__}.")
            attendu = controle_ref(ctx, df)
            for cle, val in attendu.items():
                o = obtenu.get(cle, "absent")
                if o == "absent":
                    return Verdict.echec(f"La clé « {cle} » manque dans le dictionnaire renvoyé.")
                if bool(o) != val:
                    return Verdict.echec(f"Sur {nom}, « {cle} » vaut {o} alors que le contrôle donne {val}.", details)
                details.append(f"✓ {nom} : {cle} = {val}")
        return Verdict.reussite("Suite de tests correcte : le lot sain passe, le lot du mois est bloqué."
                                if not controle_ref(ctx, L)["valide"] else "Suite de tests correcte.", details)

    def bilan(self, ctx):
        L, _ = lot(ctx)
        d = controle_ref(ctx, L)
        echecs = [k for k, v in d.items() if not v and k != "valide"]
        return (f"Le lot du mois échoue sur : {', '.join(echecs) or 'rien'}. Une telle fonction se branche dans le "
                "flux de production : lot bloqué → alerte → enquête, avant que les prédictions ne partent chez le "
                "client. Les seuils (10 %, 30 %) sont des décisions **métier**, à écrire noir sur blanc.")


# ---------------------------------------------------------------------------
def moities(ctx):
    L, y = lot(ctx)
    k = len(L) // 2
    return L.iloc[:k], y.iloc[:k], L.iloc[k:], y.iloc[k:]


def reentrainement_ref(ctx) -> dict:
    if "prod_reentrainement" not in ctx.cache:
        X_train, _, y_train, _ = ctx.decoupage
        La, ya, Lb, yb = moities(ctx)
        cle = ctx.metrique()["cle"]
        ancien = pipeline_final(ctx)
        nouveau = clone(ctx.pipeline_reference()).fit(pd.concat([X_train, La]), pd.concat([y_train, ya]))
        s = {"ancien": ctx.mesures(yb, ancien.predict(Lb))[cle], "nouveau": ctx.mesures(yb, nouveau.predict(Lb))[cle]}
        mieux = s["nouveau"] < s["ancien"] if ctx.metrique()["plus_petit"] else s["nouveau"] > s["ancien"]
        ctx.cache["prod_reentrainement"] = {"scores": s, "promouvoir": bool(mieux)}
    return ctx.cache["prod_reentrainement"]


class Reentrainement(Mission):
    id, chapitre, titre = "prod.reentrainement", S, "Réentraîner, puis promouvoir ?"
    competences = ("prod.reentrainement", "pipe.pipeline")

    def disponible(self, ctx):
        return disponible_prod(ctx)

    def fournies(self, ctx):
        X_train, _, y_train, _ = ctx.decoupage
        La, ya, Lb, yb = moities(ctx)
        return {"X_train": (X_train, "la référence"), "y_train": (y_train, "sa cible"),
                "lot_a": (La, "première moitié du lot, étiquetée"), "y_a": (ya, "sa cible"),
                "lot_b": (Lb, "seconde moitié du lot : sert à juger"), "y_b": (yb, "sa cible"),
                "modele": (pipeline_final(ctx), "le modèle en production"),
                "pipeline_ref": (ctx.pipeline_reference(), "le même pipeline, non entraîné")}

    def enonce(self, ctx):
        m = ctx.metrique()
        return ("Le lot a dérivé. On réentraîne, mais **on ne remplace pas un modèle en production sans preuve** : le "
                "candidat doit battre le modèle actuel sur des données qu'aucun des deux n'a vues.\n\n"
                "1. Entraînez une copie de `pipeline_ref` (`clone`) sur la référence **plus** `lot_a` (et leurs cibles).\n"
                f"2. Comparez les deux modèles sur `lot_b` avec la **{m['nom']}** : `scores = {{'ancien': …, "
                "'nouveau': …}}`.\n"
                f"3. `promouvoir` : `True` si le nouveau fait mieux ({'plus petit' if m['plus_petit'] else 'plus grand'} "
                "est meilleur), sinon `False`.")

    def consigne(self, ctx):
        return "`scores` (clés 'ancien' et 'nouveau') et le booléen `promouvoir`."

    def cellule_initiale(self, ctx):
        return code("from sklearn.base import clone", "", "nouveau = ...", "scores = {'ancien': ..., 'nouveau': ...}",
                    "promouvoir = ...", "")

    def code_metrique(self, ctx, pred):
        return Prediction().code_metrique(ctx, "y_b", pred)

    def imp(self, ctx):
        return "from sklearn.metrics import mean_absolute_error" if ctx.regression else "from sklearn.metrics import f1_score"

    def indices(self, ctx):
        signe = "<" if ctx.metrique()["plus_petit"] else ">"
        return ["`pd.concat([X_train, lot_a])` empile les lignes ; faites de même pour les cibles.",
                f"`nouveau = clone(pipeline_ref).fit(pd.concat([X_train, lot_a]), pd.concat([y_train, y_a]))` ; "
                f"`promouvoir = scores['nouveau'] {signe} scores['ancien']`"]

    def solution(self, ctx):
        signe = "<" if ctx.metrique()["plus_petit"] else ">"
        return code("from sklearn.base import clone", self.imp(ctx),
                    "nouveau = clone(pipeline_ref).fit(pd.concat([X_train, lot_a]), pd.concat([y_train, y_a]))",
                    f"scores = {{'ancien': {self.code_metrique(ctx, 'modele.predict(lot_b)')},",
                    f"          'nouveau': {self.code_metrique(ctx, 'nouveau.predict(lot_b)')}}}",
                    f"promouvoir = bool(scores['nouveau'] {signe} scores['ancien'])", "scores, promouvoir")

    def fausse(self, ctx):
        return code("from sklearn.base import clone", self.imp(ctx),
                    "nouveau = clone(pipeline_ref).fit(pd.concat([X_train, lot_a, lot_b]), pd.concat([y_train, y_a, y_b]))",
                    f"scores = {{'ancien': {self.code_metrique(ctx, 'modele.predict(lot_b)')},",
                    f"          'nouveau': {self.code_metrique(ctx, 'nouveau.predict(lot_b)')}}}",
                    "promouvoir = True")

    def verifier(self, ctx, noyau):
        ref = reentrainement_ref(ctx)
        s, err = lire_ou_echec(noyau, "scores")
        if err:
            return err
        r = comparer_dict_nombres(s, ref["scores"], "scores", rel=1e-6)
        if not r.ok:
            r.message += (" Le nouveau modèle s'entraîne sur la référence + `lot_a` seulement : `lot_b` sert à juger, il "
                          "ne doit pas être vu à l'entraînement.")
            return r
        p, err = lire_ou_echec(noyau, "promouvoir")
        if err:
            return err
        if not isinstance(p, (bool, np.bool_)):
            return Verdict.echec("`promouvoir` doit être un booléen (True ou False).")
        if bool(p) != ref["promouvoir"]:
            return Verdict.echec("La décision de promotion ne suit pas les scores : relisez le sens de la métrique.",
                                 r.details)
        return Verdict.reussite("Nouveau modèle promu." if ref["promouvoir"] else "Le modèle actuel reste en place.",
                                r.details, resultat=ref)

    def bilan(self, ctx):
        ref = reentrainement_ref(ctx)
        s = ref["scores"]
        return (f"{ctx.metrique()['nom']} sur `lot_b` : ancien {fmt(s['ancien'], 4)}, nouveau {fmt(s['nouveau'], 4)}. "
                + ("Le candidat est promu : dans un registre de modèles (MLflow), il passerait en « Production » et "
                   "l'ancien serait archivé, prêt à être restauré." if ref["promouvoir"] else
                   "Le candidat ne fait pas mieux : on garde l'actuel et on cherche la cause (souvent la qualité des "
                   "données) plutôt que de réentraîner à l'aveugle.")
                + " Réentraîner sur un lot dont la saisie est fautive, c'est apprendre l'erreur.")


# ---------------------------------------------------------------------------
class Boucle(Mission):
    id, chapitre, titre = "prod.boucle", S, "La boucle MLOps devant la direction"
    competences = ("prod.boucle", "metier.limites")
    type = "decision"
    demandeur = "jury"

    def disponible(self, ctx):
        return disponible_prod(ctx)

    def enonce(self, ctx):
        sc = scenario(ctx)
        return ("La direction technique veut comprendre comment le modèle sera tenu dans la durée. Ce mois-ci, la "
                f"variable `{sc['decalee']}` a dérivé après un changement de formulaire, et la performance a baissé. "
                "Répondez à ses questions.")

    def questions(self, ctx):
        b1 = "Corriger la saisie à la source, puis vérifier que les données reviennent à la normale"
        q1 = q_choix("cause", "« La dérive vient d'un formulaire modifié. Que faites-vous en premier ? »",
                     [b1, "Réentraîner tout de suite sur le lot du mois", "Rien : le pipeline gère les valeurs nouvelles"])
        b2 = "La dérive des données : elle se voit le jour même, sans attendre la vraie cible"
        q2 = q_choix("alerte", "« Quel signal pouvons-nous surveiller sans attendre de connaître la vraie cible ? »",
                     [b2, "La performance du modèle", "Le nombre de lignes traitées par jour, et rien d'autre"])
        b3 = "Pour savoir exactement sur quelles données chaque version du modèle a été entraînée, et pouvoir revenir en arrière"
        q3 = q_choix("dvc", "« Pourquoi versionner les données (DVC) en plus du code (git) ? »",
                     [b3, "Pour que les fichiers prennent moins de place", "Parce que git refuse les fichiers CSV"])
        b4 = "Il passe en production seulement s'il bat l'actuel sur des données que ni l'un ni l'autre n'a vues"
        q4 = q_choix("registre", "« Un modèle réentraîné passe-t-il automatiquement en production ? »",
                     [b4, "Oui : un modèle plus récent est toujours meilleur",
                      "Oui, si son score d'entraînement est meilleur"])
        b5 = "La relation entre variables et cible a changé : il faut réentraîner sur des données récentes"
        q5 = q_choix("concept", "« Et si les variables ne bougeaient pas mais que la performance chutait quand même ? »",
                     [b5, "C'est impossible : sans dérive des données, le modèle ne peut pas se dégrader",
                      "Il faut ajouter des arbres à la forêt"])
        return [(q1, b1), (q2, b2), (q3, b3), (q4, b4), (q5, b5)]

    def formulaire(self, ctx, resultats=None):
        return [q for q, _ in self.questions(ctx)]

    def solution(self, ctx):
        return {q["id"]: bon for q, bon in self.questions(ctx)}

    def fausse(self, ctx):
        return {q["id"]: next(o for o in q["options"] if o != bon) for q, bon in self.questions(ctx)}

    def verifier_decision(self, ctx, reponses, resultats=None):
        return noter_questions(self.questions(ctx), reponses, seuil=4)

    def bilan(self, ctx):
        return ("La boucle : **surveiller** (qualité, dérive, prédictions) → **diagnostiquer** (source ou monde qui "
                "change ?) → **réentraîner** sur des données versionnées → **comparer** au modèle en place → "
                "**promouvoir** par le registre, avec retour arrière possible. Dérive des données (*data drift*) et "
                "changement de la relation (*concept drift*) ne se soignent pas pareil.")


def prechauffer(ctx) -> None:
    if disponible_prod(ctx) is None:
        for f in (ks_ref, psis, prediction_ref, reentrainement_ref):
            f(ctx)


MISSIONS = [Qualite(), KS(), PSI(), Prediction(), Tests(), Reentrainement(), Boucle()]
