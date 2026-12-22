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

import os
import stat
import sys
from pathlib import Path

from ..contexte import Contexte
from ..noyau import ABSENT, Noyau
from ..verif import Verdict, absent

TAILLE_MAX_FICHIER_TRAVAIL = 100 * 1024 * 1024
"""Octets au plus qu'une vérification relit d'un fichier du dossier de travail (R-SEC-24 : taille bornée). Décision
prise à la place de Fef, faute de valeur dans les spécifications : le plafond d'import des fichiers (R-SEC-06), au-delà
duquel aucun fichier du joueur n'entre dans le jeu."""


def chemin_du_travail(ctx: Contexte, *parties: str) -> Path | None:
    """Chemin d'un fichier ordinaire du dossier de travail que le serveur peut relire, sinon None (R-SEC-24).

    Le dossier de travail est écrit par le noyau, qui exécute du code quelconque : il peut y poser une jonction ou un
    lien vers un dossier qu'il ne lit pas lui-même, et que le serveur, qui a tous les droits du compte, lirait. Ni le
    dossier de travail, ni aucun dossier du chemin, ni le fichier ne doivent être un point d'analyse ; le fichier doit
    être un fichier ordinaire."""
    chemin = ctx.dossier / "travail"
    for partie in ("", *parties):
        chemin = chemin / partie if partie else chemin
        try:
            etat = os.lstat(chemin)
        except OSError:
            return None
        if stat.S_ISLNK(etat.st_mode) or getattr(etat, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            return None
    return chemin if stat.S_ISREG(etat.st_mode) else None


def _chemin_final(fd: int) -> str:
    """Chemin réel d'un fichier ouvert (Windows : `GetFinalPathNameByHandleW`), jonctions et liens résolus."""
    import ctypes
    import ctypes.wintypes as wt
    import msvcrt
    fonction = ctypes.WinDLL("kernel32", use_last_error=True).GetFinalPathNameByHandleW
    fonction.argtypes, fonction.restype = [wt.HANDLE, wt.LPWSTR, wt.DWORD, wt.DWORD], wt.DWORD
    tampon = ctypes.create_unicode_buffer(32768)
    if not fonction(msvcrt.get_osfhandle(fd), tampon, 32768, 0):
        raise ctypes.WinError(ctypes.get_last_error())
    return tampon.value.removeprefix("\\\\?\\")


def lire_du_travail(ctx: Contexte, *parties: str) -> bytes | None:
    """Contenu d'un fichier du dossier de travail (voir `chemin_du_travail`), None s'il manque, n'est pas un fichier
    ordinaire ou dépasse `TAILLE_MAX_FICHIER_TRAVAIL`.

    Le contrôle est refait sur le fichier ouvert : son chemin réel doit rester sous le dossier de travail, sinon le
    noyau aurait pu remplacer un dossier du chemin par une jonction entre le contrôle et la lecture."""
    chemin = chemin_du_travail(ctx, *parties)
    if chemin is None or chemin.stat().st_size > TAILLE_MAX_FICHIER_TRAVAIL:
        return None
    fd = os.open(chemin, os.O_RDONLY | getattr(os, "O_BINARY", 0))
    with os.fdopen(fd, "rb") as f:
        if sys.platform == "win32":
            travail = os.path.normcase(os.path.realpath(ctx.dossier / "travail"))
            if not os.path.normcase(_chemin_final(f.fileno())).startswith(travail.rstrip("\\/") + os.sep):
                return None
        contenu = f.read(TAILLE_MAX_FICHIER_TRAVAIL + 1)
    return contenu if len(contenu) <= TAILLE_MAX_FICHIER_TRAVAIL else None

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
