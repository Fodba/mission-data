"""Mise en place du bac à sable d'un noyau : étapes (1) à (3) de R-NO-02, côté serveur.

Un noyau exécute le code du joueur. Avant qu'une seule instruction de ce code tourne, le serveur :
1. vérifie les préalables : Windows, sauvegardes dans le dossier du projet, volumes qui gardent les droits d'accès,
   copie de l'interpréteur `noyau-python/` et son `python3XX._pth` (R-SEC-27, rétablis au même chemin s'ils
   diffèrent) ;
2. pose les droits (R-SEC-25, R-SEC-18, R-SEC-28), fabrique le jeton restreint à faible intégrité (niveaux A et B
   réunis, jamais l'un sans l'autre), crée le Job Object et lance le noyau **suspendu**, rattaché au job ;
3. contrôle le processus réel encore suspendu (R-SEC-17) et ne le reprend que si tout est conforme.
Une étape qui échoue lève `EchecBacASable` avec son nom (M-NO-01, M-NO-16 pour « disque », M-NO-02 pour « système ») ;
tout processus lancé est alors arrêté sans avoir été repris : aucun code n'a tourné.

Le jeton (mesures du prototype T13 et de T12, `docs/securite/prototype-niveau-b.md`, rapport de T12) : SID
restreignants = lecture générale (`SID_LECTURE_GENERALE`), Tous, SID commun de l'installation, SID du noyau, SID de
connexion (`AVEC_SID_CONNEXION`) ; compte gardé normal ; seul privilège `SeChangeNotifyPrivilege` ; DACL par défaut
ouverte au système, au compte et au SID du noyau. Les primitives Windows sont dans `confinement`, appelées par le
module (`confinement.lancer(...)`) : les tests les remplacent pour simuler une étape qui échoue.
"""
from __future__ import annotations

import contextlib
import ctypes
import hashlib
import os
import re
import shutil
import sys
from pathlib import Path

from .noyau import ErreurNoyau

RACINE = Path(__file__).resolve().parent.parent
"""Dossier du projet : les sauvegardes doivent y être (R-NO-02 (1)), les droits du jeu n'existent que dedans."""
COPIE = RACINE / "noyau-python"
"""Copie de l'interpréteur réservée aux noyaux (R-SEC-27), ignorée par git. Le serveur ne tourne jamais dessus."""
PYTHON_BASE = Path(sys.base_prefix)
"""Interpréteur de base, source de la copie ; relu à chaque appel de `verifier_copie` (les tests le remplacent)."""
SITE_PACKAGES = RACINE / ".venv" / "Lib" / "site-packages"
"""Bibliothèques du jeu : le SID commun les lit (et rien d'autre du `.venv`, ni `Scripts` ni `pyvenv.cfg`)."""
DOSSIER_POLICES = RACINE / "noyau-polices"
"""Cache des polices de matplotlib (R-NO-14) : construit par le serveur au format JSON, lu par tous les noyaux,
inscriptible par aucun ; chaque noyau le copie dans son `MPLCONFIGDIR`. Ignoré par git."""
FICHIER_SID_COMMUN = COPIE / "sid-commun.txt"
"""Où le SID commun est gardé d'un lancement à l'autre (un SID n'est pas un secret : les noyaux peuvent le lire)."""

SID_USERS, SID_PAQUETS, SID_TOUS, SID_SYSTEME = "S-1-5-32-545", "S-1-15-2-1", "S-1-1-0", "S-1-5-18"
SID_LECTURE_GENERALE = SID_USERS
"""SID restreignant de lecture générale (R-SEC-25, M-32) : Users. La variante « Tous les paquets d'application »
(`SID_PAQUETS`) a été mesurée à l'étape 1 de T12 : `CreateRestrictedToken` la refuse comme SID restreignant (erreur
87, paramètre incorrect), elle est donc impossible par ce mécanisme. Conséquence dite au joueur : le texte T-U de
`specs/noyau.md` (lecture des fichiers rangés hors du dossier personnel)."""
AVEC_SID_CONNEXION = True
"""Le jeton garde le SID de connexion : sans lui, `user32` ne s'initialise pas et `import ctypes` casse (prototype),
et le noyau meurt au démarrage même sur un bureau propre (mesure de T12)."""
BUREAU_PROPRE = True
"""Station de fenêtres et bureau propres au noyau (R-SEC-20 c). Adopté sur mesure (étape 1 de T12) : sur le bureau du
joueur, une capture d'écran faite depuis le noyau réussissait (contenu réel de l'écran) ; sur son bureau propre, le
noyau ne voit qu'un bureau vide et n'a pas accès au presse-papiers du joueur."""

INTEGRITE_FAIBLE = 0x1000
"""Niveau d'intégrité du jeton (SECURITY_MANDATORY_LOW_RID) : niveau A, jamais sans les SID restreignants (niveau B)."""
PRIVILEGES_PERMIS = ["SeChangeNotifyPrivilege"]
"""Seul privilège admis dans le jeton du noyau, contrôlé par son nom sur le processus suspendu (R-SEC-17 d)."""

ETAPES = ("système", "disque", "emplacement des sauvegardes", "copie de l'interpréteur", "droits", "jeton",
          "bureau", "lancement", "Job Object", "processus enfants", "contrôle")
"""Noms d'étape de R-NO-02, tels qu'ils paraissent dans M-NO-01."""

M_NO_01 = ("Le bac à sable du noyau n'a pas pu être mis en place (étape : {etape}). Par prudence, aucun code n'est "
           "exécuté. Réessayez ; si le problème persiste, relancez le jeu.")
M_NO_02 = ("Le bac à sable du noyau n'existe que sous Windows. Par prudence, le code n'est pas exécuté sur ce système. "
           "Le reste du jeu reste disponible.")
M_NO_16 = ("Le dossier du jeu est sur un disque qui ne garde pas les droits d'accès (clé USB ou carte mémoire, par "
           "exemple) : le bac à sable ne peut pas y fonctionner et aucun code n'est exécuté. Copiez le dossier du jeu "
           "sur le disque de l'ordinateur, puis relancez `lancer.bat`.")

EXECUTABLES = ("python.exe", "pythonw.exe", "python3.dll", f"python{sys.version_info.major}{sys.version_info.minor}.dll",
               "vcruntime140.dll", "vcruntime140_1.dll")
"""Fichiers de la racine de l'interpréteur copiés et comparés par empreinte (ceux qui existent)."""
HORS_COPIE = {"site-packages", "test", "idlelib", "tkinter", "turtledemo", "ensurepip"}
"""Dossiers de `Lib` que la copie ne prend pas : `site-packages` vient du `.venv` par le `._pth`, le reste est inutile
au noyau. Les `__pycache__` de la base sont copiés avec leurs sources (dates gardées, donc valides) : le noyau tourne
en `-B` sans droit d'écriture sur la copie, et sans eux il recompilait la bibliothèque standard à chaque démarrage
(mesure de T12 : 9,5 s par démarrage)."""
FORMAT_COPIE = "2"
"""Version du format de la copie, écrite avec celle de Python : la changer refait la copie de `Lib/` une fois (le
format 2 ajoute les `__pycache__`)."""
NOM_PTH = f"python{sys.version_info.major}{sys.version_info.minor}._pth"
FICHIER_VERSION = "version-noyau.txt"
MODULE_NOYAU = "mission_data.noyau_worker"


class EchecBacASable(ErreurNoyau):
    """Une étape du démarrage du bac à sable a échoué : aucun code n'est exécuté. `etape` : nom de R-NO-02.

    Le texte est M-NO-01 avec l'étape, sauf « disque » (M-NO-16) et « système » (M-NO-02). `cause` garde l'erreur
    Windows pour le journal du serveur ; elle ne paraît jamais dans le message du joueur."""

    def __init__(self, etape: str, cause: BaseException | None = None):
        texte = {"disque": M_NO_16, "système": M_NO_02}.get(etape) or M_NO_01.format(etape=etape)
        super().__init__(texte)
        self.etape = etape
        self.cause = cause


@contextlib.contextmanager
def _etape(nom: str):
    """Range toute erreur Windows (`OSError`) levée dans le bloc sous l'étape `nom`."""
    try:
        yield
    except EchecBacASable:
        raise
    except OSError as exc:
        raise EchecBacASable(nom, exc) from exc


def est_windows() -> bool:
    """Vrai sous Windows, seul système où le bac à sable existe (R-NO-03)."""
    return sys.platform == "win32"


def _confinement():
    """Module des primitives Windows, importé seulement après le contrôle du système (il charge `advapi32`)."""
    from . import confinement
    return confinement


def droits_persistants(chemin) -> bool:
    """Vrai si le volume de `chemin` garde les droits d'accès (NTFS) ; faux sur FAT ou exFAT (M-NO-16)."""
    return _confinement().droits_persistants(chemin)


def plafond_memoire() -> int:
    """Plafond de mémoire d'un noyau : min(2 Go, moitié de la mémoire physique), en octets (R-NO-18, validé par Fef)."""
    class MEMORYSTATUSEX(ctypes.Structure):
        _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong)] + [
            (n, ctypes.c_ulonglong) for n in ("total", "dispo", "ptotal", "pdispo", "vtotal", "vdispo", "ext")]
    m = MEMORYSTATUSEX()
    m.dwLength = ctypes.sizeof(m)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
        raise OSError(ctypes.GetLastError(), "GlobalMemoryStatusEx")
    return min(2 * 1024 ** 3, m.total // 2)


def _sous(chemin: Path, dossier: Path) -> bool:
    """Vrai si `chemin` est `dossier` ou en dessous (casse et séparateurs ignorés, chemins résolus)."""
    c = os.path.normcase(str(Path(chemin).resolve()))
    d = os.path.normcase(str(Path(dossier).resolve())).rstrip("\\/")
    return c == d or c.startswith(d + os.sep)


# ---------------------------------------------------------------------------------------------------------------------
# Copie de l'interpréteur (R-SEC-27 (1))
# ---------------------------------------------------------------------------------------------------------------------
_empreintes_base: dict[tuple, str] = {}


def _empreinte(fichier: Path) -> str:
    h = hashlib.sha256()
    with open(fichier, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


def _empreinte_base(fichier: Path) -> str:
    """Empreinte d'un fichier de l'interpréteur de base, gardée tant que sa taille et sa date ne changent pas : la
    base ne change qu'à une mise à jour de Python, la copie est relue à chaque démarrage."""
    etat = fichier.stat()
    cle = (str(fichier), etat.st_size, etat.st_mtime_ns)
    if cle not in _empreintes_base:
        _empreintes_base[cle] = _empreinte(fichier)
    return _empreintes_base[cle]


def contenu_pth() -> str:
    """`._pth` de la copie : `Lib`, `DLLs`, `site-packages` du `.venv` et racine du projet en chemins absolus, sans
    `import site` (mode isolé : ni registre, ni variables `PYTHON*`, ni `.pth` de `site-packages`)."""
    return "\n".join(["Lib", "DLLs", str(SITE_PACKAGES.resolve()), str(RACINE)]) + "\n"


def _fichiers_compares(base: Path) -> list[Path]:
    """Exécutables et DLL de l'interpréteur, chemins relatifs : ceux de la racine, puis ceux de `DLLs/`."""
    racine = [Path(n) for n in EXECUTABLES if (base / n).is_file()]
    dlls = sorted(Path("DLLs") / p.name for p in (base / "DLLs").iterdir() if p.suffix.lower() in (".pyd", ".dll"))
    return racine + dlls


def verifier_copie(dossier: Path | None = None) -> Path:
    """Crée ou rétablit la copie de l'interpréteur dans `dossier` (par défaut `COPIE`) ; rend son `python.exe`.

    Compare version, empreinte SHA-256 de chaque exécutable et DLL, et contenu du `._pth` à ce qu'ils doivent être ;
    réécrit au **même chemin** ce qui diffère (la règle de pare-feu vise ce chemin, R-SEC-27). La bibliothèque
    standard (`Lib/`) est copiée une fois, puis à chaque changement de version de Python ou de `FORMAT_COPIE`.
    Échec : étape « copie de l'interpréteur »."""
    dossier = Path(dossier) if dossier is not None else COPIE
    base = Path(PYTHON_BASE)
    with _etape("copie de l'interpréteur"):
        if not (base / "python.exe").is_file() or not (base / "Lib" / "os.py").is_file():
            raise FileNotFoundError(2, f"interpréteur de base introuvable : {base}")
        dossier.mkdir(parents=True, exist_ok=True)
        version = f"{sys.version}\nformat {FORMAT_COPIE}"
        fichier_version = dossier / FICHIER_VERSION
        if not fichier_version.is_file() or fichier_version.read_text("utf-8") != version:
            for nom in ("Lib", "DLLs"):
                if (dossier / nom).exists():
                    shutil.rmtree(dossier / nom)
            shutil.copytree(base / "Lib", dossier / "Lib",
                            ignore=lambda d, noms: [n for n in noms if n in HORS_COPIE])
            (dossier / "DLLs").mkdir()
            fichier_version.write_text(version, "utf-8")
        for relatif in _fichiers_compares(base):
            cible = dossier / relatif
            if not cible.is_file() or _empreinte(cible) != _empreinte_base(base / relatif):
                shutil.copyfile(base / relatif, cible)
        pth = dossier / NOM_PTH
        if not pth.is_file() or pth.read_text("utf-8") != contenu_pth():
            pth.write_text(contenu_pth(), "utf-8")
    return dossier / "python.exe"


# ---------------------------------------------------------------------------------------------------------------------
# SID et droits (R-SEC-25, R-SEC-18, R-SEC-28)
# ---------------------------------------------------------------------------------------------------------------------
_FORME_SID = re.compile(r"S-1-9(-\d+){4}")


def sid_commun() -> str:
    """SID commun de l'installation : tiré une fois, gardé dans `FICHIER_SID_COMMUN`, relu ensuite. Tous les noyaux
    le portent ; il ouvre en lecture les dossiers du jeu (copie, `site-packages`, `mission_data/`, `exemples/`)."""
    if FICHIER_SID_COMMUN.is_file():
        lu = FICHIER_SID_COMMUN.read_text("ascii").strip()
        if _FORME_SID.fullmatch(lu):
            return lu
    sid = _confinement().sid_aleatoire()
    FICHIER_SID_COMMUN.parent.mkdir(parents=True, exist_ok=True)
    FICHIER_SID_COMMUN.write_text(sid + "\n", "ascii")
    return sid


def _est_fichier_ordinaire(chemin: Path) -> bool:
    """Fichier ordinaire, sans point d'analyse (ni jonction ni lien) : seul objet dont le serveur touche les droits."""
    try:
        etat = os.lstat(chemin)
    except OSError:
        return False
    return (not getattr(etat, "st_file_attributes", 0) & 0x400) and os.path.isfile(chemin) \
        and not os.path.islink(chemin)


def _accorder_si_absent(chemin: Path, sid: str, droits: int, heritable: bool) -> None:
    C = _confinement()
    if not C.a_le_droit(chemin, sid, droits, heritable):
        C.accorder(chemin, sid, droits, heritable=heritable)


def poser_droits(sid_noyau: str, travail: Path, lectures) -> None:
    """Droits d'un noyau, posés ou rétablis à chaque démarrage (étape « droits »).

    - SID commun : lecture héritée sur la copie, `site-packages`, `mission_data/`, `exemples/` et le cache des
      polices ; liste seule, non héritée, sur la racine du projet. Posés une fois (11 s sur `site-packages`, puis un
      `pip install` hérite), seulement vérifiés ensuite.
    - Dossier de travail : modification héritée pour le seul SID du noyau, étiquette faible héritée ; les ACE d'un
      SID du jeu laissées par un noyau précédent de ce dossier (autre lancement du jeu) sont retirées.
    - `lectures` : lecture pour le SID du noyau ; un fichier (`dossier_client.csv`) reçoit une ACE explicite non
      héritable, posée ou rétablie à chaque démarrage (un fichier recréé n'hérite d'aucun droit de la partie) ; un
      dossier (`fichiers/`) une ACE héritée, et ses fichiers ordinaires du premier niveau retrouvent l'héritage (un
      fichier déplacé garde ses anciens droits) ; jonctions et liens ne sont jamais suivis.
    """
    C = _confinement()
    commun = sid_commun()
    for cible in (COPIE, SITE_PACKAGES, RACINE / "mission_data", RACINE / "exemples", DOSSIER_POLICES):
        _accorder_si_absent(cible, commun, C.LECTURE, True)
    _accorder_si_absent(RACINE, commun, C.LISTE, False)

    travail.mkdir(parents=True, exist_ok=True)
    anciens = {a["sid"] for a in C.aces(travail) if a["sid"] and a["sid"].startswith("S-1-9-")
               and not a["drapeaux"] & C.INHERITED_ACE and a["sid"] != sid_noyau}
    for ancien in sorted(anciens):
        C.retirer(travail, ancien)
    _accorder_si_absent(travail, sid_noyau, C.MODIFICATION, True)
    C.etiqueter_faible(travail)

    for lecture in map(Path, lectures):
        if lecture.is_dir() and not os.path.islink(lecture):
            _accorder_si_absent(lecture, sid_noyau, C.LECTURE, True)
            for f in lecture.iterdir():
                if _est_fichier_ordinaire(f):
                    C.retablir_heritage(f)
        elif _est_fichier_ordinaire(lecture):
            _accorder_si_absent(lecture, sid_noyau, C.LECTURE, False)


# ---------------------------------------------------------------------------------------------------------------------
# Cache des polices (R-NO-14)
# ---------------------------------------------------------------------------------------------------------------------
def preparer_polices() -> None:
    """Construit une fois, dans le serveur, le cache des polices de matplotlib (JSON, jamais pickle).

    Sans lui, chaque noyau neuf reconstruit le cache à son premier graphique (≈ 30 s mesurées). Un échec n'empêche
    pas le noyau de démarrer : il est écrit dans la console du serveur, et le noyau construira son propre cache."""
    with _etape("droits"):
        DOSSIER_POLICES.mkdir(parents=True, exist_ok=True)
    try:
        from matplotlib import font_manager
        cible = DOSSIER_POLICES / f"fontlist-v{font_manager.FontManager.__version__}.json"
        if not cible.is_file():
            font_manager.json_dump(font_manager.FontManager(), str(cible))
    except Exception as exc:  # le cache n'est qu'un gain de temps : on le dit, on continue
        print(f"Cache des polices de matplotlib non construit ({type(exc).__name__}) : le premier graphique de "
              "chaque partie sera plus lent.", file=sys.stderr)


# ---------------------------------------------------------------------------------------------------------------------
# Jeton, environnement, lancement, contrôle
# ---------------------------------------------------------------------------------------------------------------------
def sids_restreignants(sid_noyau: str) -> list[str]:
    """Ensemble exact des SID restreignants du jeton d'un noyau (R-SEC-25)."""
    C = _confinement()
    sids = [SID_LECTURE_GENERALE, SID_TOUS, sid_commun(), sid_noyau]
    if AVEC_SID_CONNEXION:
        sids.append(C.sid_connexion())
    return sids


def dacl_par_defaut(sid_noyau: str) -> str:
    """DACL des objets que le noyau crée sans en hériter une : système, compte, SID du noyau (sans elle, Python
    s'arrête faute d'aléa, prototype)."""
    return f"D:(A;;GA;;;{SID_SYSTEME})(A;;GA;;;{_confinement().sid_utilisateur()})(A;;GA;;;{sid_noyau})"


def environnement(travail: Path, sid_noyau: str) -> dict[str, str]:
    """Environnement du noyau en liste fermée (R-SEC-21), jamais une copie de `os.environ`.

    Tout ce qu'une bibliothèque pourrait écrire (temporaire, profil, caches) pointe dans le dossier de travail ; le
    noyau crée lui-même ces dossiers (le serveur n'écrit rien dans `travail/`, R-SEC-24). Les `MISSION_DATA_*` sont
    posées ici pour le noyau, jamais recopiées de l'environnement du serveur ; `PROCESSOR_*` : quatre noms."""
    systeme = os.environ.get("SYSTEMROOT", r"C:\Windows")
    t = str(travail)
    env = {
        "SYSTEMROOT": systeme, "WINDIR": systeme, "SYSTEMDRIVE": systeme[:2],
        "PATH": f"{systeme}\\System32;{systeme};{COPIE}",
        "NUMBER_OF_PROCESSORS": os.environ.get("NUMBER_OF_PROCESSORS", str(os.cpu_count() or 1)),
        "TEMP": f"{t}\\.temp", "TMP": f"{t}\\.temp", "JOBLIB_TEMP_FOLDER": f"{t}\\.temp",
        "USERPROFILE": t, "HOME": t, "APPDATA": f"{t}\\.profil", "LOCALAPPDATA": f"{t}\\.profil",
        "MPLCONFIGDIR": f"{t}\\.matplotlib", "MPLBACKEND": "Agg", "SCIKIT_LEARN_DATA": f"{t}\\.scikit_learn_data",
        "PYTHONDONTWRITEBYTECODE": "1",
        "MISSION_DATA_POLICES": str(DOSSIER_POLICES),
        "MISSION_DATA_SDDL_TUBES": sddl_tubes(sid_noyau),
    }
    for nom in ("PROCESSOR_ARCHITECTURE", "PROCESSOR_IDENTIFIER", "PROCESSOR_LEVEL", "PROCESSOR_REVISION"):
        if nom in os.environ:
            env[nom] = os.environ[nom]
    return env


def sddl_tubes(sid_noyau: str) -> str:
    """Descripteur des tubes nommés créés dans le noyau (remède de R-SEC-19, M-34) : système, compte et SID du noyau ;
    jamais Tous ni l'anonyme (descripteur par défaut des tubes, refusé par le contrôle restreint)."""
    return dacl_par_defaut(sid_noyau)


def sddl_bureau(sid_noyau: str) -> str:
    """Descripteur de la station et du bureau propres au noyau (R-SEC-20 c) : ouverts au système, au compte et au SID
    du noyau seulement ; étiquette faible (`NW`), sans laquelle un processus à faible intégrité n'y crée rien."""
    return dacl_par_defaut(sid_noyau) + "S:(ML;;NW;;;LW)"


def controler_bureau(processus, pret: dict) -> None:
    """Contrôle du bureau (R-SEC-17, R-SEC-20 c), après la reprise et avant tout code de la partie : le noyau dit,
    dans son message « prêt », la station et le bureau où tournent ses fils (`GetUserObjectInformationW`, lus avant
    son préambule) ; ils doivent être ceux que le serveur a créés pour lui. Sinon : étape « contrôle »."""
    if not BUREAU_PROPRE:
        return
    attendu = processus.bureau.nom if processus.bureau is not None else None
    if attendu is None or pret.get("bureau") != attendu:
        raise EchecBacASable("contrôle", OSError(0, f"bureau du noyau : {pret.get('bureau')!r}, attendu {attendu!r}"))


def _controler(lu: dict, attendus: list[str]) -> None:
    """Compare la preuve lue sur le processus à ce qu'exige R-SEC-17 ; lève OSError au premier écart."""
    sids = lu.get("sids_restreignants")
    ecarts = []
    if lu.get("integrite") != INTEGRITE_FAIBLE:
        ecarts.append("intégrité")
    if not isinstance(sids, list) or set(sids) != set(attendus) or len(sids) != len(set(attendus)):
        ecarts.append("SID restreignants")
    if lu.get("privileges") != PRIVILEGES_PERMIS:
        ecarts.append("privilèges")
    if lu.get("dans_job") is not True:
        ecarts.append("job")
    if lu.get("sans_enfant") is not True:
        ecarts.append("politique sans processus enfant")
    if ecarts:
        raise OSError(0, f"contrôle du noyau : {', '.join(ecarts)} non conformes")


def _etape_du_lancement(exc: OSError) -> str:
    """Étape d'une erreur de `confinement.lancer`, d'après l'appel Windows qu'elle nomme."""
    texte = str(exc)
    if "sans processus enfant" in texte:
        return "processus enfants"
    if "AssignProcessToJobObject" in texte:
        return "Job Object"
    return "lancement"


def lancer(noyau):
    """Étapes (1) à (3) de R-NO-02 pour `noyau` (`noyau.Noyau`) ; rend le `ProcessusConfine` contrôlé et repris.

    Lit sur le noyau son dossier de travail, ses lectures et son plafond de mémoire ; lui tire son SID au premier
    démarrage. En cas d'échec, `EchecBacASable` avec l'étape ; un processus déjà lancé est arrêté (`kill`, puis
    `fermer`) sans avoir été repris."""
    if not est_windows():
        raise EchecBacASable("système")
    travail, lectures, plafond = Path(noyau.dossier_travail), noyau.lectures, noyau.plafond_memoire
    if not _sous(travail, RACINE):
        raise EchecBacASable("emplacement des sauvegardes")
    with _etape("disque"):
        persistants = droits_persistants(RACINE) and droits_persistants(travail)
    if not persistants:
        raise EchecBacASable("disque")
    executable = verifier_copie()
    C = _confinement()
    if noyau.sid is None:
        noyau.sid = C.sid_aleatoire()
    sid_noyau = noyau.sid
    preparer_polices()  # avant les droits : son dossier en reçoit
    with _etape("droits"):
        poser_droits(sid_noyau, travail, lectures)
    with _etape("jeton"):
        attendus = sids_restreignants(sid_noyau)
        jeton = C.jeton_restreint(attendus, integrite_faible=True, dacl_par_defaut=dacl_par_defaut(sid_noyau))
    bureau = None
    try:
        options = {}
        if BUREAU_PROPRE:
            with _etape("bureau"):
                bureau = C.creer_bureau(sddl_bureau(sid_noyau))
            options["bureau"] = bureau.nom
        with _etape("Job Object"):
            job = C.creer_job(plafond)
        try:
            proc = C.lancer(str(executable), ["-X", "utf8", "-u", "-B", "-m", MODULE_NOYAU], jeton, job,
                            str(travail), environnement(travail, sid_noyau), **options)
        except OSError as exc:
            C.fermer_handle(job)
            raise EchecBacASable(_etape_du_lancement(exc), exc) from exc
    except EchecBacASable:
        if bureau is not None:
            bureau.fermer()
        raise
    finally:
        C.fermer_handle(jeton)
    proc.bureau = bureau
    try:
        with _etape("contrôle"):
            _controler(C.preuve(proc), attendus)
        with _etape("lancement"):
            proc.reprendre()
    except EchecBacASable:
        proc.kill()
        proc.fermer()
        raise
    return proc
