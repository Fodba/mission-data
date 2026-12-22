"""Aides communes aux tests du noyau confiné (T12, `docs/securite/menaces.md` §9 et §10).

Contrat fixé par ces tests pour le code (Codo, T12). Ce qui n'est pas écrit ici est libre.

`mission_data.confinement` : les primitives Windows du prototype T13 (`prototypes/niveau_b/confinement.py`), mêmes
noms et mêmes signatures : `sid_aleatoire`, `sid_utilisateur`, `sid_connexion`, `accorder`, `retirer`,
`etiqueter_faible`, `jeton_restreint(sids, integrite_faible=…, dacl_par_defaut=…, privileges_gardes=…)`,
`creer_job(memoire, processus=1)`, `lancer(executable, arguments, jeton, job, cwd, env, sans_enfant=…)` →
`ProcessusConfine` (`pid`, `handle`, `job`, `kill()`, `fermer()`), `preuve(processus)` → dict du prototype
(`integrite`, `sids_restreignants`, `privileges`, `dans_job`, `sans_enfant`). Le démarrage les appelle **par le
module** (`confinement.lancer(...)`), `integrite_faible`, `dacl_par_defaut`, `privileges_gardes` et `sans_enfant` **en
mots-clés** (ou par défaut) : les tests les remplacent pour simuler une étape qui échoue ou un jeton faux (réglage de
test, jamais une désactivation). Écarts au prototype exigés par R-SEC-17 (précision T12) :
- `privileges_gardes` (défaut `("SeChangeNotifyPrivilege",)`) : noms des seuls privilèges que garde le jeton (réglage
  de test : un jeton réel dont le seul privilège est un autre) ;
- `preuve(...)["privileges"]` : **liste des noms** des privilèges du jeton lu sur le processus (pas un nombre) ;
- `lancer` rend le processus rattaché au job et **encore suspendu** ; le démarrage ne le reprend qu'après une
  `preuve` conforme ; en échec, il l'arrête par `kill()` ou `fermer()` de `ProcessusConfine`, sans l'avoir repris.

`mission_data.bac_a_sable` :
- `ETAPES` : les noms d'étape de R-NO-02 ; `EchecBacASable(ErreurNoyau)` porte `.etape` ; son texte est M-NO-01 avec
  l'étape, M-NO-16 pour « disque », M-NO-02 pour « système » (textes exacts de `docs/specs/noyau.md`).
- `RACINE` (dossier du projet), `COPIE` (`RACINE/noyau-python`), `PYTHON_BASE` (source de la copie,
  `sys.base_prefix` ; lu à chaque appel), `SITE_PACKAGES` (`RACINE/.venv/Lib/site-packages`).
- `est_windows()`, `droits_persistants(chemin)` : appelés par le démarrage (remplacés par les tests).
- `verifier_copie(dossier=COPIE) -> Path` : crée ou rétablit la copie et son `python3XX._pth`, rend `python.exe`.
- `sid_commun()` : SID commun de l'installation, tiré une fois, gardé.
- `SID_LECTURE_GENERALE` : `S-1-5-32-545` (Users) ou `S-1-15-2-1` (variante de R-SEC-25), fixé par la mesure de
  l'étape 1 ; `AVEC_SID_CONNEXION` (bool) et `BUREAU_PROPRE` (bool) : fixés par les mesures des étapes 1 et 7.
- `plafond_memoire()` : min(2 Go, moitié de la mémoire physique) ; `DOSSIER_POLICES` : cache des polices (R-NO-14).

`mission_data.noyau.Noyau(preambule, dossier_travail, *, lectures=())` : `dossier_travail` obligatoire ; `lectures` :
fichiers et dossiers que le SID du noyau lit (la partie : `CHEMIN` et `fichiers/`, posés par
`session.nouveau_noyau`, qui crée `fichiers/`). Après `demarrer()` : `sid` (SID du noyau), `processus`
(`ProcessusConfine`), `plafond_memoire` (octets, réglable avant `demarrer`, lu à chaque démarrage). Une étape en
échec : `demarrer()` lève `EchecBacASable`, aucun code exécuté (préambule compris), `vivant` faux, tout processus
lancé arrêté ; un nouvel appel recommence le démarrage (« Réessayer »). Le contrôle de R-SEC-17 se fait sur le
processus réel encore suspendu (exigé), avant tout code, étape « contrôle ».

Environnement du noyau (R-SEC-21) : liste fermée ; `PROCESSOR_*` limité à quatre noms ; `SYSTEMDRIVE` =
`SYSTEMROOT[:2]`, `MPLBACKEND` = `Agg`, `SCIKIT_LEARN_DATA` dans le dossier de travail ; `MISSION_DATA_*` : seulement
celles que le serveur pose pour le noyau, jamais recopiées de son environnement ; `LOKY_MAX_CPU_COUNT` absent.
Droits de la partie (R-SEC-25, précision T12) : sur `dossier_client.csv`, pour chaque noyau qui le lit et pour lui
seul, une ACE de lecture de son SID, explicite, non héritable, posée ou rétablie à chaque démarrage de noyau (fichier
recréé compris) ; `source.csv` et le dossier de la partie : aucune ACE du jeu.
"""
from __future__ import annotations

import hashlib
import importlib
import json
import sys
from pathlib import Path

import pytest

RACINE_TESTS = Path(__file__).resolve().parent
RACINE = RACINE_TESTS.parent
JEUX = RACINE_TESTS / "jeux"

WINDOWS = pytest.mark.skipif(sys.platform != "win32", reason="bac à sable Windows (R-SEC-17) : hors Windows, "
                             "le noyau ne démarre pas (M-NO-02, test_rno03_hors_windows)")

SID_USERS, SID_PAQUETS, SID_TOUS = "S-1-5-32-545", "S-1-15-2-1", "S-1-1-0"

M_NO_01 = ("Le bac à sable du noyau n'a pas pu être mis en place (étape : {etape}). Par prudence, aucun code n'est "
           "exécuté. Réessayez ; si le problème persiste, relancez le jeu.")
M_NO_02 = ("Le bac à sable du noyau n'existe que sous Windows. Par prudence, le code n'est pas exécuté sur ce système. "
           "Le reste du jeu reste disponible.")
M_NO_04_DEBUT = "Le calcul a dépassé la mémoire réservée au noyau ("
M_NO_04_FIN = "Go) : le noyau a été redémarré. Vos cellules sont conservées."
M_NO_05 = ("Le bac à sable n'autorise pas le noyau à lancer d'autres programmes (ni `subprocess`, ni `multiprocessing`, "
           "ni `backend=\"loky\"`). `n_jobs` fonctionne quand même, par fils, quand le calcul est lancé directement "
           "dans la cellule.")
M_NO_07 = ("Le noyau n'écrit que dans le dossier de travail de la partie. Utilisez un chemin relatif, par exemple "
           "`modeles/modele.joblib`.")
M_NO_10 = ("Le bac à sable ne lit que les fichiers de la partie. Pour utiliser un autre fichier, ajoutez-le avec "
           "« Ajouter un fichier… » (panneau Fichiers de la partie), puis lisez-le avec "
           "`pd.read_csv(FICHIERS / \"nom.csv\")`.")
M_NO_16 = ("Le dossier du jeu est sur un disque qui ne garde pas les droits d'accès (clé USB ou carte mémoire, par "
           "exemple) : le bac à sable ne peut pas y fonctionner et aucun code n'est exécuté. Copiez le dossier du jeu "
           "sur le disque de l'ordinateur, puis relancez `lancer.bat`.")

TEMOIN = "temoin_preambule.txt"
PREAMBULE_TEMOIN = f"open({TEMOIN!r}, 'w').write('préambule exécuté')"
"""Préambule qui laisse un fichier témoin dans le dossier de travail : absent = aucun code exécuté (R-SEC-17 b)."""


def bac():
    """Module `mission_data.bac_a_sable` (importé à l'appel : son absence fait échouer chaque test, un par un)."""
    return importlib.import_module("mission_data.bac_a_sable")


def confinement():
    """Module `mission_data.confinement`."""
    return importlib.import_module("mission_data.confinement")


def noyau(dossier_travail: Path, preambule: str = PREAMBULE_TEMOIN, lectures=(), demarrer: bool = True, **reglages):
    """Noyau confiné sur `dossier_travail`, réglages d'instance posés avant le démarrage."""
    from mission_data.noyau import Noyau
    n = Noyau(preambule, dossier_travail=dossier_travail, lectures=tuple(lectures))
    for nom, valeur in reglages.items():
        setattr(n, nom, valeur)
    if demarrer:
        n.demarrer()
    return n


def _chaines(valeur):
    """Toutes les chaînes d'une valeur JSON (dictionnaires et listes parcourus), dans l'ordre."""
    if isinstance(valeur, str):
        yield valeur
    elif isinstance(valeur, dict):
        for v in valeur.values():
            yield from _chaines(v)
    elif isinstance(valeur, (list, tuple)):
        for v in valeur:
            yield from _chaines(v)


def texte(res: dict) -> str:
    """Tout ce que la page reçoit d'une cellule en erreur (message, explications, aide du bac), en un texte.

    Les chaînes sont mises bout à bout telles quelles, une par ligne : `json.dumps` échapperait leurs guillemets
    droits, et un message qui en contient (M-NO-05 `backend="loky"`, M-NO-10 `"nom.csv"`) n'y serait jamais trouvé.
    """
    return "\n".join(_chaines(res.get("erreur")))


def sortie(n, code: str) -> str:
    """Exécute une cellule qui doit réussir et rend sa sortie standard."""
    res = n.executer(code, delai=300)
    assert res["ok"], texte(res)
    return res["stdout"]


def sortie_json(n, code: str):
    """Cellule qui imprime un seul objet JSON (dernière ligne) : l'objet relu."""
    return json.loads(sortie(n, code).strip().splitlines()[-1])


def empreinte(chemin: Path) -> str:
    """SHA-256 d'un fichier."""
    return hashlib.sha256(Path(chemin).read_bytes()).hexdigest()


def meme_chemin(a, b) -> bool:
    """Chemins égaux sous Windows (casse et séparateurs ignorés, jonctions résolues)."""
    import os
    return os.path.normcase(str(Path(a).resolve())) == os.path.normcase(str(Path(b).resolve()))


def sous(chemin, dossier) -> bool:
    """Vrai si `chemin` est `dossier` ou en dessous (casse ignorée)."""
    import os
    c, d = os.path.normcase(str(Path(chemin).resolve())), os.path.normcase(str(Path(dossier).resolve()))
    return c == d or c.startswith(d.rstrip("\\/") + os.sep)


def partie(sauvegardes: Path, nom: str, monkeypatch):
    """Partie d'essai (titanic) créée sous `sauvegardes`, comme par l'accueil ; son noyau n'est pas démarré."""
    import mission_data.partie as P
    monkeypatch.setattr(P, "SAUVEGARDES", sauvegardes)
    return P.Partie.creer(JEUX / "titanic.csv", "Survived", nom=nom)
