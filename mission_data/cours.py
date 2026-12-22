"""Les cours du jeu (docs/specs/cours.md, EF-15) : table des thèmes, lecture des fichiers, « Dans le jeu ».

Un cours est un notebook du jeu sur une notion du métier : `mission_data/cours/<id>.md` (Markdown restreint, rendu
par la page), son lexique `lexique.md`, ses sorties pré-calculées `sorties/<id>.json` (R-CO-13) et ses schémas
`figures/*.png` (R-CO-14). Le jeu n'exécute rien à la lecture : tout se lit dans des fichiers que le jeu lui-même
livre. Les fichiers sont relus à chaque requête (20 petits fichiers : aucun cache à invalider, R-CO-24).

Rien de ce qui arrive du réseau ne construit un chemin de disque (R-CO-31) : un identifiant n'est servi que s'il
figure dans `THEMES`, et le nom d'une image que s'il a la forme de `NOM_IMAGE`.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

DOSSIER = Path(__file__).resolve().parent / "cours"
FIGURES = DOSSIER / "figures"
SORTIES = DOSSIER / "sorties"
LEXIQUE = DOSSIER / "lexique.md"

NOM_IMAGE = re.compile(r"^[a-z0-9][a-z0-9-]*\.png$")
"""Nom d'image admis (R-CO-14, `R-SEC-14`) : tout autre nom n'est pas servi."""

M_CO_01 = "Ce cours n'est pas disponible. Les missions restent jouables."
M_CO_02 = "Cours introuvable."

# (id, titre affiché, phrase de présentation, compétences). L'ordre est celui de la mission (R-CO-01).
THEMES: list[tuple[str, str, str, list[str]]] = [
    ("mission", "Comprendre la demande du client",
     "Lire un brief, repérer la question posée et ce que le client fera de la réponse.", ["prep.roles"]),
    ("lire", "Ouvrir et parcourir un tableau",
     "Charger un fichier CSV, le regarder de près et en extraire les lignes et les colonnes utiles.",
     ["pd.lecture", "pd.apercu", "pd.selection"]),
    ("calculer", "Calculer sur des colonnes entières",
     "Faire des calculs sur des milliers de valeurs d'un coup, sans écrire de boucle.",
     ["np.tableaux", "np.masques", "np.vectorisation", "np.axes", "np.broadcasting", "np.algebre",
      "np.simulation"]),
    ("nettoyer", "Réparer un fichier abîmé",
     "Traiter les cases vides, les doublons, les mauvais types et les textes en désordre.",
     ["pd.manquants", "pd.doublons", "pd.types", "pd.textes"]),
    ("resumer", "Résumer, croiser, assembler",
     "Calculer des totaux par groupe, croiser deux colonnes et réunir plusieurs tableaux.",
     ["pd.groupby", "pd.pivot", "pd.fusion", "pd.export"]),
    ("decrire", "Décrire une colonne",
     "Résumer une colonne par quelques chiffres, repérer les valeurs étranges et la dessiner.",
     ["eda.descriptif", "eda.aberrants", "eda.graph_univarie"]),
    ("liens", "Chercher des liens entre colonnes",
     "Mesurer si deux colonnes varient ensemble et le montrer sur un graphique.",
     ["eda.correlations", "eda.graph_bivarie"]),
    ("raconter", "Raconter ce que disent les données",
     "Transformer des chiffres en constats clairs, pour quelqu'un qui n'est pas spécialiste.",
     ["eda.storytelling", "eda.constats", "metier.vulgarisation"]),
    ("preparer", "Préparer les données pour un modèle",
     "Combler les trous, transformer le texte en nombres et mettre les colonnes à la même échelle.",
     ["prep.imputation", "prep.encodage", "prep.echelle", "prep.features"]),
    ("evaluer", "Juger un modèle honnêtement",
     "Séparer apprentissage et test, se donner un point de comparaison et éviter de se tromper soi-même.",
     ["prep.decoupage", "pipe.baseline", "pipe.surapprentissage", "pipe.cv", "pipe.fuite"]),
    ("nombre", "Prédire un nombre (régression)",
     "Prédire une quantité, mesurer l'erreur et comprendre ce que le modèle a retenu.",
     ["reg.metriques", "reg.simple", "reg.multiple", "reg.coefficients", "reg.residus", "reg.regularisation",
      "reg.polynome", "reg.multicolinearite", "reg.hypotheses"]),
    ("categorie", "Prédire une catégorie (classification)",
     "Prédire une réponse parmi quelques choix et juger la qualité des erreurs commises.",
     ["clf.logistique", "clf.metriques", "clf.confusion", "clf.arbres", "clf.desequilibre", "clf.roc"]),
    ("regler", "Assembler et régler un modèle",
     "Enchaîner les étapes dans un pipeline et chercher les meilleurs réglages sans tricher.",
     ["pipe.pipeline", "pipe.grille", "pipe.aleatoire", "pipe.selection", "pipe.importance"]),
    ("ensembles", "Faire travailler plusieurs modèles ensemble",
     "Combiner de nombreux petits modèles pour en obtenir un plus solide.", ["ens.foret", "ens.boosting"]),
    ("conclure", "Conclure pour le client",
     "Dire si un écart compte vraiment, recommander une action et reconnaître les limites de l'étude.",
     ["metier.significatif", "metier.recommandation", "metier.limites"]),
    ("groupes", "Trouver des groupes",
     "Regrouper des lignes qui se ressemblent sans qu'on leur ait donné de réponse.",
     ["ns.kmeans", "ns.silhouette", "ns.cah", "ns.dbscan", "ns.segmentation"]),
    ("simplifier", "Simplifier et repérer l'inhabituel",
     "Résumer beaucoup de colonnes en deux ou trois, et trouver ce qui sort de l'ordinaire.",
     ["ns.acp", "ns.tsne", "ns.anomalies"]),
    ("service", "Mettre un modèle en service et le surveiller",
     "Sauvegarder un modèle, le faire répondre à des demandes et vérifier qu'il reste fiable dans le temps.",
     ["pipe.sauvegarde", "pipe.api", "pipe.suivi", "prod.qualite", "prod.ks", "prod.psi", "prod.prediction",
      "prod.tests", "prod.reentrainement", "prod.boucle"]),
    ("temps", "Prévoir dans le temps",
     "Lire une série de mesures datées, en séparer la tendance et les saisons, puis prévoir la suite.",
     ["ts.serie", "ts.decomposition", "ts.stationnarite", "ts.reference", "ts.arima", "ts.retards",
      "ts.validation"]),
    ("recommander", "Recommander",
     "Suggérer à chacun ce qui peut lui plaire, d'après ce que les autres ont aimé.",
     ["rc.matrice", "rc.metriques", "rc.popularite", "rc.collaboratif", "rc.contenu", "rc.factorisation",
      "rc.choix"]),
]

ETAPES: list[tuple[str, list[str]]] = [
    ("Comprendre", ["mission"]),
    ("Explorer", ["lire", "calculer", "nettoyer", "resumer", "decrire", "liens", "raconter"]),
    ("Préparer", ["preparer"]),
    ("Modéliser", ["evaluer", "nombre", "categorie", "regler", "ensembles"]),
    ("Conclure", ["conclure"]),
    ("Aller plus loin", ["groupes", "simplifier", "service", "temps", "recommander"]),
]
"""Les 6 étapes de la bibliothèque (R-CO-02)."""

PAR_ID = {t[0]: t for t in THEMES}
THEME_DE = {c: t[0] for t in THEMES for c in t[3]}
"""Thème qui enseigne chaque compétence (R-CO-01) : lu par `competences.py` pour le champ `cours`."""


class CoursIndisponible(Exception):
    """Fichier de cours absent ou illisible : M-CO-01, sans détail technique (R-CO-24)."""


def theme(cid: str) -> tuple[str, str, str, list[str]] | None:
    """Thème d'identifiant `cid`, `None` s'il n'est pas dans la liste : aucun accès disque n'a lieu avant ce
    contrôle (R-CO-31)."""
    return PAR_ID.get(cid)


def bibliotheque() -> dict:
    """Réponse de `GET /api/cours` : les 6 étapes et leurs thèmes (R-CO-22)."""
    return {"etapes": [{"nom": nom, "themes": [
        {"id": i, "titre": PAR_ID[i][1], "resume": PAR_ID[i][2], "competences": PAR_ID[i][3]} for i in ids]}
        for nom, ids in ETAPES]}


def _lire_texte(chemin: Path) -> str:
    """Texte d'un fichier du dossier des cours ; `CoursIndisponible` s'il manque ou s'il n'est pas lisible."""
    try:
        with open(chemin, encoding="utf-8") as f:
            return f.read()
    except (OSError, UnicodeDecodeError):
        raise CoursIndisponible(M_CO_01) from None


def lexique() -> dict:
    """Réponse de `GET /api/lexique` : chaque terme avec sa définition, son analogie et son thème (R-CO-07).

    Format de `lexique.md` : `## <terme>`, puis `Définition : …`, `Analogie : …` (facultative), `Thème : <id>`.
    """
    termes: list[dict] = []
    for ligne in _lire_texte(LEXIQUE).replace("\r", "").split("\n"):
        if ligne.startswith("## "):
            termes.append({"terme": ligne[3:].strip(), "definition": "", "analogie": "", "theme": ""})
            continue
        m = re.match(r"^(Définition|Analogie|Thème)\s*:\s*(.+)$", ligne.strip())
        if m and termes:
            termes[-1][{"Définition": "definition", "Analogie": "analogie", "Thème": "theme"}[m.group(1)]] = \
                m.group(2).strip()
    return {"termes": termes}


def sorties(cid: str) -> list[dict]:
    """Sorties pré-calculées du cours (`cellules` de `sorties/<id>.json`), `[]` si le fichier manque ou est illisible :
    la page affiche alors M-CO-06 à la place de chaque résultat (R-CO-24)."""
    try:
        donnees = json.loads(_lire_texte(SORTIES / f"{cid}.json"))
    except (CoursIndisponible, ValueError):
        return []
    cellules = donnees.get("cellules") if isinstance(donnees, dict) else None
    if not isinstance(cellules, list):
        return []
    # Les tables sont stockées avec leur grille seule : le HTML est reconstruit ici, selon le schéma fermé de
    # `rendu`, comme pour la sortie d'un noyau (R-SEC-23). Un fichier de sorties n'est donc jamais cru sur parole.
    from . import rendu

    propres = []
    for c in cellules:
        if not isinstance(c, dict):
            return []
        try:
            propres.append({**c, "sorties": rendu.reprendre_sorties(c.get("sorties") or []),
                            "resultat": rendu.completer(c["resultat"]) if c.get("resultat") else None})
        except (TypeError, ValueError, KeyError):
            return []
    return propres


def dans_le_jeu(competences: list[str]) -> dict:
    """Bloc « Dans le jeu » de chaque compétence, calculé depuis le catalogue des missions (R-CO-09) : les
    missions qui la travaillent, avec leur titre. Jamais écrit dans un fichier de cours."""
    from .missions import TOUTES

    return {c: {"missions": [{"id": m.id, "titre": m.titre} for m in TOUTES if c in m.competences]}
            for c in competences}


def cours(cid: str) -> dict:
    """Réponse de `GET /api/cours/{id}` pour un identifiant déjà validé : titre, Markdown du fichier, sorties,
    « Dans le jeu ». Lève `CoursIndisponible` si le fichier du cours manque (M-CO-01)."""
    _, titre, _, competences = PAR_ID[cid]
    return {"id": cid, "titre": titre, "texte": _lire_texte(DOSSIER / f"{cid}.md"), "sorties": sorties(cid),
            "dans_le_jeu": dans_le_jeu(competences)}


def chemin_image(dossier: str, nom: str, cid: str | None = None) -> Path | None:
    """Chemin d'une image servie sous `/static/cours/` : `figures/<nom>` ou `sorties/<cid>/<nom>`.

    `None` si le thème ou le nom ne respectent pas les formes admises ou si le fichier manque : seuls des PNG de
    ces deux dossiers sont servis, jamais le Markdown ni le JSON (R-CO-31)."""
    if not NOM_IMAGE.match(nom):
        return None
    if dossier == "figures":
        chemin = FIGURES / nom
    elif dossier == "sorties" and cid in PAR_ID:
        chemin = SORTIES / cid / nom
    else:
        return None
    return chemin if chemin.is_file() else None
