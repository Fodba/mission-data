"""Messages d'erreur du jeu au format R-ER-20 : « Ce qui s'est passé », « Pourquoi », « Que faire » (`M-ER-xx`).

Le serveur renvoie ces messages dans une réponse d'erreur de l'API (R-ER-24) :
`{"detail": {"id", "quoi", "pourquoi", "que_faire", "action", "code"}}`. Le client affiche les trois phrases et le
bouton de `action`, jamais `detail` brut. Les textes viennent de `docs/specs/erreurs-expliquees.md` ; aucun ne contient
le texte d'une exception, un chemin ni un code HTTP seul (R-ER-20, R-ER-21).

Les messages M-ER-03 et M-ER-04 (serveur injoignable, session expirée) ne peuvent pas venir du serveur : ils sont dans
`web/js/outils.js`.
"""
from __future__ import annotations

from fastapi import HTTPException

MESSAGES: dict[str, dict] = {
    "M-ER-01": {
        "quoi": "Le jeu n'a pas trouvé de réponse.",
        "pourquoi": "Il lit la variable `reponse` après vos cellules, et elle n'existe pas.",
        "que_faire": "Rangez votre résultat dans `reponse` (`reponse = …`), exécutez la cellule, puis soumettez. "
                     "Cet essai n'est pas compté.",
        "action": None,
    },
    "M-ER-02": {
        "quoi": "La dernière exécution s'est terminée par une erreur.",
        "pourquoi": "Le jeu ne vérifie qu'un carnet qui s'exécute jusqu'au bout.",
        "que_faire": "Corrigez l'erreur signalée sous la cellule, puis soumettez. Cet essai n'est pas compté.",
        "action": None,
    },
    "M-ER-05": {
        "quoi": "Cette partie n'existe plus.",
        "pourquoi": "Elle a été supprimée, ou son dossier a été déplacé.",
        "que_faire": "Revenez à l'accueil pour choisir une autre partie.",
        "action": "accueil",
    },
    "M-ER-06": {
        "quoi": "Le fichier n'a pas pu être lu.",
        "pourquoi": "Ses caractères ne sont dans aucun encodage reconnu (le fichier est peut-être un Excel renommé).",
        "que_faire": "Ouvrez-le dans votre tableur et enregistrez-le en « CSV UTF-8 ».",
        "action": "choisir_fichier",
    },
    "M-ER-07": {
        "quoi": "Ce fichier est trop petit pour une mission.",
        "pourquoi": "Il faut au moins 2 colonnes et 30 lignes pour explorer et entraîner un modèle.",
        "que_faire": "Choisissez un fichier plus complet ou un exemple.",
        "action": "choisir_fichier",
    },
    "M-ER-08": {
        "quoi": "Cette colonne ne peut pas servir de cible : {raison}.",
        "pourquoi": "Le jeu doit pouvoir prédire une valeur qui varie et qui a un sens.",
        "que_faire": "Choisissez une autre colonne ; les colonnes pièges sont signalées.",
        "action": None,
    },
    "M-ER-09": {
        "quoi": "Une erreur imprévue s'est produite dans le jeu.",
        "pourquoi": "Ce n'est pas dû à votre code.",
        "que_faire": "Réessayez ; si elle revient, relancez le jeu. Votre partie est sauvegardée.",
        "action": "reessayer",
    },
    "M-ER-10": {
        "quoi": "Cette partie ne peut pas être ouverte.",
        "pourquoi": "Son fichier de sauvegarde est abîmé.",
        "que_faire": "Vos autres parties ne sont pas touchées ; vous pouvez la supprimer depuis l'accueil.",
        "action": "accueil",
    },
    "M-ER-11": {
        "quoi": "Ce fichier n'est plus disponible.",
        "pourquoi": "Il a été retiré du jeu, ou la page a été ouverte avant un relancement.",
        "que_faire": "Revenez à l'accueil pour choisir un fichier.",
        "action": "accueil",
    },
    # Ajout de Codo-1 (à valider par Concepto) : un CSV dont les lignes n'ont pas toutes le même nombre de colonnes,
    # classe d'erreur de lecture prévue par R-ER-21 (« séparateur ») que M-ER-06 ne décrit pas.
    "M-ER-12": {
        "quoi": "Le fichier n'a pas pu être lu comme un tableau.",
        "pourquoi": "Ses lignes n'ont pas toutes le même nombre de colonnes, ou son séparateur n'est pas reconnu.",
        "que_faire": "Ouvrez-le dans votre tableur et enregistrez-le en « CSV UTF-8 », une ligne par enregistrement.",
        "action": "choisir_fichier",
    },
    # Ajout de Codo-1 (à valider par Concepto) : la fiche d'un exemple n'est pas modifiable (réponse 409 de R-SC-07).
    "M-ER-13": {
        "quoi": "Ce dossier d'exemple a déjà sa fiche rédigée.",
        "pourquoi": "Le jeu fournit lui-même le dossier des exemples ; seule la fiche d'un fichier importé se modifie.",
        "que_faire": "Pour décrire votre propre fichier, importez-le depuis l'accueil.",
        "action": "accueil",
    },
    # Extension refusée (classeur Excel, document…) : M-ER-12 serait faux (lignes inégales, séparateur) pour ce cas.
    "M-ER-15": {
        "quoi": "Ce fichier n'est pas un fichier CSV.",
        "pourquoi": "Le jeu lit les tableaux enregistrés en texte (`.csv`, `.tsv` ou `.txt`) ; un classeur Excel "
                    "(`.xlsx`, `.xls`) ou un autre document n'en est pas un.",
        "que_faire": "Ouvrez-le dans votre tableur, enregistrez-le en « CSV UTF-8 », puis importez ce nouveau fichier.",
        "action": "choisir_fichier",
    },
}
"""Les messages M-ER de l'API, par identifiant."""

ACTIONS = ("reessayer", "relancer_noyau", "choisir_fichier", "accueil")
"""Boutons que le client sait afficher (`action`) ; `None` : aucun bouton."""


def detail(ident: str, code: str | None = None, **champs) -> dict:
    """Corps `detail` du message `ident` (R-ER-24) ; `champs` remplit les `{raison}` du texte ; `code` : code court
    de diagnostic du repli « Détails techniques » (`E-LECTURE-03`), sans texte d'exception."""
    modele = MESSAGES[ident]
    return {"id": ident, "quoi": modele["quoi"].format(**champs), "pourquoi": modele["pourquoi"],
            "que_faire": modele["que_faire"], "action": modele["action"], "code": code}


def erreur(statut: int, ident: str, code: str | None = None, **champs) -> HTTPException:
    """`HTTPException` de code `statut` portant le message `ident` ; à lever avec `raise erreur(...) from None`."""
    return HTTPException(statut, detail(ident, code, **champs))
