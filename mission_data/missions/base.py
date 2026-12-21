"""Modèle commun des missions.

Une mission est une demande concrète, générée à partir du fichier du joueur.
Trois formes :
- `code`     : le joueur écrit du Python ; le jeu lit ses variables et vérifie ;
- `decision` : le joueur répond à un formulaire (choix, nombres, choix par ligne) ;
- `constats` : le joueur construit des constats chiffrés que le jeu vérifie.

Chaque mission fournit une solution officielle et une réponse fausse plausible :
le banc de test vérifie, sur plusieurs CSV, que la première passe et que la
seconde échoue.
"""
from __future__ import annotations

from ..contexte import Contexte
from ..noyau import ABSENT, Noyau
from ..verif import Verdict, absent

CHAPITRES = [
    ("s1", "Semaine 1", "Comprendre les données"),
    ("s2", "Semaine 2", "Préparer et premier modèle"),
    ("s3", "Semaine 3", "Pipeline et optimisation"),
    ("annexe", "Approfondissement", "Classification et régression, au-delà du brief"),
    ("atelier", "Atelier", "Les fondamentaux NumPy et Pandas"),
    ("nonsup", "Non supervisé", "Trouver des groupes sans étiquette"),
    ("prod", "En production", "Surveiller la dérive et réentraîner"),
    ("temps", "Séries temporelles", "Prévoir dans le temps"),
    ("reco", "Recommandation", "Suggérer les bons éléments à chacun"),
]


class Mission:
    id: str = ""
    chapitre: str = ""
    titre: str = ""
    competences: tuple[str, ...] = ()
    type: str = "code"
    demandeur: str = "cheffe"  # qui formule la demande : cheffe (cheffe de projet), client, jury
    lourde: bool = False  # calculs longs (validation croisée de nombreux modèles)

    # -- disponibilité et préparation --------------------------------------
    def disponible(self, ctx: Contexte) -> str | None:
        """None si la mission est jouable sur ce fichier, sinon la raison."""
        return None

    def fournies(self, ctx: Contexte) -> dict[str, tuple[object, str]]:
        """Variables placées dans le noyau à l'ouverture : nom -> (valeur, description)."""
        return {}

    # -- textes ------------------------------------------------------------
    def enonce(self, ctx: Contexte) -> str:
        raise NotImplementedError

    def consigne(self, ctx: Contexte) -> str:
        """Ce que le jeu vérifiera, en une ou deux lignes."""
        return ""

    def cellule_initiale(self, ctx: Contexte) -> str:
        return ""

    def indices(self, ctx: Contexte) -> list[str]:
        return []

    def solution(self, ctx: Contexte):
        raise NotImplementedError

    def fausse(self, ctx: Contexte):
        raise NotImplementedError

    def bilan(self, ctx: Contexte) -> str:
        """Ce qu'il faut retenir, affiché après la réussite (ou la solution)."""
        return ""

    # -- vérification ------------------------------------------------------
    def verifier(self, ctx: Contexte, noyau: Noyau) -> Verdict:
        raise NotImplementedError

    # -- formulaire (missions de décision) --------------------------------
    def formulaire(self, ctx: Contexte, resultats: dict | None = None) -> list[dict]:
        return []

    def verifier_decision(self, ctx: Contexte, reponses: dict, resultats: dict | None = None) -> Verdict:
        raise NotImplementedError

    def competences_pour(self, ctx: Contexte) -> tuple[str, ...]:
        """Compétences travaillées sur ce fichier (certaines dépendent du type de tâche)."""
        return self.competences

    def description(self, ctx: Contexte, resultats: dict | None = None) -> dict:
        raison = self.disponible(ctx)
        d = {
            "id": self.id,
            "chapitre": self.chapitre,
            "titre": self.titre,
            "type": self.type,
            "demandeur": self.demandeur,
            "competences": list(self.competences_pour(ctx)),
            "disponible": raison is None,
            "raison": raison,
        }
        if raison is None:
            d["enonce"] = self.enonce(ctx)
            d["consigne"] = self.consigne(ctx)
            d["nb_indices"] = len(self.indices(ctx))
            if self.type == "code":
                d["cellule_initiale"] = self.cellule_initiale(ctx)
            else:
                d["formulaire"] = self.formulaire(ctx, resultats)
        return d


def lire_ou_echec(noyau: Noyau, nom: str):
    """Lit une variable ; renvoie (valeur, None) ou (None, Verdict d'échec).

    Seules les valeurs du format d'échange reviennent (R-NO-10) ; pour un autre objet, `ObjetNonTransmis` remonte
    jusqu'à `Partie.soumettre` (M-NO-06, essai non compté). Un estimateur s'interroge sur place (`objet_absent`).
    """
    v = noyau.obtenir(nom)
    if v is ABSENT:
        return None, absent(nom)
    return v, None


def code(*lignes: str) -> str:
    return "\n".join(lignes)


def q_choix(id_: str, question: str, options: list[str], aide: str = "") -> dict:
    return {"id": id_, "type": "choix", "question": question, "options": options, "aide": aide}


def q_nombre(id_: str, question: str, aide: str = "", unite: str = "") -> dict:
    return {"id": id_, "type": "nombre", "question": question, "aide": aide, "unite": unite}


def q_lignes(id_: str, question: str, lignes: list[str], options: list[str], aide: str = "") -> dict:
    return {"id": id_, "type": "lignes", "question": question, "lignes": lignes, "options": options, "aide": aide}


def objet_absent(noyau: Noyau, nom: str) -> Verdict | None:
    """Verdict d'échec si la variable `nom` n'existe pas, sinon None, sans la rapatrier.

    Pour un objet qui reste dans le noyau (estimateur, pipeline : R-NO-11) : la vérification l'interroge ensuite par
    `noyau.evaluer` (`hasattr`, `isinstance`, `predict(...).tolist()`).
    """
    return None if noyau.evaluer(f"{nom!r} in globals()") else absent(nom)


def fonction_definie(noyau: Noyau, nom: str) -> bool:
    """Vrai si le joueur a défini une fonction `nom` (sans la rapatrier : elle vit dans son noyau)."""
    try:
        return bool(noyau.evaluer(f"callable(globals().get({nom!r}))"))
    except Exception:
        return False
