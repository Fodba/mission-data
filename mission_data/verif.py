"""Comparaisons tolérantes entre la réponse du joueur et la valeur recalculée par le jeu.

Chaque fonction renvoie un `Verdict` dont le message explique l'écart en français,
sans dévoiler la bonne valeur tant que la mission n'est pas réussie.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from . import rendu
from .noyau import ABSENT, ErreurJoueur, ErreurNoyau


@dataclass
class Verdict:
    ok: bool
    message: str = ""
    details: list[str] = field(default_factory=list)  # points vérifiés, réussis ou non
    resultat: object = None  # valeur retenue pour la suite (soutenances, journal)
    erreur: dict | None = None  # le code du joueur a levé une erreur pendant la vérification (R-ER-17, contrat R-ER-11)
    non_evalue: str | None = None  # identifiant M-ER d'une soumission impossible à évaluer : l'essai n'est pas compté

    @classmethod
    def echec(cls, message: str, details: list[str] | None = None, erreur: dict | None = None) -> "Verdict":
        return cls(False, message, details or [], erreur=erreur)

    @classmethod
    def reussite(cls, message: str = "", details: list[str] | None = None, resultat=None) -> "Verdict":
        return cls(True, message, details or [], resultat)


def absent(nom: str) -> Verdict:
    """Verdict d'une variable que la mission lit et que le joueur n'a pas créée. Pour `reponse`, la soumission est
    impossible à évaluer (M-ER-01, R-ER-15) : elle ne coûte pas d'essai."""
    if nom == "reponse":
        return Verdict(False, non_evalue="M-ER-01")
    return Verdict.echec(f"La variable `{nom}` n'existe pas encore. Exécutez la cellule qui la crée, puis soumettez.")


def erreur_de(exc: BaseException) -> dict | None:
    """Erreur au contrat de R-ER-11 d'une exception levée pendant la vérification d'une mission (R-ER-17).

    Exception du code du joueur évalué dans le noyau (`ErreurJoueur`) : l'explication calculée par le noyau. Autre
    exception du serveur (lecture d'un fichier du joueur, entraînement sur ses variables) : le catalogue lui est
    appliqué ici, sans ligne de cellule, et ses textes perdent les dossiers des chemins de la machine
    (`_sans_chemins`). Un échec du noyau lui-même (délai, arrêt) n'a pas d'erreur de joueur."""
    if isinstance(exc, ErreurJoueur):
        return exc.erreur
    if isinstance(exc, ErreurNoyau):
        return None
    return _sans_chemins(rendu.reprendre_erreur(rendu.erreur_complete(exc, {}, lambda _fichier: False)))


_DOSSIERS_ABSOLUS = re.compile(r"(?:(?<![A-Za-z])[A-Za-z]:[\\/]+|(?:\\){2,})(?:[^\\/\n'\"<>|?*:]*[\\/]+)*")
"""Partie « dossiers » d'un chemin absolu de Windows dans un texte : lecteur (`C:\\`) ou partage (`\\\\serveur\\`),
puis chaque dossier jusqu'au dernier séparateur ; séparateurs simples ou doublés (le texte d'une `OSError` montre
le chemin entre guillemets, à la façon de `repr`). Le nom du fichier, qui suit, n'en fait pas partie."""


def _sans_chemins(valeur):
    """`valeur` dont chaque texte a perdu les dossiers de ses chemins absolus (`C:\\Users\\…\\export.csv` devient
    `export.csv`), dans les listes et les dictionnaires imbriqués aussi.

    Une exception du serveur (lecture d'un fichier qui échoue) parle de chemins de la machine : son texte, repris
    sous « Message de Python », montrerait au joueur le dossier personnel et l'arborescence (R-SEC-11, mineur 1 de
    Securo). Le nom du fichier suffit à se repérer et reste ; l'explication du catalogue, calculée avant, est gardée."""
    if isinstance(valeur, str):
        return _DOSSIERS_ABSOLUS.sub("", valeur)
    if isinstance(valeur, list):
        return [_sans_chemins(v) for v in valeur]
    if isinstance(valeur, dict):
        return {k: _sans_chemins(v) for k, v in valeur.items()}
    return valeur


def titre_erreur(erreur: dict | None) -> str:
    """Titre de l'erreur du joueur pour une ligne de `details` (« Colonne introuvable »), vide s'il n'y en a pas."""
    return erreur["titre"] if erreur else "erreur du noyau"


def nombre(x) -> float | None:
    """Convertit en float ce qui ressemble à un nombre (numpy, 0-d array, Series d'un élément)."""
    if x is ABSENT or x is None or isinstance(x, (bool, str)):
        return None
    if isinstance(x, (pd.Series, pd.DataFrame, np.ndarray)):
        if np.size(x) != 1:
            return None
        x = np.asarray(x).reshape(-1)[0]
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v


def proche(a: float, b: float, rel: float = 1e-3, abs_: float = 1e-6) -> bool:
    return math.isclose(a, b, rel_tol=rel, abs_tol=abs_)


def comparer_nombre(obtenu, attendu: float, nom: str = "la valeur", rel: float = 1e-3, abs_: float = 1e-6,
                    indice_signe: bool = True) -> Verdict:
    v = nombre(obtenu)
    if v is None:
        return Verdict.echec(f"{nom.capitalize()} doit être un nombre ; reçu : {type(obtenu).__name__}.")
    if math.isnan(v):
        return Verdict.echec(f"{nom.capitalize()} vaut NaN : une valeur manquante s'est glissée dans le calcul.")
    if proche(v, attendu, rel, abs_):
        return Verdict.reussite(resultat=v)
    if indice_signe and attendu != 0 and proche(v, -attendu, rel, abs_):
        return Verdict.echec(f"{nom.capitalize()} a le mauvais signe. scikit-learn rend certains scores négatifs "
                             "(« neg_… ») pour que « plus grand » veuille toujours dire « meilleur ».")
    ecart = abs(v - attendu) / (abs(attendu) or 1)
    precision = "proche, mais pas assez précise (arrondie trop tôt ?)" if ecart < 0.02 else "incorrecte"
    return Verdict.echec(f"{nom.capitalize()} est {precision} : {v:.6g}.")


def normaliser_texte(x) -> str:
    return str(x).strip().lower()


def comparer_ensemble(obtenu, attendu, nom: str = "la liste") -> Verdict:
    if obtenu is ABSENT:
        return Verdict.echec(f"{nom.capitalize()} est absente.")
    if isinstance(obtenu, str):
        obtenu = [obtenu]
    if isinstance(obtenu, (pd.Index, pd.Series, np.ndarray)):
        obtenu = list(obtenu)
    if not isinstance(obtenu, (list, tuple, set)):
        return Verdict.echec(f"{nom.capitalize()} doit être une liste ; reçu : {type(obtenu).__name__}.")
    a = {normaliser_texte(x) for x in obtenu}
    b = {normaliser_texte(x) for x in attendu}
    if a == b:
        return Verdict.reussite(resultat=sorted(attendu, key=str))
    manque, trop = b - a, a - b
    morceaux = []
    if manque:
        morceaux.append(f"il manque {len(manque)} élément{'s' if len(manque) > 1 else ''}")
    if trop:
        morceaux.append(f"{', '.join(sorted(trop))} n'{'ont' if len(trop) > 1 else 'a'} rien à faire là")
    return Verdict.echec(f"{nom.capitalize()} n'est pas juste : " + " ; ".join(morceaux) + ".")


def comparer_texte(obtenu, attendu: str, nom: str = "la réponse") -> Verdict:
    if obtenu is ABSENT:
        return Verdict.echec(f"{nom.capitalize()} est absente.")
    if not isinstance(obtenu, str):
        return Verdict.echec(f"{nom.capitalize()} doit être un texte (le nom entre guillemets) ; reçu : {type(obtenu).__name__}.")
    if normaliser_texte(obtenu) == normaliser_texte(attendu):
        return Verdict.reussite(resultat=attendu)
    return Verdict.echec(f"{nom.capitalize()} n'est pas la bonne : « {obtenu} ».")


def en_series(x) -> pd.Series | None:
    if isinstance(x, pd.Series):
        return x
    if isinstance(x, dict):
        return pd.Series(x)
    if isinstance(x, pd.DataFrame) and x.shape[1] == 1:
        return x.iloc[:, 0]
    return None


def comparer_series(obtenu, attendu: pd.Series, nom: str = "la série", rel: float = 1e-3,
                    ordre: bool = False) -> Verdict:
    s = en_series(obtenu)
    if s is None:
        return Verdict.echec(f"{nom.capitalize()} doit être une Series pandas (ou un dictionnaire) ; "
                             f"reçu : {type(obtenu).__name__}.")
    cles_o = {str(k).strip().lower(): v for k, v in s.items()}
    cles_a = {str(k).strip().lower(): v for k, v in attendu.items()}
    if set(cles_o) != set(cles_a):
        manque = set(cles_a) - set(cles_o)
        trop = set(cles_o) - set(cles_a)
        txt = []
        if manque:
            txt.append(f"absentes : {', '.join(sorted(manque)[:6])}")
        if trop:
            txt.append(f"en trop : {', '.join(sorted(trop)[:6])}")
        return Verdict.echec(f"{nom.capitalize()} n'a pas les bonnes étiquettes ({' ; '.join(txt)}).")
    fausses = []
    for k, va in cles_a.items():
        vo = nombre(cles_o[k])
        if vo is None or not proche(vo, float(va), rel, 1e-6):
            fausses.append(k)
    if fausses:
        return Verdict.echec(f"{nom.capitalize()} a les bonnes étiquettes, mais des valeurs fausses pour : "
                             f"{', '.join(fausses[:6])}{'…' if len(fausses) > 6 else ''}.")
    if ordre:
        vals = [nombre(v) for v in s.to_numpy()]
        if any(vals[i] < vals[i + 1] for i in range(len(vals) - 1)):
            return Verdict.echec(f"{nom.capitalize()} est juste, mais pas triée par ordre décroissant (sort_values).")
    return Verdict.reussite(resultat=attendu)


def comparer_tableau(obtenu, attendu: np.ndarray, nom: str = "le tableau", rel: float = 1e-4,
                     abs_: float = 1e-6) -> Verdict:
    if obtenu is ABSENT:
        return Verdict.echec(f"{nom.capitalize()} est absent.")
    try:
        a = np.asarray(obtenu, dtype=float)
    except (TypeError, ValueError):
        return Verdict.echec(f"{nom.capitalize()} doit ne contenir que des nombres.")
    if a.shape != attendu.shape:
        return Verdict.echec(f"{nom.capitalize()} a la forme {a.shape}, au lieu de {attendu.shape}.")
    if np.allclose(a, attendu, rtol=rel, atol=abs_, equal_nan=True):
        return Verdict.reussite()
    return Verdict.echec(f"{nom.capitalize()} a la bonne forme, mais "
                         f"{int((~np.isclose(a, attendu, rtol=rel, atol=abs_, equal_nan=True)).sum())} valeurs diffèrent.")


def champ(dico, cle: str):
    """Lit une clé d'un dictionnaire de réponse, sans tenir compte de la casse."""
    if not isinstance(dico, dict):
        return ABSENT
    for k, v in dico.items():
        if normaliser_texte(k) == normaliser_texte(cle):
            return v
    return ABSENT


def comparer_dict_nombres(obtenu, attendu: dict, nom: str = "reponse", rel: float = 1e-3) -> Verdict:
    if obtenu is ABSENT:
        return absent(nom)
    if not isinstance(obtenu, dict):
        return Verdict.echec(f"`{nom}` doit être un dictionnaire avec les clés : {', '.join(attendu)}.")
    details, ok = [], True
    for cle, val in attendu.items():
        v = champ(obtenu, cle)
        if v is ABSENT:
            details.append(f"✗ clé « {cle} » absente")
            ok = False
            continue
        r = comparer_nombre(v, val, f"« {cle} »", rel=rel)
        details.append(("✓ " if r.ok else "✗ ") + (f"« {cle} » correct" if r.ok else r.message))
        ok &= r.ok
    if ok:
        return Verdict.reussite(details=details, resultat={k: float(nombre(champ(obtenu, k))) for k in attendu})
    return Verdict.echec("Certaines valeurs ne correspondent pas au calcul de référence.", details)


def tout(*verdicts: Verdict, message_ok: str = "") -> Verdict:
    details = []
    for v in verdicts:
        details.extend(v.details)
        if not v.ok:
            return Verdict(False, v.message, details)
    return Verdict(True, message_ok, details)
