"""Récit du jeu (EF-18, docs/specs/scenario-intro.md) : le cabinet, ses personnages, le dossier du client, et les
textes qui en découlent (lettre, ordre de mission, récit des chapitres, bulles d'Inès, retour du jury, épilogue).

Deux sortes de dossiers :
- un **exemple** (fichier de `exemples/` qui a un dossier rédigé dans `mission_data/dossiers/<nom>.json`, R-SC-15) ;
- un **fichier importé**, décrit seulement par la fiche que le joueur a remplie (R-SC-07), éventuellement vide.

Tout texte produit ici est du texte brut : l'interface l'échappe à l'affichage (R-SEC-09). Pour un fichier importé,
rien n'invente un fait sur son sujet (R-SC-16) : les textes sont des modèles remplis avec la fiche et les faits
mesurés sur le fichier ; un champ vide prend une formule neutre, jamais un trou ni un `{…}`.
"""
from __future__ import annotations

import copy
import json
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .missions.semaine3 import LIBELLES as LIBELLES_MODELES

RACINE = Path(__file__).resolve().parent.parent
EXEMPLES = RACINE / "exemples"
DOSSIERS = Path(__file__).resolve().parent / "dossiers"

CABINET = "Clairval Conseil"
CHEFFE = {"nom": "Inès Garnier", "role": f"Cheffe de projet · {CABINET}"}
SENIOR = {"nom": "Nadia Dumont", "role": f"Data scientist senior · {CABINET}"}  # D-39 : pas deux Claire au jury
CLIENT_NEUTRE = "Votre client"
FONCTION_NEUTRE = "Direction métier"
LIGNE_NEUTRE = "une observation"
LIGNES_NEUTRE = "observations"

SECTEURS = ("santé", "assurance", "commerce", "industrie", "transport", "énergie", "finance", "éducation", "sport",
            "public", "autre")
DECISIONS = ("fixer un prix", "prévoir une demande", "repérer un risque", "cibler une action",
             "comprendre un phénomène", "autre")
SECTEUR_FORMULE = {
    "santé": "de la santé", "assurance": "de l'assurance", "commerce": "du commerce", "industrie": "de l'industrie",
    "transport": "des transports", "énergie": "de l'énergie", "finance": "de la finance",
    "éducation": "de l'éducation", "sport": "du sport", "public": "du service public",
}
"""R-SC-17 : seule influence du secteur, une formule fermée de la lettre (« autre » n'en a pas)."""

# R-SC-14 : phrase de la carte de chaque chapitre ; `{lignes}` = ce que représente une ligne, au pluriel.
RECITS = {
    "s1": "Le client veut d'abord savoir ce que contient son fichier et s'il est fiable.",
    "s2": "Le fichier est propre : préparons-le pour un modèle et posons une première prévision, simple et honnête.",
    "s3": "Améliorons le modèle, comparons les candidats et rendons une recommandation que le client peut défendre.",
    "annexe": "Le client a lu notre rapport ; il pose des questions plus pointues.",
    "atelier": "Le client veut pouvoir refaire le calcul lui-même : on lui livre un outil propre.",
    "nonsup": "Le client voudrait des groupes parmi ses {lignes} pour adapter son offre.",
    "prod": "Le modèle tourne chez le client depuis quelques mois : est-il toujours fiable ?",
    "temps": "Le client veut prévoir les prochaines semaines.",
    "reco": "Le client veut proposer à chacun ce qui lui conviendra le mieux.",
}

# R-SC-12 : bulle d'Inès à la première ouverture d'un chapitre, deux ou trois phrases.
BULLES = {
    "s1": "Bienvenue sur ce dossier. Commençons par ouvrir l'export du client et vérifier ce qu'il contient vraiment : "
          "doublons, cases vides, valeurs étranges. Le client attend un constat fiable à la fin de la semaine.",
    "s2": "Nous savons maintenant ce que vaut ce fichier. Préparons les colonnes pour un modèle, puis posons une "
          "première prévision simple et honnête, en gardant des données à part pour la juger.",
    "s3": "Le premier modèle tient debout ; il faut maintenant l'améliorer sans se tromper soi-même. Comparez les "
          "candidats sur une mesure honnête, puis préparez une recommandation que le client pourra défendre.",
    "annexe": "Le client a lu notre rapport et revient avec des questions plus pointues. Nous allons pousser la "
              "classification et la régression plus loin que ce que demandait le brief.",
    "atelier": "Le client veut pouvoir refaire le calcul lui-même. Reprenons les fondamentaux de NumPy et de Pandas "
               "pour lui livrer un outil propre et lisible.",
    "nonsup": "Le client voudrait des groupes parmi ses {lignes} pour adapter son offre. Cette fois, aucune bonne "
              "réponse n'est étiquetée : à nous de trouver des groupes utiles et de les décrire en mots simples.",
    "prod": "Le modèle tourne chez le client depuis quelques mois. Les données d'aujourd'hui ressemblent-elles encore "
            "à celles de l'apprentissage ? Mesurons la dérive avant de décider s'il faut réentraîner.",
    "temps": "Le client veut prévoir les prochaines semaines. Avec des dates, l'ordre des lignes compte : on ne "
             "mélange plus le passé et le futur.",
    "reco": "Le client veut proposer à chacun ce qui lui conviendra le mieux. Construisons des recommandations, puis "
            "vérifions qu'elles servent vraiment ceux qui les reçoivent.",
}

NOTE_INES = [
    "Regardons le fichier ensemble et choisissons ce que nous allons prédire.",
    "L'export que nous avons reçu est brut : doublons, cases vides, saisies irrégulières… C'est normal : le "
    "nettoyer fait partie du travail, et le fichier d'origine ne sera pas modifié.",
]
"""R-SC-08 : note d'Inès sous la lettre ; elle annonce honnêtement le fichier abîmé (EF-04)."""

SEMAINES = [
    {"numero": 1, "objectif": "Explorer et nettoyer : comprendre ce que représente chaque ligne et fiabiliser "
                              "le fichier",
     "soutenance": "Soutenance sur la fiabilité du fichier et vos premiers constats"},
    {"numero": 2, "objectif": "Préparer et prévoir : choisir les informations utiles et poser un premier modèle, "
                              "simple et honnête",
     "soutenance": "Soutenance sur la méthode et le premier modèle"},
    {"numero": 3, "objectif": "Améliorer et conclure : comparer les candidats et rendre une recommandation",
     "soutenance": "Soutenance finale, devant le client"},
]
SOUTENANCES = ("s1.soutenance", "s2.soutenance", "s3.soutenance")
"""Soutenances du parcours principal, une par semaine ; la dernière ouvre l'épilogue (R-SC-13)."""


# ---------------------------------------------------------------------------
# Fiche du dossier (R-SC-07)
# ---------------------------------------------------------------------------
class Fiche(BaseModel):
    """Fiche d'un fichier importé, saisie par le joueur : tout est facultatif (absent, `null` ou `""`).

    Schéma fermé : une clé inconnue, une valeur hors liste ou trop longue est refusée (422) avant toute écriture.
    """
    model_config = ConfigDict(extra="forbid")

    client: str | None = Field(None, max_length=80)
    secteur: Literal[SECTEURS + ("",)] | None = None
    ligne: str | None = Field(None, max_length=80)  # D-38
    decision: Literal[DECISIONS + ("",)] | None = None
    decision_autre: str | None = Field(None, max_length=120)

    def propre(self) -> dict:
        """Champs renseignés seulement, sans espaces autour : c'est ce que garde `partie.json`."""
        return {k: v.strip() for k, v in self.model_dump().items() if isinstance(v, str) and v.strip()}


# ---------------------------------------------------------------------------
# Dossiers
# ---------------------------------------------------------------------------
def nom_exemple(chemin) -> str | None:
    """Nom de l'exemple si `chemin` est un fichier de `exemples/` muni d'un dossier rédigé, sinon `None`.

    On juge l'emplacement, pas le nom : un `assurance.csv` importé n'est pas l'exemple (R-SC-16).
    """
    try:
        p = Path(chemin).resolve()
    except (OSError, ValueError):
        return None
    if p.parent != EXEMPLES.resolve():
        return None
    return p.stem if (DOSSIERS / f"{p.stem}.json").is_file() else None


@lru_cache(maxsize=None)
def _charger(nom: str) -> dict:
    """Lit une fois le dossier JSON d'un exemple ; le cache évite de relire le fichier à chaque requête."""
    return json.loads((DOSSIERS / f"{nom}.json").read_text(encoding="utf-8"))


def exemple(nom: str) -> dict:
    """Dossier rédigé d'un exemple (copie : l'appelant peut la modifier)."""
    return copy.deepcopy(_charger(nom))


def presentation(nom: str, colonnes: bool = False) -> dict:
    """Ce que l'accueil et le cadrage montrent d'un exemple ; `colonnes` ajoute le sens de chaque colonne."""
    d = exemple(nom)
    vue = {k: d[k] for k in ("organisation", "secteur", "interlocuteur", "ligne", "question", "decision", "cible")}
    if colonnes:
        vue["colonnes"] = d["colonnes"]
    return vue


def _sans_point_final(texte: str) -> str:
    """Retire la ponctuation finale d'un texte saisi, pour l'insérer au milieu d'une phrase de la lettre."""
    return texte.strip().rstrip(".;,!").rstrip()


def resoudre(exemple_nom: str | None, fiche: dict | None, cible: str | None) -> dict:
    """Dossier résolu d'une partie ou d'un fichier : tous les champs remplis, formules neutres à défaut (R-SC-16).

    `cible` est la colonne retenue (`None` avant le cadrage) ; pour un exemple sans cible, sa cible suggérée.
    `decision` est un groupe infinitif (« fixer des tarifs justes et explicables ») qui se place après « pour ».
    """
    if exemple_nom:
        d = exemple(exemple_nom)
        return {"exemple": exemple_nom, "organisation": d["organisation"], "secteur": d["secteur"],
                "interlocuteur": dict(d["interlocuteur"]), "ligne": d["ligne"], "lignes": d["lignes"],
                "question": d["question"], "decision": d["decision"], "decision_choisie": True,
                "cible": cible or d["cible"], "objet": d["objet"]}
    f = fiche or {}
    decision = f.get("decision_autre") if f.get("decision") == "autre" else f.get("decision")
    decision = _sans_point_final(decision) if decision else ""
    ligne = _sans_point_final(f.get("ligne", ""))
    if cible:
        question = f"Prévoir {cible} pour {decision}" if decision else f"Mieux comprendre et prévoir {cible}"
        neutre = f"mieux comprendre et prévoir {cible}"
    else:
        question = "Que révèle ce fichier, et que permet-il de prévoir ?"
        neutre = "mieux comprendre ce que révèlent ces données"
    return {"exemple": None, "organisation": f.get("client") or CLIENT_NEUTRE,
            "secteur": f.get("secteur") or "Secteur non précisé",
            "interlocuteur": {"nom": CLIENT_NEUTRE, "fonction": FONCTION_NEUTRE},
            "ligne": ligne or LIGNE_NEUTRE, "lignes": pluriel(ligne) if ligne else LIGNES_NEUTRE,
            "question": question, "decision": decision or neutre, "decision_choisie": bool(decision),
            "cible": cible, "objet": "Analyse de nos données"}


def public(d: dict) -> dict:
    """Le dossier résolu tel que l'API le montre (sans les drapeaux internes)."""
    return {k: v for k, v in d.items() if k not in ("decision_choisie", "exemple")}


_ARTICLES = ("un ", "une ", "le ", "la ", "les ", "des ", "chaque ", "l'", "l\u2019")
_COUPURES = {"de", "du", "des", "à", "au", "aux", "en", "par", "pour", "sur", "avec", "dans", "sans", "chez", "et",
             "ou", "qui", "que"}
_PLURIELS_EN_S = {"bal", "carnaval", "festival", "chacal", "récital", "régal", "cal"}


def pluriel(groupe: str) -> str:
    """Pluriel d'un groupe nominal saisi (« un patient » → « patients », « une journée d'ouverture » →
    « journées d'ouverture ») : article retiré, puis chaque mot mis au pluriel jusqu'au premier mot de liaison
    (« de », « pour »…), qui ouvre un complément laissé tel quel. Règle simple, suffisante pour un libellé."""
    t = groupe.strip()
    for a in _ARTICLES:
        if t.lower().startswith(a):
            t = t[len(a):]
            break
    mots, coupe = [], False
    for m in t.split(" "):
        bas = m.lower()
        if not coupe and (not m or bas in _COUPURES or bas.startswith(("d'", "d\u2019", "l'", "l\u2019"))
                          or not m[0].isalpha()):
            coupe = bool(m)
        mots.append(m if coupe or not m else _pluriel_mot(m))
    return " ".join(mots) or LIGNES_NEUTRE


def _pluriel_mot(m: str) -> str:
    """Pluriel d'un mot français selon les règles courantes : -s, -x, -z invariables ; -au, -eu en -x ;
    -al en -aux sauf les exceptions de `_PLURIELS_EN_S` ; -s sinon."""
    bas = m.lower()
    if bas[-1] in "sxz":
        return m
    if bas.endswith(("au", "eu")):
        return m + "x"
    if bas.endswith("al") and bas not in _PLURIELS_EN_S:
        return m[:-2] + "aux"
    return m + "s"


def _nombre(n: int) -> str:
    """Entier à la française, espace fine insécable entre les milliers (1 338 → « 1 338 »)."""
    return f"{int(n):,}".replace(",", "\u202f")


def _client_designation(d: dict) -> str:
    """« Marc Roussel (Mutuelle Horizon Santé) », « Votre client (Brasserie du Port) » ou « votre client »."""
    nom = d["interlocuteur"]["nom"]
    if d["organisation"] == nom:
        return nom[0].lower() + nom[1:] if nom == CLIENT_NEUTRE else nom
    return f"{nom} ({d['organisation']})"


# ---------------------------------------------------------------------------
# Personnages (R-SC-02 à 04, R-SC-18)
# ---------------------------------------------------------------------------
def membre_client(d: dict) -> dict:
    """Le client du dossier, tel qu'il signe ou siège au jury : nom, et fonction suivie de l'organisation."""
    inter = d["interlocuteur"]
    role = inter["fonction"] if d["organisation"] == inter["nom"] else f"{inter['fonction']} · {d['organisation']}"
    return {"nom": inter["nom"], "role": role}


def membres_jury(d: dict) -> list[dict]:
    """Le jury de soutenance (R-SC-04) : Inès Garnier, la data scientist senior du cabinet, le client du dossier."""
    return [dict(CHEFFE), dict(SENIOR), membre_client(d)]


def personne(demandeur: str, d: dict) -> dict:
    """Qui formule la demande d'une mission (R-SC-18) : la cheffe de projet, le client du dossier, ou le jury."""
    if demandeur == "client":
        return {**membre_client(d), "demandeur": "client"}
    if demandeur == "jury":
        return {"nom": "Le jury", "role": f"Inès Garnier, Nadia Dumont et {_client_designation(d)}",
                "demandeur": "jury", "membres": membres_jury(d)}
    return {**CHEFFE, "demandeur": "cheffe"}


# ---------------------------------------------------------------------------
# Lettre du client (R-SC-08) et ordre de mission (R-SC-10)
# ---------------------------------------------------------------------------
def lettre(d: dict, fichier: dict, fiche: dict | None = None) -> dict:
    """Lettre du client avant le cadrage. `fichier` : `nom` (nom du fichier), `lignes`, `colonnes` mesurés.

    Un exemple a sa lettre rédigée ; un fichier importé reçoit une lettre construite par modèles (R-SC-16).
    """
    if d["exemple"]:
        texte = exemple(d["exemple"])["lettre"]
        paragraphes = [texte] if isinstance(texte, str) else list(texte)
        objet = d["objet"]
    else:
        paragraphes = _lettre_importee(d, fichier, fiche or {})
        objet = f"Analyse du fichier {fichier['nom']}"
    inter = d["interlocuteur"]
    return {"expediteur": {"nom": inter["nom"], "fonction": inter["fonction"], "organisation": d["organisation"]},
            "destinataire": CABINET, "objet": objet, "paragraphes": paragraphes,
            "formule": "Avec mes remerciements,", "note": list(NOTE_INES)}


def _lettre_importee(d: dict, fichier: dict, fiche: dict) -> list[str]:
    """Paragraphes de la lettre d'un fichier importé (R-SC-16) : composés depuis le dossier résolu `d`, le
    fichier (`nom`, `lignes`, `colonnes`) et la fiche ; une information absente de la fiche est omise."""
    debut = f"Au nom de {fiche['client']}, nous" if fiche.get("client") else "Nous"
    p1 = (f"{debut} confions à {CABINET} le fichier «\u00a0{fichier['nom']}\u00a0», qui compte "
          f"{_nombre(fichier['lignes'])} lignes et {_nombre(fichier['colonnes'])} colonnes.")
    if d["ligne"] != LIGNE_NEUTRE:
        p1 += f" Chaque ligne y représente {d['ligne']}."
    if SECTEUR_FORMULE.get(fiche.get("secteur", "")):
        p1 += f" Nous travaillons dans le secteur {SECTEUR_FORMULE[fiche['secteur']]}."
    if d["decision_choisie"]:
        p2 = f"Votre analyse doit nous aider à {d['decision']}."
    else:
        p2 = "Nous aimerions mieux comprendre ce que révèlent ces données, et ce qu'elles permettent de prévoir."
    p2 += " Votre recommandation devra aussi dire ce que les données ne permettent pas d'affirmer."
    p3 = ("Nous attendons d'abord un constat sur la fiabilité du fichier, puis un modèle comparé, enfin une "
          "recommandation argumentée. La mission dure trois semaines, avec une soutenance à la fin de chaque semaine.")
    return [p1, p2, p3]


def _nature(tache) -> str:
    """Ce que le modèle devra prévoir, en mots du client : un nombre, ou une classe parmi k."""
    if tache.type == "regression":
        return "un nombre"
    k = len(tache.classes)
    return "une classe parmi deux" if k == 2 else f"une classe parmi {k}"


def ordre(d: dict, ctx, bareme: str) -> dict:
    """Ordre de mission (R-SC-10), à partir du dossier et de ce que le jeu a déduit du fichier (`ctx`)."""
    t = ctx.tache
    cible = ctx.cible
    if d["decision_choisie"]:
        question = f"Prévoir {cible} — {_nature(t)} — pour {d['decision']}."
    else:
        question = f"Prévoir {cible} — {_nature(t)} — et comprendre ce qui fait varier cette colonne."
    deductions = []
    if t.type == "regression":
        deductions.append(f"Tâche principale · prévoir un nombre : nous comparerons plusieurs méthodes de régression "
                          f"pour prédire `{cible}`.")
    else:
        deductions.append(f"Tâche principale · classer : nous comparerons plusieurs méthodes de classification pour "
                          f"prédire `{cible}` ({len(t.classes)} classes).")
    if ctx.annexe is not None:
        genre = "prévoir un nombre" if ctx.annexe.type == "regression" else "classer"
        deductions.append(f"Tâche annexe · {genre} : nous travaillerons aussi à "
                          f"{_sans_point_final(ctx.annexe.description)}.")
    else:
        deductions.append("Tâche annexe · aucune : ce fichier ne permet pas de seconde tâche ; les missions qui en "
                          "dépendent resteront visibles, avec leur raison.")
    if ctx.pieges:
        n = len(ctx.pieges)
        liste = " ; ".join(f"`{p['colonne']}` ({_sans_point_final(p['raison'])})" for p in ctx.pieges)
        deductions.append(f"Colonnes pièges · {n} détectée{'s' if n > 1 else ''} : {liste}. Vous déciderez quoi en "
                          "faire.")
    else:
        deductions.append("Colonnes pièges · aucune détectée : aucune colonne ne ressemble à un identifiant, à un "
                          "texte libre, à une constante ou à une fuite de la cible.")
    deductions.append("Export abîmé · à nettoyer : le jeu a préparé une copie du fichier avec des doublons, des cases "
                      "vides et des saisies irrégulières ; le fichier d'origine reste intact.")
    return {"cabinet": CABINET, "client": d["organisation"], "interlocuteur": d["interlocuteur"]["nom"],
            "duree": "trois semaines", "question": question, "deductions": deductions,
            "semaines": copy.deepcopy(SEMAINES), "bareme": bareme,
            "conclusion": "Inès Garnier vous accompagne à chaque étape. Le client attend une décision, pas seulement "
                          "un chiffre."}


def bareme(points: int, indice: int, essai: int, plancher: int) -> str:
    """Le barème en une phrase, à partir des constantes de `partie.py` (aucun chiffre écrit en dur)."""
    return (f"{points} points au départ ; indice −{indice} ; essai raté après le premier −{essai} ; solution "
            f"consultée : 0. Une mission réussie rapporte au moins {plancher} points, et le meilleur score est gardé.")


# ---------------------------------------------------------------------------
# Carte : récit, bulles, semaine en cours (R-SC-11, 12, 14)
# ---------------------------------------------------------------------------
def recit(cid: str, d: dict) -> str:
    """Phrase de récit d'un chapitre sur la carte (R-SC-14)."""
    return RECITS[cid].format(lignes=d["lignes"])


def bulle(cid: str, d: dict) -> str:
    """Bulle d'Inès à la première ouverture d'un chapitre (R-SC-12)."""
    return BULLES[cid].format(lignes=d["lignes"])


def soutenance_passee(missions: dict, mid: str) -> bool:
    """Une soutenance compte pour le récit dès qu'une soumission a été jugée juste (réussie, ou rejouée après la
    solution) : la vérification a alors enregistré un résultat."""
    s = missions.get(mid) or {}
    return s.get("resultat") is not None and s.get("statut") in ("reussie", "vue")


def semaine(missions: dict) -> int | None:
    """Semaine en cours (R-SC-11) : la première dont la soutenance n'est pas passée ; `None` une fois les trois
    passées (le dossier est livré)."""
    for numero, mid in enumerate(SOUTENANCES, start=1):
        if not soutenance_passee(missions, mid):
            return numero
    return None


# ---------------------------------------------------------------------------
# Retour du jury (R-SC-12, D-41) et épilogue (R-SC-13)
# ---------------------------------------------------------------------------
def _citer(colonnes: list[str]) -> str:
    """Énumère des noms de colonnes entre guillemets français : « a », « b » et « c »."""
    noms = [f"«\u00a0{c}\u00a0»" for c in colonnes]
    return noms[0] if len(noms) == 1 else ", ".join(noms[:-1]) + " et " + noms[-1]


def jury(cid: str, d: dict, resultats: dict) -> dict:
    """Retour du jury après la soutenance réussie du chapitre `cid` : exactement une phrase par membre (D-41),
    tirée des résultats du joueur quand ils existent (`resultats` : identifiant de mission → résultat retenu)."""
    def r(mid: str) -> dict:  # résultat retenu d'une mission, vide tant qu'elle n'est pas réussie
        return resultats.get(mid) or {}

    note = r(f"{cid}.soutenance")
    bonnes = f"{note['bonnes']} bonnes réponses sur {note['total']}" if "bonnes" in note else None
    if cid == "s1":
        nettoyage = r("s1.nettoyer")
        if nettoyage.get("retirees"):
            ines = (f"Vous avez gardé {_nombre(nettoyage['lignes'])} lignes fiables après en avoir retiré "
                    f"{_nombre(nettoyage['retirees'])} : nous pouvons construire sur cette base.")
        else:
            ines = ("Vous avez su dire ce que vaut ce fichier avant de vouloir le modéliser : c'est par là qu'il "
                    "fallait commencer.")
        variable = r("s1.groupby").get("variable")
        nadia = (f"Les écarts que vous avez relevés selon «\u00a0{variable}\u00a0» sont un bon point de départ ; "
                 "vérifions en semaine 2 qu'ils aident vraiment la prévision." if variable else
                 "Vos constats sont chiffrés et prouvés par un graphique ; vérifions en semaine 2 qu'ils aident "
                 "vraiment la prévision.")
        client = "Je sais maintenant ce que contient notre fichier, et à quel point nous pouvons nous y fier."
        suite = "Semaine 2 : préparer les données pour un modèle et poser une première prévision, simple et honnête."
    elif cid == "s2":
        ines = (f"Avec {bonnes}, vous avez montré que la méthode est comprise ; gardez cette rigueur pour la dernière "
                "semaine." if bonnes else
                "Vous avez montré que la méthode est comprise ; gardez cette rigueur pour la dernière semaine.")
        ecartees = r("s2.roles").get("ecartees") or []
        nadia = (f"Vous avez écarté {_citer(ecartees)} avant de modéliser : c'est ce qui rend votre première "
                 "prévision honnête." if ecartees else
                 "Comparez toujours votre modèle au modèle naïf : un progrès ne se mesure qu'à côté d'une référence "
                 "simple.")
        client = ("Je comprends mieux ce que nous pouvons prévoir ; pour décider, j'aurai besoin d'une "
                  "recommandation et de ses limites.")
        suite = ("Semaine 3 : améliorer le modèle, comparer les candidats et rendre une recommandation que le client "
                 "peut défendre.")
    elif cid == "s3":
        ines = (f"Vous avez défendu vos choix devant le client avec {bonnes}, en annonçant les limites avant "
                "qu'on vous les demande." if bonnes else
                "Vous avez défendu vos choix devant le client, en annonçant les limites avant qu'on vous les demande.")
        modele = r("s3.choix").get("modele")
        nadia = (f"Recommander «\u00a0{LIBELLES_MODELES.get(modele, modele)}\u00a0», mesuré sur un test que vous "
                 "n'aviez jamais touché, est un choix solide et défendable." if modele else
                 "Votre score annoncé vient d'un test que vous n'aviez jamais touché : c'est la seule mesure qui "
                 "compte devant un client.")
        client = (f"Nous allons nous appuyer sur votre recommandation pour {d['decision']}, en gardant en tête les "
                  "limites que vous avez signalées.")
        suite = ("Le dossier est livré : le client reviendra avec d'autres questions, dans les chapitres "
                 "d'approfondissement.")
    else:
        ines = "Vous avez tenu le niveau d'exigence du parcours principal sur un sujet plus pointu, et cela se voit."
        nadia = ("Votre démarche mesure avant d'agir et annonce ses limites : c'est exactement ce qu'on attend d'un "
                 "travail livré à un client.")
        client = "Nous savons maintenant quoi surveiller, et quand faire de nouveau appel à vous."
        suite = "D'autres chapitres d'approfondissement restent ouverts sur la carte."
    membres = membres_jury(d)
    for m, texte in zip(membres, (ines, nadia, client)):
        m["texte"] = texte
    return {"membres": membres, "suite": suite}


def epilogue(d: dict, resultats: dict, bilan: dict) -> dict:
    """Épilogue après la soutenance finale (R-SC-13) : lettre de remerciement du client, qui reprend la
    recommandation du joueur, bilan de la mission et invitation aux chapitres d'approfondissement.
    `bilan` : `missions` (réussies), `xp`, `competences` (travaillées avec succès)."""
    modele = (resultats.get("s3.choix") or {}).get("modele")
    if modele:
        reco = (f"Vous nous recommandez de retenir le modèle «\u00a0{LIBELLES_MODELES.get(modele, modele)}\u00a0», "
                "mesuré sur des données mises de côté, et d'en surveiller régulièrement les écarts avant toute "
                "décision.")
    else:
        reco = ("Vous nous recommandez d'utiliser le modèle livré en connaissant ses limites, et d'en surveiller "
                "régulièrement les écarts avant toute décision.")
    inter = d["interlocuteur"]
    paragraphes = [
        f"Merci pour le travail mené par {CABINET} ces trois dernières semaines.",
        reco + " Cette prudence nous aide à utiliser le résultat sans lui faire dire plus qu'il ne peut.",
        "Votre dossier rend visibles la qualité du fichier, les choix de préparation, le niveau d'erreur et les "
        f"limites de la prévision : il nous aidera à {d['decision']}.",
    ]
    lettre_finale = {"expediteur": {"nom": inter["nom"], "fonction": inter["fonction"],
                                    "organisation": d["organisation"]},
                     "destinataire": CABINET, "objet": "Livraison du dossier", "paragraphes": paragraphes,
                     "formule": "Avec toute notre reconnaissance,",
                     "note": ["Bravo : ce dossier est livré, et le client a ce qu'il lui faut pour décider."]}
    return {"lettre": lettre_finale, "bilan": dict(bilan),
            "invitation": "Le client revient avec d'autres questions : les chapitres d'approfondissement vous "
                          "attendent sur la carte."}
