"""Serveur local de Mission Data : API JSON et interface web.

Toute requête passe d'abord par la garde de `securite.py` (hôte, session, requêtes intersites : R-SEC-01 à 03).
Le serveur ne sert rien tant que `configurer` n'a pas été appelé : `__main__.main()` le fait à chaque lancement.
"""
from __future__ import annotations

import mimetypes
import re
import secrets
import threading
import traceback
import warnings
from pathlib import Path
from typing import BinaryIO

import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import aide_bac
from . import cours as C
from . import donnees as D
from . import erreurs
from . import messages as MSG
from . import preferences as PREF
from . import reception
from . import recit as R
from .competences import COMPETENCES, DOMAINES
from .contexte import CibleRefusee
from .missions import PAR_ID
from .missions import prechauffer
from .missions.base import CHAPITRES
from .noyau import ErreurNoyau, Noyau, derniere_sonde
from .partie import COUT_ESSAI, COUT_INDICE, PLANCHER, POINTS_BASE, SAUVEGARDES, Partie, PartieSupprimee, Registre
from .securite import ENTETES_PROTECTION, Garde, MiddlewareGarde

warnings.filterwarnings("ignore", category=UserWarning)
warnings.filterwarnings("ignore", category=FutureWarning)
try:
    from sklearn.exceptions import ConvergenceWarning
    warnings.filterwarnings("ignore", category=ConvergenceWarning)
except ImportError:  # pragma: no cover
    pass

# Sous Windows, le registre peut associer .js à text/plain : les modules seraient refusés.
mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("text/css", ".css")

WEB = Path(__file__).resolve().parent / "web"
EXEMPLES = R.EXEMPLES
IMPORTS = SAUVEGARDES / "_imports"

# Pas de documentation d'API (R-SEC-16) : Swagger UI et ReDoc chargent leurs fichiers depuis un CDN, et le jeu ne
# fait aucune requête hors de 127.0.0.1 ; `/openapi.json` décrirait de plus toute l'API.
app = FastAPI(title="Mission Data", docs_url=None, redoc_url=None, openapi_url=None)
registre = Registre()
garde = Garde()
app.add_middleware(MiddlewareGarde, garde=garde)


@app.exception_handler(PartieSupprimee)
def _partie_supprimee(_requete, _exc):
    """Une partie supprimée pendant la requête (une ouverture de mission qui attendait son verrou, par exemple)
    répond comme une partie absente : 404 avec M-ER-05, au lieu d'une erreur interne."""
    return JSONResponse({"detail": MSG.detail("M-ER-05")}, status_code=404)


@app.exception_handler(Exception)
def _erreur_imprevue(_requete, _exc):
    """Toute exception que personne n'a prévue : M-ER-09, jamais sa trace ni son texte (R-ER-21, R-SEC-11). La trace
    va dans la console du jeu, que seul le joueur voit.

    Les en-têtes de protection sont posés ici (R-SEC-10) : Starlette envoie cette réponse sans repasser par
    `MiddlewareGarde`."""
    traceback.print_exc()
    return JSONResponse({"detail": MSG.detail("M-ER-09")}, status_code=500, headers=ENTETES_PROTECTION)


def configurer(port: int, secret: str) -> None:
    """Vaut un lancement : fixe le port réel (permis dans `Host` et `Origin`) et le secret de l'adresse ouverte.

    Un nouvel appel invalide les sessions du lancement précédent (R-SEC-02).
    """
    garde.configurer(port, secret)


PRECHAUFFAGE_NOYAU = False
"""Vrai au lancement réel (`preparer_lancement`) : créer une partie ou lire sa carte démarre son noyau en
arrière-plan (`Registre.prechauffer` : seul le noyau de la dernière partie lue reste préchauffé). Faux par défaut : les tests et les outils qui chargent ce module ne
démarrent un noyau que lorsqu'ils l'utilisent (chaque noyau pèse plusieurs centaines de Mo)."""


def preparer_lancement() -> None:
    """Lancement réel du jeu (`python -m mission_data`), appelé avant de servir ; rend la main aussitôt (T23).

    Prépare en arrière-plan l'installation du bac à sable (`bac_a_sable.preparer_au_lancement`), puis active le
    préchauffage des noyaux."""
    global PRECHAUFFAGE_NOYAU
    from . import bac_a_sable

    threading.Thread(target=bac_a_sable.preparer_au_lancement, name="preparation-installation", daemon=True).start()
    PRECHAUFFAGE_NOYAU = True


def _partie(pid: str) -> Partie:
    try:
        p = registre.obtenir(pid)
    except KeyError:
        raise MSG.erreur(404, "M-ER-05") from None
    except (ValueError, OSError):  # `partie.json` abîmé ou illisible : la partie existe, mais ne s'ouvre pas (M-ER-10)
        traceback.print_exc()
        raise MSG.erreur(500, "M-ER-10", "E-PARTIE-01") from None
    if not getattr(p, "_prechauffe", False):
        p._prechauffe = True
        threading.Thread(target=lambda: prechauffer(p.ctx), daemon=True).start()
    return p


PREFIXE_EXEMPLE = "exemple-"
PREFIXE_IMPORT = "import-"
_CARACTERES_REFUSES = set('<>:"|?*\\/\x00')


def identifiant_exemple(fichier: Path) -> str:
    """Identifiant d'un exemple du jeu : `exemple-<nom sans extension>` (R-SEC-05, R-ER-25 : jamais un chemin)."""
    return PREFIXE_EXEMPLE + fichier.stem


def identifiant_import(fichier: Path) -> str:
    """Identifiant d'un fichier importé : `import-<nom de stockage>` (`nom_de_stockage`)."""
    return PREFIXE_IMPORT + fichier.name


def fichier_du_jeu(identifiant: str) -> Path:
    """Fichier désigné par son identifiant (`exemple-…`, `import-…`), 404 avec M-ER-11 sinon (R-SEC-05).

    Un chemin, absolu ou non, ne mène nulle part : seuls les fichiers de `exemples/` et ceux que le jeu a importés se
    désignent, par un nom sans séparateur de dossier ni `..`. Rien n'est ouvert avant ce contrôle."""
    for prefixe, dossier, extension in ((PREFIXE_EXEMPLE, EXEMPLES, ".csv"), (PREFIXE_IMPORT, IMPORTS, "")):
        if identifiant.startswith(prefixe):
            nom = identifiant[len(prefixe):] + extension
            valide = (nom not in ("", extension) and ".." not in nom and not (_CARACTERES_REFUSES & set(nom))
                      and Path(nom).name == nom)
            if valide and (dossier / nom).is_file():
                return dossier / nom
            break
    raise MSG.erreur(404, "M-ER-11")


def _mission(mid: str):
    if mid not in PAR_ID:
        raise HTTPException(404, "mission inconnue")
    return PAR_ID[mid]


def _valeur(v):
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return None
    if isinstance(v, np.generic):
        return v.item()
    return v


def apercu_colonnes(df: pd.DataFrame, profil: list[D.Colonne]) -> list[dict]:
    """Profil de chaque colonne, avec de quoi dessiner une mini-distribution."""
    res = []
    for c in profil:
        s = df[c.nom]
        d = {"nom": c.nom, "genre": c.genre, "dtype": c.dtype, "manquants": c.manquants, "uniques": c.uniques,
             "alerte": c.alerte, "exemples": [_valeur(x) for x in c.exemples]}
        if pd.api.types.is_numeric_dtype(s) and s.dropna().nunique() > 2:
            v = s.dropna().to_numpy(float)
            comptes, bords = np.histogram(v, bins=min(24, max(5, int(np.sqrt(len(v))))))
            d["histogramme"] = {"comptes": comptes.tolist(), "min": float(bords[0]), "max": float(bords[-1])}
            d["stats"] = {k: _valeur(x) for k, x in c.stats.items()}
        else:
            vc = s.astype(str).where(s.notna()).value_counts().head(8)
            d["barres"] = [{"etiquette": str(k), "n": int(n)} for k, n in vc.items()]
            d["autres"] = int(s.notna().sum() - vc.sum())
        res.append(d)
    return res


def lignes(df: pd.DataFrame, n: int = 60) -> list[list]:
    return [[_valeur(x) for x in ligne] for ligne in df.head(n).itertuples(index=False)]


# ---------------------------------------------------------------------------
# Fichiers et cadrage
# ---------------------------------------------------------------------------
@app.get("/api/accueil")
def accueil():
    """Exemples présentés en dossiers clients, taille mesurée sur le fichier (R-SC-06, D-42), et parties en cours
    avec leur client et leur question."""
    exemples = []
    for f in sorted(EXEMPLES.glob("*.csv")):
        try:
            df, fmt = D.lire_csv(f)
        except Exception:  # un exemple illisible ne doit pas empêcher d'afficher les autres
            continue
        nom = R.nom_exemple(f)
        exemples.append({"chemin": identifiant_exemple(f), "nom": f.stem, "lignes": len(df), "colonnes": len(df.columns),
                         "apercu": list(df.columns)[:8], "dossier": R.presentation(nom) if nom else None})
    bareme = {"points": POINTS_BASE, "indice": COUT_INDICE, "essai": COUT_ESSAI, "plancher": PLANCHER}
    return {"exemples": exemples, "parties": registre.lister(), "bareme": bareme}  # barème : introduction


@app.get("/api/preferences")
def lire_preferences():
    """Préférences de l'installation (R-SC-05) : `introduction_vue` est faux au premier lancement."""
    return PREF.lire(SAUVEGARDES)


@app.post("/api/preferences")
def ecrire_preferences(req: PREF.Preferences):
    """Enregistre les préférences dans le dossier des sauvegardes, hors de toute partie (schéma fermé)."""
    return PREF.ecrire(SAUVEGARDES, req)


class Chemin(BaseModel):
    chemin: str


PLAFOND_IMPORT = 100 * 1024 * 1024
"""Taille maximale d'un fichier importé, en octets (R-SEC-06, validé par Fef) : 100 Mo comptés comme l'explorateur de
Windows les affiche, pour qu'un fichier affiché « 100 Mo » passe. Lu à chaque import (les tests le baissent).
`web/js/accueil.js` fait le même contrôle avant l'envoi."""

EXTENSIONS_IMPORT = (".csv", ".txt", ".tsv")
"""Extensions d'un fichier importé ; toute autre donne M-ER-15 avant que rien ne soit écrit."""

_LONGUEUR_NOM_IMPORT = 80
"""Longueur maximale du nom choisi par le joueur dans le nom de stockage : avec le préfixe et l'extension, le nom
stocké tient en 93 caractères, sous la limite de 100 de R-SEC-07 et loin de celle des chemins de Windows."""

_PREFIXE_STOCKAGE = re.compile(r"^[0-9a-f]{8}_(?=.)")
"""Préfixe que le serveur ajoute au nom d'un import (`nom_de_stockage`), retiré du nom montré au joueur."""


def nom_de_stockage(nom_envoye: str, extension: str) -> str:
    """Nom généré sous lequel le serveur range un import (R-SEC-07, menace M-06) : `<8 chiffres hexadécimaux>_<nom>`.

    Le préfixe aléatoire distingue deux imports du même nom (aucun n'écrase l'autre) et ne laisse jamais le nom
    commencer par un nom réservé de Windows (`CON`, `NUL`, `COM1`…, qui désignent un périphérique quelle que soit
    l'extension). Le nom du joueur est gardé à la suite, pour qu'il le retrouve (`nom_du_fichier`) : sans dossier
    (un nom envoyé `..\\x.csv` ou `C:x.csv` ne vise que `x.csv`), sans caractère interdit sous Windows ni `..` (que
    `fichier_du_jeu` refuse), tronqué, sans point ni espace final. `extension` : celle, contrôlée, du nom envoyé."""
    nom = Path(nom_envoye.replace("\\", "/")).name
    nom = nom[: len(nom) - len(extension)]
    nom = "".join("_" if c in _CARACTERES_REFUSES or ord(c) < 32 else c for c in nom)
    nom = re.sub(r"\.{2,}", ".", nom).strip(" .")[:_LONGUEUR_NOM_IMPORT].rstrip(" .") or "fichier"
    return f"{secrets.token_hex(4)}_{nom}{extension}"


def nom_du_fichier(chemin: Path) -> str:
    """Nom du fichier tel que le joueur le connaît (R-SEC-07) : celui de l'exemple, ou celui de son fichier importé,
    sans le préfixe ajouté au stockage (`nom_de_stockage`)."""
    if chemin.parent == IMPORTS:
        return _PREFIXE_STOCKAGE.sub("", chemin.name, count=1)
    return chemin.name


def _ouvrir_import(nom_envoye: str) -> BinaryIO:
    """Destination d'un import (`reception.recevoir`) : refuse une extension hors de `EXTENSIONS_IMPORT`, puis crée
    le fichier sous un nom généré, en création exclusive (un nom déjà pris n'est jamais rouvert : on en tire un autre)."""
    extension = next((e for e in EXTENSIONS_IMPORT if nom_envoye.lower().endswith(e)), None)
    if extension is None:
        raise reception.EnvoiRefuse("extension")
    IMPORTS.mkdir(parents=True, exist_ok=True)
    for _ in range(8):  # 8 tirages parmi 4 milliards de préfixes : une collision répétée serait une anomalie
        try:
            return (IMPORTS / nom_de_stockage(nom_envoye, extension)).open("xb")
        except FileExistsError:
            continue
    raise FileExistsError("aucun nom de stockage libre dans le dossier des imports")


@app.post("/api/importer")
async def importer(requete: Request):
    """Reçoit le fichier envoyé (champ `fichier` du formulaire) dans le dossier des imports, puis rend son cadrage
    (`analyser`) ; `chemin` du résultat est son identifiant, que la page renvoie ensuite à `/api/lettre` et à
    `/api/parties`.

    Réception par blocs sous `PLAFOND_IMPORT` (R-SEC-06) : au-delà, 413, sans fichier restant ; le client traduit ce
    code en M-ER-14. Nom de stockage généré (R-SEC-07). Extension refusée : M-ER-15, rien d'écrit."""
    try:
        _, cible = await reception.recevoir(requete, champ="fichier", plafond=PLAFOND_IMPORT, ouvrir=_ouvrir_import)
    except reception.EnvoiRefuse as refus:
        if refus.raison == "trop_gros":
            raise HTTPException(413) from None
        if refus.raison == "extension":
            raise MSG.erreur(400, "M-ER-15", "E-LECTURE-04") from None
        raise MSG.erreur(400, "M-ER-09", "E-IMPORT-01") from None  # formulaire que la page n'envoie jamais
    return analyser(Chemin(chemin=identifiant_import(cible)))


def _lire(chemin: Path):
    """Lit le CSV `chemin` ; un fichier illisible ou trop petit donne le message M-ER qui lui correspond (R-ER-21),
    jamais le texte de l'exception. Rend `(tableau, format)`."""
    try:
        df, fmt = D.lire_csv(chemin)
    except D.ErreurLecture as echec:
        ident, code = {"encodage": ("M-ER-06", "E-LECTURE-01"), "vide": ("M-ER-07", "E-LECTURE-02"),
                       "separateur": ("M-ER-12", "E-LECTURE-03")}[echec.genre]
        raise MSG.erreur(400, ident, code) from None
    except Exception:
        traceback.print_exc()
        raise MSG.erreur(400, "M-ER-09", "E-LECTURE-05") from None
    if len(df.columns) < 2 or len(df) < 30:
        raise MSG.erreur(400, "M-ER-07", "E-LECTURE-02")
    return df, fmt


@app.post("/api/analyser")
def analyser(req: Chemin):
    """Aperçu et cadrage possible d'un fichier ; `dossier` : celui de l'exemple (cible suggérée, sens des colonnes)."""
    chemin = fichier_du_jeu(req.chemin)
    df, fmt = _lire(chemin)
    if len(df) > D.MAX_LIGNES:
        df_profil = df.sample(D.MAX_LIGNES, random_state=42)
    else:
        df_profil = df
    profil = D.profiler(df_profil)
    cibles = D.cibles_possibles(df_profil, profil)
    taches = {}
    for c in cibles:
        t = D.construire_tache(df_profil, c["nom"])
        annexe = D.tache_annexe(df_profil, profil, t)
        pieges = D.pieges(df_profil, profil, t)
        num, cat = D.colonnes_modele(profil, t, [p["colonne"] for p in pieges])
        taches[c["nom"]] = {"type": t.type, "description": t.description, "classes": [str(x) for x in t.classes][:12],
                            "annexe": annexe.description if annexe else None, "pieges": pieges,
                            "variables": num + cat, "utilisable": bool(num or cat)}
    exemple = R.nom_exemple(chemin)
    return {"chemin": req.chemin, "nom": Path(nom_du_fichier(chemin)).stem, "lignes": len(df), "colonnes": list(df.columns),
            "format": vars(fmt), "nom_separateur": D.NOMS_SEPARATEURS.get(fmt.separateur, fmt.separateur),
            "profil": apercu_colonnes(df_profil, profil), "cibles": cibles, "taches": taches,
            "apercu": lignes(df, 12),
            "dossier": R.presentation(exemple, colonnes=True) if exemple else None}  # R-SC-09, R-SC-15


class DemandeLettre(BaseModel):
    """Corps de `POST /api/lettre` : le fichier, et la fiche saisie s'il est importé."""
    chemin: str
    fiche: R.Fiche | None = None


@app.post("/api/lettre")
def lettre(req: DemandeLettre):
    """Lettre du client avant le cadrage (R-SC-08) : celle de l'exemple, ou une lettre construite à partir de la
    fiche et des faits mesurés sur le fichier importé (R-SC-16)."""
    chemin = fichier_du_jeu(req.chemin)
    df, _ = _lire(chemin)
    exemple = R.nom_exemple(chemin)
    fiche = None if exemple or req.fiche is None else req.fiche.propre()
    dossier = R.resoudre(exemple, fiche, None)
    fichier = {"nom": nom_du_fichier(chemin), "lignes": len(df), "colonnes": len(df.columns)}
    return {"dossier": R.public(dossier), "lettre": R.lettre(dossier, fichier, fiche)}


class Creation(BaseModel):
    """Corps de `POST /api/parties` : fichier, cible retenue au cadrage, fiche d'un fichier importé."""
    chemin: str
    cible: str
    nom: str | None = None
    fiche: R.Fiche | None = None  # fichier importé seulement (R-SC-07) ; ignorée pour un exemple


@app.post("/api/parties")
def creer_partie(req: Creation):
    """Crée la partie ; une fiche hors limites a déjà été refusée (422) par le schéma, avant toute écriture."""
    source = fichier_du_jeu(req.chemin)  # avant toute écriture : un chemin qui n'est pas un identifiant ne crée rien
    try:
        p = Partie.creer(source, req.cible, req.nom, req.fiche.propre() if req.fiche else None,
                         fichier=nom_du_fichier(source))
    except CibleRefusee as refus:
        raise MSG.erreur(400, "M-ER-08", "E-CIBLE-01", raison=refus.raison) from None
    except D.ErreurLecture:
        raise MSG.erreur(400, "M-ER-06", "E-LECTURE-01") from None
    except Exception:
        traceback.print_exc()
        raise MSG.erreur(400, "M-ER-09", "E-PARTIE-02") from None
    registre.ajouter(p)
    if PRECHAUFFAGE_NOYAU:  # avant le calcul ci-dessous, qui dure : le noyau se prépare pendant ce temps (T23)
        registre.prechauffer(p)
    # Les missions jouables se calculent ici, pendant « Préparation du dossier… » (cadrage.js) : le coût (recherche de
    # variables de `s2.variables`, ~9 s sur une partie neuve) est payé une fois, au lieu de bloquer la première carte,
    # que la page d'ordre lit aussitôt et dont `disponible` repose sur ce même calcul.
    p.calculer_jouables()
    _partie(p.id)
    return {"id": p.id}


@app.get("/api/parties")
def parties():
    return registre.lister()


@app.delete("/api/parties/{pid}")
def supprimer_partie(pid: str):
    """Supprime la partie ; absente ou déjà en cours de suppression (deux demandes à la fois) : 404."""
    try:
        registre.supprimer(pid)
    except KeyError:
        raise MSG.erreur(404, "M-ER-05") from None
    return {"ok": True}


@app.get("/api/parties/{pid}")
def carte(pid: str):
    """Carte de la partie : chapitres, missions et récit (dossier, lettre, ordre, jury, épilogue). Lue par chaque
    écran de la partie : elle préchauffe son noyau (`PRECHAUFFAGE_NOYAU`), le joueur s'apprêtant à jouer."""
    p = _partie(pid)
    if PRECHAUFFAGE_NOYAU:
        registre.prechauffer(p)
    return p.carte()


@app.put("/api/parties/{pid}/fiche")
def modifier_fiche(pid: str, req: R.Fiche):
    """Modifie la fiche d'un fichier importé depuis la carte (R-SC-07) ; un exemple a son dossier rédigé (409)."""
    p = _partie(pid)
    try:
        p.modifier_fiche(req.propre())
    except ValueError:
        raise MSG.erreur(409, "M-ER-13") from None
    return {"dossier": R.public(p.dossier_client()), "fiche": p.fiche()}


@app.post("/api/parties/{pid}/chapitres/{cid}/vu")
def bulle_vue(pid: str, cid: str):
    """Bulle d'Inès vue à la première ouverture du chapitre (R-SC-12) : elle ne s'ouvrira plus d'elle-même."""
    if cid not in {c for c, _, _ in CHAPITRES}:
        raise HTTPException(404, "chapitre inconnu")
    _partie(pid).marquer_bulle_vue(cid)
    return {"ok": True}


@app.get("/api/parties/{pid}/donnees")
def donnees(pid: str, vue: str = "propre"):
    """Export brut ou données nettoyées ; `sens` : sens de chaque colonne pour un exemple, rien pour un fichier
    importé, dont le jeu ne connaît pas le sujet (R-SC-15)."""
    p = _partie(pid)
    ctx = p.ctx
    df = {"brut": ctx.brut, "propre": ctx.propre}.get(vue, ctx.propre)
    profil = D.profiler(df)
    exemple = (p.etat.get("dossier") or {}).get("exemple")
    return {"vue": vue, "lignes": len(df), "colonnes": list(df.columns), "profil": apercu_colonnes(df, profil),
            "apercu": lignes(df, 200), "cible": ctx.cible,
            "sens": R.exemple(exemple)["colonnes"] if exemple else {}}


# ---------------------------------------------------------------------------
# Missions
# ---------------------------------------------------------------------------
@app.get("/api/parties/{pid}/missions/{mid}")
def ouvrir_mission(pid: str, mid: str):
    _mission(mid)
    p = _partie(pid)
    return p.ouvrir(mid)


class Execution(BaseModel):
    code: str
    mission: str | None = None
    cellules: list[str] | None = None


@app.post("/api/parties/{pid}/executer")
def executer(pid: str, req: Execution):
    p = _partie(pid)
    if req.mission and req.cellules is not None:
        p.enregistrer_cellules(req.mission, req.cellules)
    with p.verrou:
        try:
            noyau = p.noyau_pour_cellule(req.mission)
        except ErreurNoyau as echec:  # bac à sable impossible (M-NO-01) : une réponse de cellule, pas une erreur 500
            return Noyau.reponse_echec(echec.texte, redemarre=False,
                                       aide_bac=getattr(echec, "etape", None) is not None)
        res = noyau.executer(req.code)
    p.noter_execution(res["ok"])  # R-ER-15 : une soumission juste après une erreur ne compte pas
    return res


class Cellules(BaseModel):
    cellules: list[str]


@app.post("/api/parties/{pid}/missions/{mid}/cellules")
def enregistrer(pid: str, mid: str, req: Cellules):
    _mission(mid)
    _partie(pid).enregistrer_cellules(mid, req.cellules)
    return {"ok": True}


class Soumission(BaseModel):
    reponses: dict | None = None


@app.post("/api/parties/{pid}/missions/{mid}/soumettre")
def soumettre(pid: str, mid: str, req: Soumission):
    _mission(mid)
    p = _partie(pid)
    try:
        return p.soumettre(mid, req.reponses)
    except Exception:  # une vérification qui plante ne doit pas laisser le joueur sans réponse
        traceback.print_exc()
        imprevu = MSG.detail("M-ER-09", "E-VERIF-01")
        return JSONResponse({"ok": False, "message": imprevu["quoi"], "details": [], "gain": 0,
                             "suivi": p._suivi_public(mid), "message_jeu": imprevu})


@app.post("/api/parties/{pid}/missions/{mid}/indice")
def indice(pid: str, mid: str):
    _mission(mid)
    return _partie(pid).indice(mid)


@app.post("/api/parties/{pid}/missions/{mid}/solution")
def solution(pid: str, mid: str):
    _mission(mid)
    return _partie(pid).voir_solution(mid)


@app.get("/api/parties/{pid}/variables")
def variables(pid: str):
    p = _partie(pid)
    with p.verrou:
        return p.noyau.variables()


@app.get("/api/parties/{pid}/noyau")
def etat_noyau(pid: str):
    """État du noyau de la partie (« preparation », « pret », « arrete ») : la page de mission l'interroge pendant
    que son chargement démarre le noyau, pour afficher « Préparation du bac à sable… » (R-NO-14). `reseau` : ce que
    la sonde du noyau a mesuré à son dernier démarrage (« bloque », « ouvert », None sans noyau démarré), pour
    l'indicateur du noyau (R-NO-15). Ne démarre rien et ne prend pas le verrou de la partie, que tient la requête
    en cours."""
    p = _partie(pid)
    return {"etat": p.etat_noyau(), "reseau": p.reseau_noyau()}


@app.get("/api/aide/bac-a-sable")
def aide_bac_a_sable():
    """Aide « Ce que le bac à sable protège » (R-NO-13), composée selon l'état mesuré : système, constantes du jeton
    et du bureau, sonde réseau du dernier noyau démarré (aucune encore : la page dit que le réseau n'est pas
    vérifié). `blocs` : identifiants de la spec ; `sections` : le Markdown de chaque bloc, pour la mise en page ;
    `texte` : le tout d'un seul tenant."""
    blocs = aide_bac.blocs_en_service(derniere_sonde())
    return {"titre": aide_bac.TITRE, "blocs": blocs, "sections": aide_bac.sections(blocs),
            "texte": aide_bac.markdown(blocs)}


@app.post("/api/parties/{pid}/redemarrer")
def redemarrer(pid: str):
    p = _partie(pid)
    with p.verrou:
        p.redemarrer_noyau()
    return {"ok": True}


@app.get("/api/guide-erreurs")
def guide_erreurs():
    """Guide des erreurs (R-ER-10) : une fiche par entrée du catalogue, calculée depuis `erreurs.ENTREES`."""
    return {"fiches": erreurs.guide()}


# ---------------------------------------------------------------------------
# Compétences et cours
# ---------------------------------------------------------------------------
@app.get("/api/competences")
def competences():
    return {"domaines": [{"id": d, "nom": n, "description": x} for d, n, x in DOMAINES],
            "competences": list(COMPETENCES.values())}


@app.get("/api/cours")
def bibliotheque_des_cours():
    """Les 6 étapes et les 20 thèmes de la bibliothèque (R-CO-22)."""
    return C.bibliotheque()


@app.get("/api/lexique")
def lexique_des_cours():
    """Lexique du joueur, pour les infobulles et la recherche (R-CO-07)."""
    try:
        return C.lexique()
    except C.CoursIndisponible:
        raise HTTPException(503, C.M_CO_01) from None


@app.get("/api/cours/{cid}")
def lire_un_cours(cid: str):
    """Un cours en lecture seule : texte, sorties pré-calculées, « Dans le jeu ». L'identifiant doit être un thème
    de la liste avant tout accès au disque (R-CO-31, M-CO-02) ; un fichier illisible donne M-CO-01 (R-CO-24)."""
    if C.theme(cid) is None:
        raise HTTPException(404, C.M_CO_02)
    try:
        return C.cours(cid)
    except C.CoursIndisponible:
        raise HTTPException(503, C.M_CO_01) from None


def _image_de_cours(chemin: Path | None) -> FileResponse:
    """Réponse PNG pour une image de cours, 404 si elle n'existe pas ou n'a pas une forme admise."""
    if chemin is None:
        raise HTTPException(404, "Introuvable.")
    return FileResponse(chemin, media_type="image/png")


@app.get("/static/cours/figures/{nom}")
def figure_de_cours(nom: str):
    """Schéma d'un cours (R-CO-14) ; déclarée avant le montage `/static` pour passer le contrôle du nom."""
    return _image_de_cours(C.chemin_image("figures", nom))


@app.get("/static/cours/sorties/{cid}/{nom}")
def figure_de_sortie(cid: str, nom: str):
    """Figure pré-calculée d'un cours (R-CO-13)."""
    return _image_de_cours(C.chemin_image("sorties", nom, cid))


# ---------------------------------------------------------------------------
# Interface
# ---------------------------------------------------------------------------
app.mount("/static", StaticFiles(directory=WEB), name="static")


@app.get("/")
def index(jeton: str | None = None):
    """Page de l'interface ; `/?jeton=<secret>` (adresse ouverte au lancement) ouvre la session.

    L'échange se termine par une redirection vers `/#session=<jeton de session>` : le secret quitte la barre
    d'adresse, et le jeton arrive dans le fragment, qu'aucun serveur ne reçoit. La page le range, l'efface de
    la barre d'adresse et l'envoie dans `X-Mission-Jeton` (R-SEC-02 : le cookie seul ne suffit pas). Un secret
    faux redirige vers `/#/`, sans cookie ni jeton (un fragment `#session=` de l'adresse d'origine ne survit pas) :
    la page explique alors qu'il faut relancer le jeu (C-13).
    """
    if jeton is None:
        return FileResponse(WEB / "index.html")
    session = garde.ouvrir_session(jeton)
    cible = "/#/" if session is None else f"/#session={session[2]}"
    reponse = RedirectResponse(cible, status_code=303, headers={"Cache-Control": "no-store"})
    if session is not None:
        reponse.set_cookie(session[0], session[1], path="/", httponly=True, samesite="strict")
    return reponse


@app.on_event("shutdown")
def arret():
    registre.fermer_tout()
