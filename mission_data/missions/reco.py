"""Recommandation (notebook 013).

Un fichier client contient rarement des notes « utilisateur × élément ». Le jeu en fabrique : 60 lignes du
fichier deviennent un **catalogue**, et 200 utilisateurs simulés les notent de 1 à 5 selon leurs goûts pour les
variables numériques de ces lignes. Le filtrage par contenu peut donc s'appuyer sur les vraies variables du
fichier, et le filtrage collaboratif doit retrouver ces goûts à partir des seules notes.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.decomposition import TruncatedSVD
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.preprocessing import StandardScaler

from ..noyau import ObjetNonTransmis
from ..verif import (Verdict, comparer_dict_nombres, comparer_ensemble, comparer_nombre, comparer_tableau, erreur_de,
                     nombre)
from .base import Mission, code, fonction_definie, lire_ou_echec, q_choix
from .outils import fmt
from .semaine1 import noter_questions

S = "reco"
N_ELEMENTS = 60
N_UTILISATEURS = 200
PART_NOTEE = 0.4
SEUIL = 4
K = 10
FACTEURS = [2, 3, 5, 8, 10, 15]


# ---------------------------------------------------------------------------
# Le catalogue et les notes
# ---------------------------------------------------------------------------
def disponible_reco(ctx) -> str | None:
    if len(ctx.num) < 2:
        return "il faut au moins deux variables numériques pour décrire les éléments du catalogue"
    if len(ctx.propre) < N_ELEMENTS:
        return f"il faut au moins {N_ELEMENTS} lignes pour former un catalogue"
    return None


def catalogue(ctx) -> pd.DataFrame:
    if "rc_catalogue" not in ctx.cache:
        ctx.cache["rc_catalogue"] = ctx.propre.sample(N_ELEMENTS, random_state=42).sort_index()
    return ctx.cache["rc_catalogue"]


def contenu(ctx) -> pd.DataFrame:
    """Description des éléments : variables numériques imputées et standardisées."""
    if "rc_contenu" not in ctx.cache:
        c = catalogue(ctx)[ctx.num]
        c = c.fillna(ctx.propre[ctx.num].median())
        ctx.cache["rc_contenu"] = pd.DataFrame(StandardScaler().fit_transform(c), index=c.index, columns=c.columns)
    return ctx.cache["rc_contenu"]


def elements(ctx) -> list:
    return [int(i) for i in catalogue(ctx).index]


def notes(ctx) -> dict:
    """Notes simulées, découpées par utilisateur : 70 % entraînement, 15 % validation, 15 % test."""
    if "rc_notes" in ctx.cache:
        return ctx.cache["rc_notes"]
    rng = np.random.default_rng(42)
    F = contenu(ctx).to_numpy()
    d = F.shape[1]
    W = rng.normal(0, 1, (N_UTILISATEURS, d))
    biais_e = rng.normal(0, 0.5, N_ELEMENTS)
    biais_u = rng.normal(0, 0.3, N_UTILISATEURS)
    score = W @ F.T / np.sqrt(d) + biais_e[None, :] + biais_u[:, None] + rng.normal(0, 0.5, (N_UTILISATEURS, N_ELEMENTS))
    note = np.clip(np.round(3 + 1.2 * score), 1, 5).astype(int)
    ids = elements(ctx)
    lignes = {"train": [], "val": [], "test": []}
    n_notes = int(PART_NOTEE * N_ELEMENTS)
    for u in range(N_UTILISATEURS):
        choisis = rng.choice(N_ELEMENTS, n_notes, replace=False)
        n_val = n_test = int(round(0.15 * n_notes))
        for j, e in enumerate(choisis):
            jeu = "val" if j < n_val else ("test" if j < n_val + n_test else "train")
            lignes[jeu].append((u, ids[e], int(note[u, e])))
    res = {k: pd.DataFrame(v, columns=["utilisateur", "element", "note"]).sort_values(["utilisateur", "element"])
           .reset_index(drop=True) for k, v in lignes.items()}
    ctx.cache["rc_notes"] = res
    return res


def matrice(ctx) -> pd.DataFrame:
    if "rc_R" not in ctx.cache:
        R = notes(ctx)["train"].pivot_table(index="utilisateur", columns="element", values="note")
        ctx.cache["rc_R"] = R.reindex(index=range(N_UTILISATEURS), columns=elements(ctx)).astype(float)
    return ctx.cache["rc_R"]


def centree(ctx) -> pd.DataFrame:
    R = matrice(ctx)
    return R.sub(R.mean(axis=1), axis=0).fillna(0.0)


# ---------------------------------------------------------------------------
# Évaluation (comme `evaluer_classement` dans le notebook 013)
# ---------------------------------------------------------------------------
def precision_at_k(recommandes, pertinents, k):
    return len(set(list(recommandes)[:k]) & set(pertinents)) / k


def recall_at_k(recommandes, pertinents, k):
    pertinents = set(pertinents)
    return len(set(list(recommandes)[:k]) & pertinents) / len(pertinents) if pertinents else 0.0


def ndcg_at_k(recommandes, pertinents, k):
    pertinents = set(pertinents)
    gains = [1.0 if e in pertinents else 0.0 for e in list(recommandes)[:k]]
    dcg = sum(g / np.log2(i + 2) for i, g in enumerate(gains))
    idcg = sum(1 / np.log2(i + 2) for i in range(min(len(pertinents), k)))
    return float(dcg / idcg) if idcg > 0 else 0.0


class Evaluateur:
    """Recommande les k meilleurs éléments non encore notés et mesure precision@k, recall@k et NDCG@k moyens.

    `scores` : tableau (utilisateurs × éléments), dans l'ordre des colonnes de R. Les utilisateurs sans élément
    pertinent (note ≥ 4) dans le jeu évalué sont ignorés.
    """

    def __init__(self, R: pd.DataFrame, jeu: pd.DataFrame, k: int = K, seuil: int = SEUIL):
        self.ids = list(R.columns)
        self.connu = R.notna().to_numpy()
        self.k = k
        p = jeu[jeu["note"] >= seuil]
        self.pertinents = {int(u): set(g["element"]) for u, g in p.groupby("utilisateur")}

    def recommander(self, scores, u: int, k: int | None = None) -> list:
        s = np.asarray(scores, dtype=float)[u].copy()
        s[self.connu[u]] = -np.inf
        return [self.ids[i] for i in np.argsort(-s, kind="stable")[: k or self.k]]

    def __call__(self, scores) -> dict:
        scores = np.asarray(scores, dtype=float)
        if scores.shape != self.connu.shape:
            raise ValueError(f"scores doit avoir la forme {self.connu.shape} (utilisateurs × éléments)")
        p, r, n = [], [], []
        for u, pert in self.pertinents.items():
            reco = self.recommander(scores, u)
            p.append(precision_at_k(reco, pert, self.k))
            r.append(recall_at_k(reco, pert, self.k))
            n.append(ndcg_at_k(reco, pert, self.k))
        return {"precision": float(np.mean(p)), "rappel": float(np.mean(r)), "ndcg": float(np.mean(n))}


def evaluateur(ctx, jeu: str = "val") -> Evaluateur:
    cle = f"rc_eval_{jeu}"
    if cle not in ctx.cache:
        ctx.cache[cle] = Evaluateur(matrice(ctx), notes(ctx)[jeu])
    return ctx.cache[cle]


def fournir_base(ctx) -> dict:
    return {"R": (matrice(ctx), "notes d'entraînement : utilisateurs × éléments, NaN si non noté"),
            "C": (centree(ctx), "R centrée par utilisateur, 0 là où il n'y a pas de note"),
            "evaluer": (evaluateur(ctx), "evaluer(scores) → precision@10, rappel@10, NDCG@10 sur la validation")}


AIDE_EVALUER = ("`evaluer(scores)` (fourni) prend un tableau de scores utilisateurs × éléments (dans l'ordre des colonnes "
                "de `R`), recommande à chacun ses 10 meilleurs éléments **non encore notés**, et mesure sur la "
                "**validation** precision@10, rappel@10 et NDCG@10 (un élément est pertinent si sa note cachée est ≥ 4). "
                "`evaluer.recommander(scores, u)` donne la liste recommandée à l'utilisateur `u`.")


# ---------------------------------------------------------------------------
class Matrice(Mission):
    id, chapitre, titre = "rc.matrice", S, "La matrice des notes"
    competences = ("rc.matrice", "pd.pivot")

    def disponible(self, ctx):
        return disponible_reco(ctx)

    def fournies(self, ctx):
        return {"notes_train": (notes(ctx)["train"], "notes d'entraînement : utilisateur, element, note"),
                "elements": (elements(ctx), "les éléments du catalogue, dans l'ordre"),
                "catalogue": (catalogue(ctx), "les lignes de votre fichier qui forment le catalogue")}

    def enonce(self, ctx):
        n = notes(ctx)
        return ("Le client veut un moteur de **suggestions**. Il a constitué un catalogue de "
                f"{N_ELEMENTS} éléments (des lignes de votre fichier, désignées par leur index : `catalogue`) et "
                f"recueilli les notes de {N_UTILISATEURS} utilisateurs, de 1 à 5. Une partie des notes est mise de côté "
                f"pour juger les systèmes : il en reste {len(n['train'])} pour apprendre, dans `notes_train`.\n\n"
                "1. `R` : la **matrice** utilisateurs × éléments (`pivot_table`), lignes = utilisateurs 0 à "
                f"{N_UTILISATEURS - 1}, colonnes = `elements` dans cet ordre, NaN là où il n'y a pas de note.\n"
                "2. `remplissage` : la part des cases de `R` qui ont une note.\n"
                "3. `C` : `R` **centrée par utilisateur** (on retire à chaque ligne sa moyenne, pour gommer les "
                "utilisateurs « généreux » ou « sévères »), puis 0 dans les cases vides.")

    def consigne(self, ctx):
        return "`R` et `C` : DataFrames utilisateurs × éléments ; `remplissage` : un nombre entre 0 et 1."

    def cellule_initiale(self, ctx):
        return code("R = ...", "remplissage = ...", "C = ...", "")

    def indices(self, ctx):
        return ["`notes_train.pivot_table(index='utilisateur', columns='element', values='note')`, puis "
                "`.reindex(index=range(200), columns=elements)` pour avoir toutes les lignes et colonnes.",
                "`R.notna().mean().mean()` (toutes les lignes ont autant de colonnes) ; "
                "`C = R.sub(R.mean(axis=1), axis=0).fillna(0)`"]

    def solution(self, ctx):
        return code("R = notes_train.pivot_table(index='utilisateur', columns='element', values='note')",
                    f"R = R.reindex(index=range({N_UTILISATEURS}), columns=elements)",
                    "remplissage = R.notna().mean().mean()", "C = R.sub(R.mean(axis=1), axis=0).fillna(0)",
                    "print(f'{remplissage:.1%} des cases sont remplies')")

    def fausse(self, ctx):
        return code("R = notes_train.pivot_table(index='utilisateur', columns='element', values='note')",
                    f"R = R.reindex(index=range({N_UTILISATEURS}), columns=elements).fillna(0)",
                    "remplissage = (R > 0).mean().mean()", "C = R - R.mean(axis=1).to_numpy()[:, None]")

    def verifier(self, ctx, noyau):
        R, err = lire_ou_echec(noyau, "R")
        if err:
            return err
        ref = matrice(ctx)
        if not isinstance(R, pd.DataFrame) or R.shape != ref.shape:
            return Verdict.echec(f"`R` doit être un DataFrame de forme {ref.shape} (utilisateurs × éléments).")
        if [int(c) for c in R.columns] != elements(ctx):
            return Verdict.echec("Les colonnes de `R` doivent être `elements`, dans cet ordre (`reindex`).")
        if not np.array_equal(R.isna().to_numpy(), ref.isna().to_numpy()):
            return Verdict.echec("`R` doit garder NaN là où il n'y a pas de note : une case vide n'est pas une note de 0.")
        v = comparer_tableau(R.to_numpy(dtype=float), ref.to_numpy(), "`R`")
        if not v.ok:
            return v
        r, err = lire_ou_echec(noyau, "remplissage")
        if err:
            return err
        v = comparer_nombre(r, float(ref.notna().mean().mean()), "`remplissage`", rel=1e-6)
        if not v.ok:
            return v
        C, err = lire_ou_echec(noyau, "C")
        if err:
            return err
        v = comparer_tableau(np.asarray(C, dtype=float), centree(ctx).to_numpy(), "`C`")
        if not v.ok:
            return Verdict.echec(v.message + " Retirez la moyenne de chaque utilisateur **calculée sur ses notes** "
                                 "(sans les cases vides), puis mettez 0 dans les cases vides.")
        return Verdict.reussite(f"Matrice remplie à {fmt(100 * float(ref.notna().mean().mean()), 1)} %.")

    def bilan(self, ctx):
        r = float(matrice(ctx).notna().mean().mean())
        return (f"Seules {fmt(100 * r, 0)} % des cases sont connues : c'est la situation normale d'un système de "
                "recommandation (sur un vrai site, souvent moins de 1 %). Le centrage compte : une note de 3 est "
                "enthousiaste chez un utilisateur sévère et tiède chez un généreux.")


# ---------------------------------------------------------------------------
CAS_METRIQUES = [
    (["a", "b", "c", "d", "e"], ["a", "c", "f"], 5),
    (["a", "b", "c", "d", "e"], ["a", "c", "f"], 2),
    (["x", "y", "z"], ["q"], 3),
    (["b", "a", "c"], ["a", "b", "c", "d"], 3),
    ([3, 1, 4, 1, 5, 9, 2, 6], [9, 2, 7], 6),
    (["a", "b"], [], 2),
]


class Metriques(Mission):
    id, chapitre, titre = "rc.metriques", S, "Mesurer une liste de suggestions"
    competences = ("rc.metriques",)

    def disponible(self, ctx):
        return disponible_reco(ctx)

    def enonce(self, ctx):
        return ("Un système de recommandation ne prédit pas une valeur : il propose une **liste**. On la juge sur ses "
                "k premiers éléments, à l'aide des éléments **pertinents** (ceux que l'utilisateur a vraiment "
                "aimés). Écrivez trois fonctions `(recommandes, pertinents, k)` :\n\n"
                "- `precision_at_k` : part des k premiers recommandés qui sont pertinents (on divise par **k**) ;\n"
                "- `recall_at_k` : part des pertinents retrouvés dans les k premiers (0 s'il n'y a aucun pertinent) ;\n"
                "- `ndcg_at_k` : le DCG (somme, pour chaque position i = 1…k, de 1 / log₂(i + 1) si l'élément est "
                "pertinent) divisé par le DCG idéal (tous les pertinents en tête) ; 0 s'il n'y a aucun pertinent.\n\n"
                "Le jeu les essaiera sur plusieurs listes.")

    def consigne(self, ctx):
        return "Les fonctions `precision_at_k`, `recall_at_k` et `ndcg_at_k`."

    def cellule_initiale(self, ctx):
        return code("def precision_at_k(recommandes, pertinents, k):", "    ...", "",
                    "def recall_at_k(recommandes, pertinents, k):", "    ...", "",
                    "def ndcg_at_k(recommandes, pertinents, k):", "    ...", "",
                    "ndcg_at_k(['a', 'b', 'c', 'd', 'e'], {'a', 'c', 'f'}, 5)  # 0,704 attendu", "")

    def indices(self, ctx):
        return ["`set(recommandes[:k]) & set(pertinents)` : les pertinents parmi les k premiers.",
                "Position i (à partir de 1) : poids 1 / log₂(i + 1). Avec `enumerate`, l'indice part de 0 : "
                "`1 / np.log2(i + 2)`. Le DCG idéal place `min(len(pertinents), k)` pertinents en tête.",
                "```\n" + CODE_METRIQUES + "\n```"]

    def solution(self, ctx):
        return CODE_METRIQUES

    def fausse(self, ctx):
        return CODE_METRIQUES.replace("/ k\n", "/ len(recommandes)\n").replace("np.log2(i + 2)", "np.log2(i + 1)", 1)

    def verifier(self, ctx, noyau):
        ref = {"precision_at_k": precision_at_k, "recall_at_k": recall_at_k, "ndcg_at_k": ndcg_at_k}
        details = []
        for nom, f in ref.items():
            if not fonction_definie(noyau, nom):
                return Verdict.echec(f"La fonction `{nom}` n'est pas définie.", details)
            for reco, pert, k in CAS_METRIQUES:
                try:
                    v = noyau.evaluer(f"{nom}(_r, _p, _k)", _r=reco, _p=pert, _k=k)
                except ObjetNonTransmis:
                    raise  # M-NO-06 : l'essai n'est pas compté (R-NO-10)
                except Exception as exc:  # noqa: BLE001
                    return Verdict.echec(f"`{nom}({reco}, {pert}, {k})` lève une erreur.", details, erreur_de(exc))
                r = comparer_nombre(v, f(reco, pert, k), f"`{nom}({reco}, {pert}, k={k})`", rel=1e-6)
                if not r.ok:
                    return Verdict.echec(r.message, details)
            details.append(f"✓ {nom}")
        return Verdict.reussite("Les trois mesures sont justes.", details)

    def bilan(self, ctx):
        return ("La précision et le rappel ignorent l'**ordre** : un pertinent en 1re ou en 10e place compte pareil. Le "
                "NDCG récompense les bons éléments placés **en haut**, là où l'utilisateur regarde. On choisit la "
                "mesure selon l'usage : une liste courte affichée en vitrine → NDCG ; un rattrapage exhaustif → rappel.")


CODE_METRIQUES = (
    "def precision_at_k(recommandes, pertinents, k):\n"
    "    return len(set(list(recommandes)[:k]) & set(pertinents)) / k\n\n"
    "def recall_at_k(recommandes, pertinents, k):\n"
    "    pertinents = set(pertinents)\n"
    "    return len(set(list(recommandes)[:k]) & pertinents) / len(pertinents) if pertinents else 0.0\n\n"
    "def ndcg_at_k(recommandes, pertinents, k):\n"
    "    pertinents = set(pertinents)\n"
    "    gains = [1.0 if e in pertinents else 0.0 for e in list(recommandes)[:k]]\n"
    "    dcg = sum(g / np.log2(i + 2) for i, g in enumerate(gains))\n"
    "    idcg = sum(1 / np.log2(i + 2) for i in range(min(len(pertinents), k)))\n"
    "    return dcg / idcg if idcg > 0 else 0.0")


# ---------------------------------------------------------------------------
def scores_popularite(ctx) -> np.ndarray:
    pop = (matrice(ctx) >= SEUIL).sum().to_numpy(dtype=float)
    return np.tile(pop, (N_UTILISATEURS, 1))


def scores_collaboratif(ctx) -> np.ndarray:
    C = centree(ctx).to_numpy()
    sim = cosine_similarity(C.T)
    np.fill_diagonal(sim, 0.0)
    return C @ sim


def similarites_items(ctx) -> np.ndarray:
    sim = cosine_similarity(centree(ctx).to_numpy().T)
    np.fill_diagonal(sim, 0.0)
    return sim


def scores_contenu(ctx) -> np.ndarray:
    profils = centree(ctx).to_numpy() @ contenu(ctx).to_numpy()
    return cosine_similarity(profils, contenu(ctx).to_numpy())


def svd_ref(ctx) -> dict:
    if "rc_svd" not in ctx.cache:
        R = matrice(ctx)
        C = centree(ctx).to_numpy()
        moy = R.mean(axis=1).to_numpy()
        val = notes(ctx)["val"]
        pos = {e: i for i, e in enumerate(R.columns)}
        lignes, cols = val["utilisateur"].to_numpy(), val["element"].map(pos).to_numpy()
        rmse, preds = {}, {}
        for f in FACTEURS:
            svd = TruncatedSVD(n_components=f, random_state=42)
            u = svd.fit_transform(C)
            pred = np.clip(u @ svd.components_ + moy[:, None], 1, 5)
            preds[f] = pred
            rmse[f] = float(np.sqrt(np.mean((pred[lignes, cols] - val["note"].to_numpy()) ** 2)))
        meilleur = min(rmse, key=rmse.get)
        ctx.cache["rc_svd"] = {"rmse": rmse, "meilleur": meilleur, "pred": preds[meilleur]}
    return ctx.cache["rc_svd"]


def comparatif(ctx, jeu: str = "val") -> dict:
    cle = f"rc_comparatif_{jeu}"
    if cle not in ctx.cache:
        ev = evaluateur(ctx, jeu)
        ctx.cache[cle] = {"popularite": ev(scores_popularite(ctx)), "collaboratif": ev(scores_collaboratif(ctx)),
                          "contenu": ev(scores_contenu(ctx)), "svd": ev(svd_ref(ctx)["pred"])}
    return ctx.cache[cle]


class Popularite(Mission):
    id, chapitre, titre = "rc.popularite", S, "La référence : recommander ce qui plaît"
    competences = ("rc.popularite", "rc.metriques")

    def disponible(self, ctx):
        return disponible_reco(ctx)

    def fournies(self, ctx):
        return fournir_base(ctx)

    def enonce(self, ctx):
        return ("Avant tout algorithme, la référence la plus simple : recommander à tout le monde les éléments les "
                "plus **appréciés**.\n\n"
                "1. `popularite` : pour chaque élément (colonne de `R`), le nombre de notes **≥ 4**.\n"
                "2. `scores` : un tableau utilisateurs × éléments où chaque ligne vaut `popularite` (même classement "
                "pour tous).\n"
                "3. `resultats = evaluer(scores)` et `reco_0` : la liste recommandée à l'utilisateur 0.\n\n"
                + AIDE_EVALUER)

    def consigne(self, ctx):
        return "`popularite` (une valeur par élément), `scores`, `resultats` et `reco_0`."

    def cellule_initiale(self, ctx):
        return code("popularite = ...", "scores = ...", "resultats = evaluer(scores)",
                    "reco_0 = evaluer.recommander(scores, 0)", "resultats", "")

    def indices(self, ctx):
        return ["`(R >= 4).sum()` compte, colonne par colonne, les notes d'au moins 4 (NaN compte pour faux).",
                f"`scores = np.tile(popularite.to_numpy(), ({N_UTILISATEURS}, 1))` répète la ligne pour chaque utilisateur."]

    def solution(self, ctx):
        return code("popularite = (R >= 4).sum()", f"scores = np.tile(popularite.to_numpy(), ({N_UTILISATEURS}, 1))",
                    "resultats = evaluer(scores)", "reco_0 = evaluer.recommander(scores, 0)", "resultats")

    def fausse(self, ctx):
        return code("popularite = R.notna().sum()", f"scores = np.tile(popularite.to_numpy(), ({N_UTILISATEURS}, 1))",
                    "resultats = evaluer(scores)", "reco_0 = list(popularite.sort_values(ascending=False).index[:10])")

    def verifier(self, ctx, noyau):
        p, err = lire_ou_echec(noyau, "popularite")
        if err:
            return err
        attendu = (matrice(ctx) >= SEUIL).sum().to_numpy(dtype=float)
        v = comparer_tableau(np.asarray(p, dtype=float).reshape(-1), attendu, "`popularite`")
        if not v.ok:
            return Verdict.echec(v.message + " On compte les notes **d'au moins 4**, pas toutes les notes.")
        s, err = lire_ou_echec(noyau, "scores")
        if err:
            return err
        v = comparer_tableau(np.asarray(s, dtype=float), scores_popularite(ctx), "`scores`")
        if not v.ok:
            return v
        r, err = lire_ou_echec(noyau, "resultats")
        if err:
            return err
        ref = comparatif(ctx)["popularite"]
        v = comparer_dict_nombres(r, ref, "resultats", rel=1e-6)
        if not v.ok:
            return v
        r0, err = lire_ou_echec(noyau, "reco_0")
        if err:
            return err
        attendu0 = evaluateur(ctx).recommander(scores_popularite(ctx), 0)
        if [int(x) for x in np.asarray(r0).reshape(-1)] != attendu0:
            return Verdict.echec("`reco_0` n'est pas la bonne liste : elle doit exclure les éléments que l'utilisateur 0 a "
                                 "déjà notés. Utilisez `evaluer.recommander(scores, 0)`.")
        return Verdict.reussite(f"Popularité : precision@10 = {fmt(ref['precision'], 3)}, NDCG@10 = {fmt(ref['ndcg'], 3)}.",
                                resultat=ref)

    def bilan(self, ctx):
        r = comparatif(ctx)["popularite"]
        return (f"precision@10 = {fmt(r['precision'], 3)} : c'est la barre à battre. La popularité marche souvent bien, "
                "ne coûte rien et sert pour les **nouveaux utilisateurs** dont on ne sait rien. Mais elle propose la "
                "même chose à tous : aucune personnalisation, et les éléments de niche ne sortent jamais.")


# ---------------------------------------------------------------------------
class Collaboratif(Mission):
    id, chapitre, titre = "rc.collaboratif", S, "Ceux qui ont aimé ceci ont aussi aimé…"
    competences = ("rc.collaboratif",)

    def disponible(self, ctx):
        return disponible_reco(ctx)

    def fournies(self, ctx):
        return fournir_base(ctx)

    def enonce(self, ctx):
        e0 = elements(ctx)[0]
        return ("Le **filtrage collaboratif par éléments** n'utilise que les notes : deux éléments se ressemblent si les "
                "mêmes utilisateurs les apprécient de la même façon.\n\n"
                "1. `sim` : la similarité cosinus entre les **colonnes** de `C` (éléments × éléments), avec 0 sur la "
                "diagonale (un élément n'est pas son propre voisin).\n"
                "2. Score d'un élément pour un utilisateur : la somme de ses notes centrées pondérées par la similarité, "
                "soit `scores = C @ sim`. Évaluez : `resultats = evaluer(scores)`.\n"
                f"3. `voisins` : les 5 éléments les plus similaires à l'élément `{e0}` (identifiants, du plus au moins "
                "similaire).\n\n" + AIDE_EVALUER)

    def consigne(self, ctx):
        return "`sim` (éléments × éléments), `scores`, `resultats` et `voisins` (5 identifiants)."

    def cellule_initiale(self, ctx):
        return code("from sklearn.metrics.pairwise import cosine_similarity", "", "sim = ...", "scores = ...",
                    "resultats = evaluer(scores)", "voisins = ...", "")

    def indices(self, ctx):
        e0 = elements(ctx)[0]
        return ["`cosine_similarity` compare les **lignes** : passez-lui `C.T` pour comparer les éléments.",
                "`np.fill_diagonal(sim, 0)` modifie le tableau sur place ; `C.to_numpy() @ sim` donne les scores.",
                f"`i = list(R.columns).index({e0})` ; `voisins = [R.columns[j] for j in np.argsort(-sim[i], kind='stable')[:5]]`"]

    def code_voisins(self, ctx):
        return (f"i = list(R.columns).index({elements(ctx)[0]})\n"
                "voisins = [R.columns[j] for j in np.argsort(-sim[i], kind='stable')[:5]]")

    def solution(self, ctx):
        return code("from sklearn.metrics.pairwise import cosine_similarity", "sim = cosine_similarity(C.T)",
                    "np.fill_diagonal(sim, 0)", "scores = C.to_numpy() @ sim", "resultats = evaluer(scores)",
                    self.code_voisins(ctx), "resultats")

    def fausse(self, ctx):
        return code("from sklearn.metrics.pairwise import cosine_similarity", "sim = cosine_similarity(R.fillna(0).T)",
                    "scores = C.to_numpy() @ sim", "resultats = evaluer(scores)", self.code_voisins(ctx))

    def verifier(self, ctx, noyau):
        s, err = lire_ou_echec(noyau, "sim")
        if err:
            return err
        v = comparer_tableau(np.asarray(s, dtype=float), similarites_items(ctx), "`sim`")
        if not v.ok:
            return Verdict.echec(v.message + " Similarité cosinus des colonnes de `C` (centrée), diagonale à 0.")
        r, err = lire_ou_echec(noyau, "resultats")
        if err:
            return err
        ref = comparatif(ctx)["collaboratif"]
        v = comparer_dict_nombres(r, ref, "resultats", rel=1e-6)
        if not v.ok:
            return v
        vo, err = lire_ou_echec(noyau, "voisins")
        if err:
            return err
        sim = similarites_items(ctx)
        attendu = [elements(ctx)[j] for j in np.argsort(-sim[0], kind="stable")[:5]]
        try:
            obtenu = [int(x) for x in np.asarray(vo).reshape(-1)]
        except (TypeError, ValueError):
            obtenu = None
        if obtenu != attendu:
            return Verdict.echec("`voisins` n'est pas la bonne liste : les 5 plus grandes similarités de la ligne de "
                                 "l'élément, de la plus forte à la plus faible.")
        return Verdict.reussite(f"Collaboratif : precision@10 = {fmt(ref['precision'], 3)}, NDCG@10 = "
                                f"{fmt(ref['ndcg'], 3)}.", resultat=ref)

    def bilan(self, ctx):
        c = comparatif(ctx)
        return (f"NDCG@10 : {fmt(c['collaboratif']['ndcg'], 3)} contre {fmt(c['popularite']['ndcg'], 3)} pour la "
                "popularité. Le collaboratif personnalise sans rien savoir des éléments, mais il est aveugle face à un "
                "**nouvel élément** que personne n'a encore noté (démarrage à froid).")


# ---------------------------------------------------------------------------
class Contenu(Mission):
    id, chapitre, titre = "rc.contenu", S, "Recommander par ressemblance de contenu"
    competences = ("rc.contenu",)

    def disponible(self, ctx):
        return disponible_reco(ctx)

    def fournies(self, ctx):
        return fournir_base(ctx) | {"X_contenu": (contenu(ctx), "les variables numériques des éléments, standardisées")}

    def enonce(self, ctx):
        return ("Le **filtrage par contenu** utilise ce que l'on sait des éléments eux-mêmes : ici, leurs variables "
                f"numériques ({', '.join(f'`{c}`' for c in ctx.num[:6])}{'…' if len(ctx.num) > 6 else ''}), "
                "standardisées dans `X_contenu` (une ligne par élément, dans l'ordre des colonnes de `R`).\n\n"
                "1. Le **profil** de chaque utilisateur : ses notes centrées multipliées par les descriptions, "
                "`profils = C @ X_contenu` (utilisateurs × variables). Il penche vers ce qu'il a aimé et s'éloigne de "
                "ce qu'il n'a pas aimé.\n"
                "2. `scores` : similarité cosinus entre chaque profil et chaque élément.\n"
                "3. `resultats = evaluer(scores)`.\n\n" + AIDE_EVALUER)

    def consigne(self, ctx):
        return "`profils`, `scores` (utilisateurs × éléments) et `resultats`."

    def cellule_initiale(self, ctx):
        return code("from sklearn.metrics.pairwise import cosine_similarity", "", "profils = ...", "scores = ...",
                    "resultats = evaluer(scores)", "")

    def indices(self, ctx):
        return ["`C.to_numpy() @ X_contenu.to_numpy()` : chaque profil est une somme des descriptions, pondérée par les "
                "notes centrées.",
                "`scores = cosine_similarity(profils, X_contenu)`"]

    def solution(self, ctx):
        return code("from sklearn.metrics.pairwise import cosine_similarity",
                    "profils = C.to_numpy() @ X_contenu.to_numpy()", "scores = cosine_similarity(profils, X_contenu)",
                    "resultats = evaluer(scores)", "resultats")

    def fausse(self, ctx):
        return code("from sklearn.metrics.pairwise import cosine_similarity",
                    "profils = R.fillna(0).to_numpy() @ X_contenu.to_numpy()",
                    "scores = cosine_similarity(profils, X_contenu)", "resultats = evaluer(scores)")

    def verifier(self, ctx, noyau):
        p, err = lire_ou_echec(noyau, "profils")
        if err:
            return err
        attendu_p = centree(ctx).to_numpy() @ contenu(ctx).to_numpy()
        v = comparer_tableau(np.asarray(p, dtype=float), attendu_p, "`profils`")
        if not v.ok:
            return Verdict.echec(v.message + " Les profils se construisent avec `C` (centrée) : avec les notes brutes, "
                                 "tout ce qui est noté tire le profil, même ce qui a déplu.")
        s, err = lire_ou_echec(noyau, "scores")
        if err:
            return err
        v = comparer_tableau(np.asarray(s, dtype=float), scores_contenu(ctx), "`scores`")
        if not v.ok:
            return v
        r, err = lire_ou_echec(noyau, "resultats")
        if err:
            return err
        ref = comparatif(ctx)["contenu"]
        v = comparer_dict_nombres(r, ref, "resultats", rel=1e-6)
        if not v.ok:
            return v
        return Verdict.reussite(f"Contenu : precision@10 = {fmt(ref['precision'], 3)}, NDCG@10 = {fmt(ref['ndcg'], 3)}.",
                                resultat=ref)

    def bilan(self, ctx):
        c = comparatif(ctx)
        return (f"NDCG@10 : {fmt(c['contenu']['ndcg'], 3)}. Le contenu sait recommander un **nouvel élément** dès "
                "qu'on connaît ses caractéristiques, et explique ses choix (« parce qu'il ressemble à … »). Sa limite : "
                "il enferme l'utilisateur dans ce qu'il connaît déjà, et ne vaut que ce que valent les descriptions.")


# ---------------------------------------------------------------------------
class Factorisation(Mission):
    id, chapitre, titre = "rc.factorisation", S, "Des goûts cachés : la factorisation"
    competences = ("rc.factorisation",)

    def disponible(self, ctx):
        return disponible_reco(ctx)

    def fournies(self, ctx):
        return fournir_base(ctx) | {"notes_val": (notes(ctx)["val"], "notes de validation, cachées au modèle"),
                                    "facteurs": (FACTEURS, "nombres de facteurs à essayer")}

    def enonce(self, ctx):
        return ("La **factorisation** suppose que quelques goûts cachés (des **facteurs**) expliquent les notes. "
                "`TruncatedSVD` décompose `C` en facteurs utilisateurs × facteurs éléments ; leur produit, plus la "
                "moyenne de chaque utilisateur, **prédit toutes les notes**, y compris les cases vides.\n\n"
                "1. Pour chaque nombre de facteurs `f` de la liste `facteurs` : `TruncatedSVD(n_components=f, "
                "random_state=42)`, prédiction = `fit_transform(C) @ components_` + moyenne de l'utilisateur (sur "
                "`R`), bornée entre 1 et 5 ; puis la **RMSE** sur les notes de `notes_val`. Rangez-les dans `rmse` "
                "(f → RMSE).\n"
                "2. `meilleur_f` : le f à la plus petite RMSE.\n"
                "3. `resultats = evaluer(prediction)` avec la prédiction de `meilleur_f`.\n\n" + AIDE_EVALUER)

    def consigne(self, ctx):
        return "`rmse` (dictionnaire f → RMSE), `meilleur_f` et `resultats`."

    def cellule_initiale(self, ctx):
        return code("from sklearn.decomposition import TruncatedSVD", "", "moyennes = R.mean(axis=1).to_numpy()",
                    "colonnes = {e: j for j, e in enumerate(R.columns)}",
                    "u_val = notes_val['utilisateur'].to_numpy()",
                    "j_val = notes_val['element'].map(colonnes).to_numpy()", "",
                    "rmse = {}", "meilleur_f = ...", "resultats = ...", "")

    def indices(self, ctx):
        return ["`pred[u_val, j_val]` lit, dans la matrice prédite, les cases des notes de validation.",
                "```\nfor f in facteurs:\n    svd = TruncatedSVD(n_components=f, random_state=42)\n"
                "    pred = np.clip(svd.fit_transform(C) @ svd.components_ + moyennes[:, None], 1, 5)\n"
                "    rmse[f] = np.sqrt(np.mean((pred[u_val, j_val] - notes_val['note'].to_numpy()) ** 2))\n```"]

    def solution(self, ctx):
        return code("from sklearn.decomposition import TruncatedSVD", "moyennes = R.mean(axis=1).to_numpy()",
                    "colonnes = {e: j for j, e in enumerate(R.columns)}", "u_val = notes_val['utilisateur'].to_numpy()",
                    "j_val = notes_val['element'].map(colonnes).to_numpy()", "rmse, predictions = {}, {}",
                    "for f in facteurs:", "    svd = TruncatedSVD(n_components=f, random_state=42)",
                    "    predictions[f] = np.clip(svd.fit_transform(C) @ svd.components_ + moyennes[:, None], 1, 5)",
                    "    rmse[f] = np.sqrt(np.mean((predictions[f][u_val, j_val] - notes_val['note'].to_numpy()) ** 2))",
                    "meilleur_f = min(rmse, key=rmse.get)", "resultats = evaluer(predictions[meilleur_f])",
                    "meilleur_f, resultats")

    def fausse(self, ctx):
        return code("from sklearn.decomposition import TruncatedSVD", "colonnes = {e: j for j, e in enumerate(R.columns)}",
                    "u_val = notes_val['utilisateur'].to_numpy()", "j_val = notes_val['element'].map(colonnes).to_numpy()",
                    "rmse, predictions = {}, {}", "for f in facteurs:",
                    "    svd = TruncatedSVD(n_components=f, random_state=42)",
                    "    predictions[f] = svd.fit_transform(R.fillna(0)) @ svd.components_",
                    "    rmse[f] = np.sqrt(np.mean((predictions[f][u_val, j_val] - notes_val['note'].to_numpy()) ** 2))",
                    "meilleur_f = min(rmse, key=rmse.get)", "resultats = evaluer(predictions[meilleur_f])")

    def verifier(self, ctx, noyau):
        ref = svd_ref(ctx)
        r, err = lire_ou_echec(noyau, "rmse")
        if err:
            return err
        v = comparer_dict_nombres(r, ref["rmse"], "rmse", rel=1e-4)
        if not v.ok:
            v.message += (" La SVD se fait sur `C` (centrée) ; on rajoute ensuite la moyenne de chaque utilisateur et "
                          "on borne entre 1 et 5.")
            return v
        m, err = lire_ou_echec(noyau, "meilleur_f")
        if err:
            return err
        vm = comparer_nombre(m, ref["meilleur"], "`meilleur_f`", rel=0, abs_=0.1, indice_signe=False)
        if not vm.ok:
            return Verdict.echec(vm.message + " La meilleure RMSE est la **plus petite**.", v.details)
        res, err = lire_ou_echec(noyau, "resultats")
        if err:
            return err
        vr = comparer_dict_nombres(res, comparatif(ctx)["svd"], "resultats", rel=1e-4)
        if not vr.ok:
            return vr
        return Verdict.reussite(f"SVD à {ref['meilleur']} facteurs : RMSE {fmt(ref['rmse'][ref['meilleur']], 3)}.",
                                v.details, resultat={"meilleur_f": ref["meilleur"]})

    def bilan(self, ctx):
        ref = svd_ref(ctx)
        return (f"Meilleur nombre de facteurs : {ref['meilleur']} (les goûts simulés reposent sur {len(ctx.num)} "
                "variables). Trop peu de facteurs résument mal les goûts ; trop, et le modèle apprend le bruit des "
                "notes connues. La factorisation prédit une **note**, ce qui permet aussi de mesurer une RMSE ; elle "
                "partage avec le collaboratif le problème du démarrage à froid.")


# ---------------------------------------------------------------------------
NOMS = {"popularite": "Popularité", "collaboratif": "Collaboratif (éléments)", "contenu": "Contenu",
        "svd": "Factorisation (SVD)"}


class ChoixReco(Mission):
    id, chapitre, titre = "rc.choix", S, "Quel système mettre en production ?"
    competences = ("rc.choix", "metier.recommandation")
    type = "decision"
    demandeur = "client"

    def disponible(self, ctx):
        return disponible_reco(ctx)

    def enonce(self, ctx):
        c = comparatif(ctx)
        lignes = "\n".join(f"| {NOMS[k]} | {fmt(v['precision'], 3)} | {fmt(v['rappel'], 3)} | {fmt(v['ndcg'], 3)} |"
                           for k, v in c.items())
        return ("Comparatif sur la **validation** (10 suggestions par utilisateur) :\n\n"
                "| Système | precision@10 | rappel@10 | NDCG@10 |\n|---|---:|---:|---:|\n" + lignes +
                "\n\nLa vitrine du site affiche 10 suggestions, les meilleures en premier. Le client pose ses questions.")

    def questions(self, ctx):
        c = comparatif(ctx)
        meilleur = NOMS[max(c, key=lambda k: c[k]["ndcg"])]
        q1 = q_choix("systeme", "« Quel système mettons-nous en vitrine ? »", list(NOMS.values()))
        b2 = "La popularité : on ne sait encore rien de ses goûts"
        q2 = q_choix("nouvel_utilisateur", "« Et pour un visiteur qui vient de créer son compte ? »",
                     [b2, "Le collaboratif : il s'appuie sur ses voisins", "La factorisation : elle devine ses facteurs"])
        b3 = "Le contenu : il le compare aux éléments appréciés grâce à ses caractéristiques"
        q3 = q_choix("nouvel_element", "« Un nouvel élément entre au catalogue, sans aucune note. Qui peut le suggérer ? »",
                     [b3, "Le collaboratif, dès le premier jour", "La popularité, s'il est en tête des ventes"])
        b4 = "Une seule fois, à la fin, pour confirmer le système choisi sur la validation"
        q4 = q_choix("test", "« Quand regarde-t-on les notes de test ? »",
                     [b4, "À chaque essai, pour choisir le meilleur réglage", "Jamais : la validation suffit"])
        return [(q1, meilleur), (q2, b2), (q3, b3), (q4, b4)]

    def formulaire(self, ctx, resultats=None):
        return [q for q, _ in self.questions(ctx)]

    def solution(self, ctx):
        return {q["id"]: bon for q, bon in self.questions(ctx)}

    def fausse(self, ctx):
        return {q["id"]: next(o for o in q["options"] if o != bon) for q, bon in self.questions(ctx)}

    def verifier_decision(self, ctx, reponses, resultats=None):
        return noter_questions(self.questions(ctx), reponses, seuil=4)

    def bilan(self, ctx):
        c = comparatif(ctx)
        k = max(c, key=lambda x: c[x]["ndcg"])
        test = comparatif(ctx, "test")[k]
        return (f"Lecture unique du test pour {NOMS[k]} : NDCG@10 = {fmt(test['ndcg'], 3)} (validation : "
                f"{fmt(c[k]['ndcg'], 3)}). En production, on combine souvent : popularité pour les nouveaux "
                "utilisateurs, contenu pour les nouveaux éléments, le meilleur modèle personnalisé pour les autres "
                "(système **hybride**), et on vérifie l'effet réel par un test A/B.")


def prechauffer(ctx) -> None:
    if disponible_reco(ctx) is None:
        comparatif(ctx)


MISSIONS = [Matrice(), Metriques(), Popularite(), Collaboratif(), Contenu(), Factorisation(), ChoixReco()]
