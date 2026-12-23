"""Préambule du noyau confiné, exécuté dans le noyau avant tout code du joueur (R-SEC-19, R-NO-09, R-NO-14).

`noyau_worker` appelle `installer()` en tête, avant d'importer matplotlib. Dans l'ordre :
0. sonde réseau lancée (R-SEC-27 (3), R-NO-15) : une tentative de connexion vers une adresse de documentation dit si
   le pare-feu du noyau est en service (« bloque ») ou non (« ouvert »). Elle tourne dans un fil pendant la suite du
   démarrage, pour ne pas l'allonger de son délai, et `conclure_sonde` l'attend avant le message « prêt » : `RESEAU`
   est posé avant tout code, préambule de la partie compris ;
1. dossiers du profil, du temporaire et des caches créés dans le dossier de travail (l'environnement les y pointe ;
   le serveur n'écrit rien dans `travail/`, R-SEC-24) ;
2. cache des polices de matplotlib copié depuis le dossier construit par le serveur (sinon ≈ 30 s au premier
   graphique de chaque partie) ;
3. remède des tubes nommés : sous le jeton restreint, un tube créé sans descripteur reçoit celui du système de
   fichiers des tubes (lecture à Tous et à l'anonyme), que le contrôle restreint refuse au noyau lui-même ;
   `multiprocessing.pool.ThreadPool` (backend « threading » de joblib, forêts `n_jobs≠1`) en crée un. Le descripteur
   posé (`MISSION_DATA_SDDL_TUBES`, fixé par le serveur) n'ouvre le tube qu'au système, au compte et au SID du noyau ;
4. `os.system` et `os.startfile` refusés par une `PermissionError` : la politique « aucun processus enfant » les
   fait échouer de toute façon, mais `os.system` ne lèverait rien (code d'échec seulement) ;
5. journal des opérations de fichier (crochet d'audit), pour dire au joueur si une `PermissionError` vient d'une
   lecture (M-NO-10) ou d'une écriture (M-NO-07) refusée par le bac à sable (`nature_refus`, qui reconnaît aussi une
   connexion refusée par le pare-feu, M-NO-15) ;
6. `joblib` réglé sur le backend « threading », hors de tout `with`, dans le fil qui exécutera les cellules (le
   réglage est propre à chaque fil, `menaces.md` §7 n° 14) : `n_jobs` calcule par fils.

Ce module est importé (jamais lancé) : `noyau_worker` et ce préambule partagent ainsi le même journal.
"""
from __future__ import annotations

import collections
import ctypes
import ctypes.wintypes as wt
import errno
import os
import shutil
import socket
import sys
import threading
from pathlib import Path

ERREUR_PROCESSUS_BLOQUE = 367
"""`ERROR_CHILD_PROCESS_BLOCKED` : création de processus refusée par la politique du noyau (R-SEC-19)."""
TEXTE_PROCESSUS = "le bac à sable refuse la création d'un processus"

ERREUR_RESEAU_BLOQUE = 10013
"""`WSAEACCES` : création de socket ou connexion refusée par le système. C'est ce que reçoit un programme visé par
une règle de blocage du pare-feu Windows ; un délai dépassé, un refus du destinataire ou un réseau injoignable
portent d'autres codes."""
ADRESSE_SONDE = ("192.0.2.1", 9)
"""Cible de la sonde : adresse réservée à la documentation (TEST-NET-1, RFC 5737), que personne n'attribue, port
« discard ». Aucune donnée n'est envoyée ; sans pare-feu, la tentative se perd et finit par le délai."""
DELAI_SONDE = 1.0
"""Secondes laissées à la tentative de connexion de la sonde. Un refus du pare-feu est immédiat ; seul un réseau
ouvert attend ce délai."""

_OPERATIONS: collections.deque = collections.deque(maxlen=16)
"""Dernières opérations de fichier du noyau : (chemin normalisé, « lecture » ou « ecriture »)."""
_EVENEMENTS_ECRITURE = {"os.remove", "os.rmdir", "os.mkdir", "os.rename", "os.chmod", "os.truncate", "os.link",
                        "os.symlink", "os.utime", "shutil.copyfile", "shutil.copymode", "shutil.copystat",
                        "shutil.move", "shutil.rmtree"}
_DRAPEAUX_ECRITURE = os.O_WRONLY | os.O_RDWR | os.O_APPEND | os.O_CREAT | os.O_TRUNC


def _creer_dossiers() -> None:
    """Crée les dossiers que l'environnement du noyau désigne dans son dossier de travail."""
    for nom in ("TEMP", "APPDATA", "LOCALAPPDATA", "MPLCONFIGDIR"):
        if os.environ.get(nom):
            os.makedirs(os.environ[nom], exist_ok=True)


def _copier_polices() -> None:
    """Copie le cache des polices du serveur dans `MPLCONFIGDIR`, s'il diffère de celui du noyau (R-NO-14)."""
    source, cible = os.environ.get("MISSION_DATA_POLICES"), os.environ.get("MPLCONFIGDIR")
    if not source or not cible:
        return
    for cache in Path(source).glob("fontlist-v*.json"):
        copie = Path(cible) / cache.name
        if not copie.is_file() or copie.read_bytes() != cache.read_bytes():
            shutil.copyfile(cache, copie)


def _installer_tubes_nommes(sddl: str) -> None:
    """Remplace `_winapi.CreateNamedPipe` (seul créateur de tubes de `multiprocessing`) par le même appel muni du
    descripteur `sddl`."""
    import _winapi

    advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    creer = kernel32.CreateNamedPipeW
    creer.restype = wt.HANDLE
    creer.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, wt.DWORD, wt.DWORD, wt.DWORD, wt.DWORD, ctypes.c_void_p]
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    convertir = advapi32.ConvertStringSecurityDescriptorToSecurityDescriptorW
    convertir.argtypes = [wt.LPCWSTR, wt.DWORD, ctypes.POINTER(ctypes.c_void_p), ctypes.c_void_p]
    invalide = wt.HANDLE(-1).value

    class _SA(ctypes.Structure):
        _fields_ = [("nLength", wt.DWORD), ("lpSecurityDescriptor", ctypes.c_void_p), ("bInheritHandle", wt.BOOL)]

    def creer_tube(nom, mode_ouverture, mode_tube, instances, sortie, entree, delai, _sa_ignore):
        sd = ctypes.c_void_p()
        if not convertir(sddl, 1, ctypes.byref(sd), None):
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            sa = _SA(ctypes.sizeof(_SA), sd, False)
            h = creer(nom, mode_ouverture, mode_tube, instances, sortie, entree, delai, ctypes.byref(sa))
            if h in (None, invalide):
                raise ctypes.WinError(ctypes.get_last_error())
            return h
        finally:
            kernel32.LocalFree(sd)

    _winapi.CreateNamedPipe = creer_tube


def refus_processus(*_args, **_kwargs):
    """Remplaçant de `os.system` et `os.startfile` : aucun programme ne se lance depuis le noyau (R-NO-09)."""
    raise PermissionError(errno.EACCES, TEXTE_PROCESSUS, None, ERREUR_PROCESSUS_BLOQUE)


def _chemin(valeur) -> str | None:
    """Chemin normalisé d'un argument d'audit (texte, octets ou objet chemin), None pour un descripteur."""
    try:
        if isinstance(valeur, int):
            return None
        texte = os.fsdecode(os.fspath(valeur))
        return os.path.normcase(os.path.abspath(texte))
    except (TypeError, ValueError):
        return None


def _journal(evenement: str, args: tuple) -> None:
    """Crochet d'audit : retient les dernières ouvertures et modifications de fichiers. Ne lève jamais."""
    try:
        if evenement == "open":
            chemin, mode, drapeaux = (tuple(args) + (None, None, 0))[:3]
            ecriture = any(c in mode for c in "wax+") if isinstance(mode, str) \
                else bool((drapeaux or 0) & _DRAPEAUX_ECRITURE)
            nature = "ecriture" if ecriture else "lecture"
        elif evenement in _EVENEMENTS_ECRITURE:
            nature = "ecriture"
        elif evenement in ("os.listdir", "os.scandir"):
            nature = "lecture"
        else:
            return
        for valeur in args[:2] if evenement in ("os.rename", "os.link", "os.symlink", "shutil.copyfile",
                                                 "shutil.move") else args[:1]:
            chemin = _chemin(valeur)
            if chemin:
                _OPERATIONS.append((chemin, nature))
    except Exception:  # un crochet d'audit qui lève casserait l'opération du joueur
        pass


def _chaine(exc: BaseException):
    """L'exception et ses causes (`__cause__`, `__context__`), sans boucle.

    Une `urllib.error.URLError` porte l'`OSError` de la connexion refusée dans `reason`, sans toujours la chaîner (une
    bibliothèque peut la construire elle-même) : `reason` est alors suivie en premier."""
    vues = set()
    while exc is not None and id(exc) not in vues and len(vues) < 20:
        vues.add(id(exc))
        yield exc
        raison = getattr(exc, "reason", None)
        exc = raison if isinstance(raison, BaseException) else (exc.__cause__ or exc.__context__)


def _refus_reseau(exc: BaseException) -> bool:
    """Vrai si `exc` est le refus d'un socket ou d'une connexion par le système (`WSAEACCES`)."""
    return isinstance(exc, OSError) and getattr(exc, "winerror", None) == ERREUR_RESEAU_BLOQUE


def sonder_reseau() -> str:
    """Sonde réseau du noyau (R-SEC-27 (3)) : une tentative de connexion TCP vers `ADRESSE_SONDE`, bornée par
    `DELAI_SONDE`. Rend « bloque » si le système refuse la création du socket ou la connexion (`WSAEACCES`), « ouvert »
    pour tout autre résultat : connexion établie, délai dépassé, refus du destinataire, réseau injoignable, erreur
    inattendue.

    Le doute profite à « ouvert » : le jeu ne promet « connexions directes bloquées » que sur un refus constaté.
    Ne lève jamais : la sonde ne bloque pas le démarrage du noyau (R-NO-02)."""
    try:
        sonde = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            sonde.settimeout(DELAI_SONDE)
            sonde.connect(ADRESSE_SONDE)
        finally:
            sonde.close()
    except Exception as exc:
        return "bloque" if _refus_reseau(exc) else "ouvert"
    return "ouvert"


RESEAU: str | None = None
"""Résultat de la sonde de ce noyau (« bloque » ou « ouvert »), posé par `conclure_sonde` avant le message « prêt » ;
None tant que la sonde n'est pas conclue."""
_SONDE: tuple[threading.Thread, list] | None = None
"""Fil de la sonde en cours et liste où il dépose son résultat (`_lancer_sonde`)."""


def _lancer_sonde() -> None:
    """Lance la sonde dans un fil. Sans règle de pare-feu, la tentative dure tout `DELAI_SONDE` : menée pendant
    l'import des bibliothèques du noyau, qui prend plus longtemps, elle n'ajoute rien au démarrage."""
    global _SONDE
    resultat: list = []
    fil = threading.Thread(target=lambda: resultat.append(sonder_reseau()), name="sonde-reseau", daemon=True)
    fil.start()
    _SONDE = (fil, resultat)


def conclure_sonde() -> str:
    """Attend la fin de la sonde lancée par `installer`, pose `RESEAU` et le rend. Appelée par `noyau_worker` juste
    avant le message « prêt », donc avant tout code. Une sonde absente ou qui n'a pas répondu dans son délai (plus
    une marge d'une seconde) vaut « ouvert » : jamais de blocage promis sans l'avoir constaté."""
    global RESEAU
    resultat: list = []
    if _SONDE is not None:
        fil, resultat = _SONDE
        fil.join(DELAI_SONDE + 1.0)
    RESEAU = resultat[0] if resultat else "ouvert"
    return RESEAU


def nature_refus(exc: BaseException) -> str | None:
    """Ce que le bac à sable a refusé, d'après une erreur de cellule : « processus » (M-NO-05), « reseau » (M-NO-15),
    « ecriture » (M-NO-07), « lecture » (M-NO-10), ou None si l'erreur ne vient pas du bac à sable.

    Une création de processus refusée porte `WinError 367`, éventuellement en cause d'une autre erreur (`loky`,
    `multiprocessing`). Une connexion refusée par le pare-feu du noyau porte `WinError 10013`, souvent en cause d'une
    erreur de bibliothèque (`urllib.error.URLError`, `requests.ConnectionError`) ; un délai dépassé, un refus du
    destinataire ou un nom inconnu ne viennent pas du bac à sable. Une `PermissionError` sur un fichier prend la
    nature de la dernière opération du noyau sur ce chemin. Une `FileNotFoundError` sur un chemin absolu hors de la
    partie est une lecture hors des fichiers permis (R-NO-17) ; dans la partie, c'est une simple faute de nom."""
    for e in _chaine(exc):
        if getattr(e, "winerror", None) == ERREUR_PROCESSUS_BLOQUE or "WinError 367" in str(e):
            return "processus"
    for e in _chaine(exc):
        if _refus_reseau(e):
            return "reseau"
    for e in _chaine(exc):
        if not isinstance(e, OSError) or e.filename is None:
            continue
        chemin = _chemin(e.filename)
        nature = next((n for vu, n in reversed(_OPERATIONS) if vu == chemin), "lecture")
        if isinstance(e, PermissionError) or e.errno in (errno.EACCES, errno.EPERM):
            return nature
        if isinstance(e, FileNotFoundError) and chemin and os.path.isabs(os.fsdecode(os.fspath(e.filename))):
            partie = os.path.normcase(os.path.dirname(os.getcwd()))
            if not (chemin == partie or chemin.startswith(partie.rstrip("\\/") + os.sep)):
                return nature
    return None


def _regler_joblib() -> None:
    """`n_jobs` par fils dans le fil des cellules : `parallel_config` hors `with` règle le fil courant seulement.

    `import joblib` pose `KMP_INIT_AT_FORK` dans `os.environ` (joblib/__init__.py, réglage d'OpenMP pour `fork`, sans
    objet sous Windows) : retirée aussitôt, pour que l'environnement du noyau reste la liste fermée de R-SEC-21."""
    avant = "KMP_INIT_AT_FORK" in os.environ
    import joblib
    if not avant:
        os.environ.pop("KMP_INIT_AT_FORK", None)
    joblib.parallel_config(backend="threading")


BUREAU: str | None = None
"""« station\\bureau » du fil principal, lu par `installer` avant tout le reste ; annoncé au serveur dans le message
« prêt », qui le compare à celui qu'il a créé pour ce noyau (R-SEC-17, R-SEC-20 c)."""


def bureau_courant() -> str | None:
    """Station de fenêtres et bureau du fil courant (`GetUserObjectInformationW`, nom de l'objet), ou None."""
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.GetProcessWindowStation.restype = ctypes.c_void_p
    user32.GetThreadDesktop.restype = ctypes.c_void_p
    user32.GetThreadDesktop.argtypes = [wt.DWORD]
    user32.GetUserObjectInformationW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, wt.DWORD,
                                                 ctypes.c_void_p]

    def nom(h) -> str | None:
        tampon = ctypes.create_unicode_buffer(256)
        if not h or not user32.GetUserObjectInformationW(h, 2, tampon, ctypes.sizeof(tampon), None):  # UOI_NAME
            return None
        return tampon.value

    station = nom(user32.GetProcessWindowStation())
    bureau = nom(user32.GetThreadDesktop(ctypes.windll.kernel32.GetCurrentThreadId()))
    return f"{station}\\{bureau}" if station and bureau else None


def installer() -> None:
    """Met en place le préambule du noyau confiné (voir la docstring du module), dans le fil principal."""
    global BUREAU
    BUREAU = bureau_courant()
    _lancer_sonde()
    _creer_dossiers()
    _copier_polices()
    _installer_tubes_nommes(os.environ["MISSION_DATA_SDDL_TUBES"])
    os.system = refus_processus
    os.startfile = refus_processus
    sys.addaudithook(_journal)
    _regler_joblib()
