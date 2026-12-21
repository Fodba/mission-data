"""Banc de mesure du prototype T13 (niveau B) : prépare le bac à sable, lance la sonde et
quelques missions dans un noyau confiné, range les mesures dans `<bac>/resultats.json`.

Usage (depuis la racine du worktree, Python du `.venv`) :
    python -m prototypes.niveau_b.mesurer preparer        copies, ._pth, SID, ACE (chronométrées)
    python -m prototypes.niveau_b.mesurer demarrage       démarrages minimaux sous le jeton
    python -m prototypes.niveau_b.mesurer base            interpréteur de base sous le jeton retenu
    python -m prototypes.niveau_b.mesurer variantes       matrice SID restreignants × DACL par défaut
    python -m prototypes.niveau_b.mesurer sonde [--sans-connexion]
    python -m prototypes.niveau_b.mesurer tube            tubes nommés et ThreadPool sous le jeton
    python -m prototypes.niveau_b.mesurer banc <jeu> [--sans-remede] <mission>…
    python -m prototypes.niveau_b.mesurer rouvrir         repose les ACE du worktree (après nettoyer)
    python -m prototypes.niveau_b.mesurer nettoyer        retire les ACE posées dans le worktree

Le bac (`.tmp/codo-2/proto-b/` de la copie principale) contient une copie de l'interpréteur
et une copie de `site-packages` : poser des ACE sur le vrai `.venv/` sortirait de la zone
d'écriture du prototype. Les ACE du worktree (`mission_data/`, `prototypes/`, liste de la
racine) sont retirées par `nettoyer`. Une étape par commande : chacune tient sous la durée
bornée de `outils/lancer.mjs` et ne charge qu'un noyau à la fois (mémoire de la machine).
"""
from __future__ import annotations

import ctypes
import json
import os
import shutil
import socket
import sys
import threading
import time
from pathlib import Path

from prototypes.niveau_b import confinement as C

WT = Path(__file__).resolve().parents[2]                       # racine du worktree
PROJET = WT.parents[2] if WT.parent.name == "worktrees" else WT  # copie principale du projet
BAC = PROJET / ".tmp" / "codo-2" / "proto-b"
PYTHON_BASE = Path(sys.base_prefix)                              # C:\Python310
PYTHON_NOYAU = BAC / "noyau-python" / "python.exe"
SITE = BAC / "site-packages"
ETAT = BAC / "etat.json"
RESULTATS = BAC / "resultats.json"
#: paquets du serveur ou des outils, inutiles au noyau (playwright pèse à lui seul ~150 Mo)
HORS_NOYAU = {"playwright", "pip", "setuptools", "_pytest", "pytest", "uvicorn", "fastapi", "httpx", "httpcore",
              "greenlet", "pkg_resources", "_distutils_hack", "distutils-precedence.pth"}
CODE_INIT_DLL = 0xC0000142  # STATUS_DLL_INIT_FAILED : user32 sans accès au bureau


def plafond_memoire() -> int:
    """min(2 Go, moitié de la mémoire physique) : ADR-0003 n° 8."""
    class MEMORYSTATUSEX(ctypes.Structure):
        _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong)] + [
            (n, ctypes.c_ulonglong) for n in ("total", "dispo", "ptotal", "pdispo", "vtotal", "vdispo", "ext")]
    m = MEMORYSTATUSEX()
    m.dwLength = ctypes.sizeof(m)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return min(2 * 1024**3, m.total // 2)


def environnement(travail: Path) -> dict[str, str]:
    """Environnement en liste fermée du noyau (R-SEC-21) : tout ce qu'une bibliothèque pourrait
    écrire (temporaire, caches, profil) pointe dans le dossier de travail."""
    systeme = os.environ.get("SYSTEMROOT", r"C:\Windows")
    t = str(travail)
    return {
        "SYSTEMROOT": systeme, "WINDIR": systeme, "SYSTEMDRIVE": systeme[:2],
        "PATH": f"{systeme}\\System32;{systeme}",
        "TEMP": t, "TMP": t, "USERPROFILE": t, "HOME": t, "APPDATA": t, "LOCALAPPDATA": t,
        "MPLCONFIGDIR": f"{t}\\.matplotlib", "MPLBACKEND": "Agg", "SCIKIT_LEARN_DATA": f"{t}\\scikit_learn_data",
        "JOBLIB_TEMP_FOLDER": t, "LOKY_MAX_CPU_COUNT": str(os.cpu_count()),
        "NUMBER_OF_PROCESSORS": os.environ.get("NUMBER_OF_PROCESSORS", str(os.cpu_count())),
        "PROCESSOR_ARCHITECTURE": os.environ.get("PROCESSOR_ARCHITECTURE", "AMD64"),
    }


def _enregistrer(cle: str, valeur) -> None:
    res = json.loads(RESULTATS.read_text("utf-8")) if RESULTATS.exists() else {}
    res[cle] = valeur
    RESULTATS.write_text(json.dumps(res, ensure_ascii=False, indent=1), "utf-8")
    print(json.dumps({cle: valeur}, ensure_ascii=False, indent=1)[:6000])


def _etat() -> dict:
    return json.loads(ETAT.read_text("utf-8"))


def _compter(dossier: Path) -> int:
    return sum(len(f) + len(d) for _, d, f in os.walk(dossier))


def _chrono_accorder(chemin: Path, sid: str, droits=C.LECTURE, heritable=True) -> dict:
    t0 = time.perf_counter()
    C.accorder(chemin, sid, droits, heritable)
    return {"chemin": str(chemin), "duree_s": round(time.perf_counter() - t0, 2),
            "entrees": _compter(chemin) if heritable and chemin.is_dir() else 1}


# -- préparation ---------------------------------------------------------------------------
def preparer() -> None:
    """Copies (une fois), `._pth`, SID tirés, ACE chronométrées, parties d'essai."""
    BAC.mkdir(parents=True, exist_ok=True)
    mesures: dict = {}
    if not PYTHON_NOYAU.exists():
        t0 = time.perf_counter()
        cible = PYTHON_NOYAU.parent
        cible.mkdir(parents=True)
        for nom in ("python.exe", "python3.dll", "python310.dll", "vcruntime140.dll", "vcruntime140_1.dll"):
            if (PYTHON_BASE / nom).exists():
                shutil.copy2(PYTHON_BASE / nom, cible / nom)
        shutil.copytree(PYTHON_BASE / "DLLs", cible / "DLLs")
        shutil.copytree(PYTHON_BASE / "Lib", cible / "Lib", ignore=lambda d, noms: [
            n for n in noms if Path(d) == PYTHON_BASE / "Lib" and n in {"site-packages", "test", "idlelib",
                                                                      "tkinter", "turtledemo", "ensurepip"}])
        mesures["copie_interpreteur_s"] = round(time.perf_counter() - t0, 1)
    if not SITE.exists():
        t0 = time.perf_counter()
        source = Path(sys.prefix) / "Lib" / "site-packages"
        shutil.copytree(source, SITE, ignore=lambda d, noms: [
            n for n in noms if Path(d) == source and (n in HORS_NOYAU or n.split("-")[0] in HORS_NOYAU)])
        mesures["copie_site_packages_s"] = round(time.perf_counter() - t0, 1)
    # ._pth : mode isolé (ni registre, ni variables PYTHON*), chemins d'import fixés, pas de `site`
    (PYTHON_NOYAU.parent / "python310._pth").write_text("\n".join(["Lib", "DLLs", str(SITE), str(WT)]) + "\n", "ascii")

    etat = {"commun": C.sid_aleatoire(), "noyau": C.sid_aleatoire(), "utilisateur": C.sid_utilisateur(),
            "connexion": C.sid_connexion()}
    ETAT.write_text(json.dumps(etat, indent=1), "utf-8")
    mesures["ace"] = [
        _chrono_accorder(PYTHON_NOYAU.parent, etat["commun"]),
        _chrono_accorder(SITE, etat["commun"]),
        _chrono_accorder(WT / "mission_data", etat["commun"]),
        _chrono_accorder(WT / "prototypes", etat["commun"]),
        _chrono_accorder(WT, etat["commun"], C.LISTE, heritable=False),
    ]
    # parties d'essai : celle du noyau et une voisine (qui ne doit pas être lisible)
    for nom in ("partie-sonde", "partie-voisine"):
        partie = BAC / nom
        if partie.exists():
            shutil.rmtree(partie)
        (partie / "travail").mkdir(parents=True)
        (partie / "fichiers").mkdir()
        shutil.copy2(WT / "tests" / "jeux" / "titanic.csv", partie / "dossier_client.csv")
        shutil.copy2(WT / "tests" / "jeux" / "vins.csv", partie / "fichiers" / "exemple.csv")
    t0 = time.perf_counter()
    preparer_partie(BAC / "partie-sonde", etat["noyau"])
    mesures["ace_partie_s"] = round(time.perf_counter() - t0, 3)
    _enregistrer("preparer", mesures)


def preparer_partie(partie: Path, sid_noyau: str) -> None:
    """Droits d'une partie pour son noyau : lire sa source et `fichiers/`, modifier `travail/`
    (avec l'étiquette faible héritée). Rien sur la partie elle-même ni sur ses voisines."""
    (partie / "fichiers").mkdir(exist_ok=True)
    C.accorder(partie / "dossier_client.csv", sid_noyau, C.LECTURE, heritable=False)
    C.accorder(partie / "fichiers", sid_noyau, C.LECTURE)
    C.accorder(partie / "travail", sid_noyau, C.MODIFICATION)
    C.etiqueter_faible(partie / "travail")


#: SID restreignant ajouté par défaut, fixé par la matrice `variantes` : sans « Tous », Windows
#: refuse l'initialisation du processus (0xC0000022, objets du noyau ouverts à Tous seulement)
SUPPLEMENTAIRES: list[str] = ["S-1-1-0"]


def _jeton(etat: dict, connexion: bool = True, dacl: bool = True, supplementaires: list[str] | None = None,
           restreint: bool = True):
    """Jeton du noyau : Users, SID commun, SID du noyau, SID de connexion (sans lui, user32 ne
    s'initialise pas et `import ctypes` casse), SID supplémentaires ;
    `dacl` : DACL par défaut ouverte au SID du noyau (sans elle, le processus ne peut pas ouvrir
    ses propres objets : Python meurt faute d'aléa) ; `restreint=False` : témoin sans SID restreignant."""
    sids = [C.SID_USERS, etat["commun"], etat["noyau"]] + ([etat["connexion"]] if connexion else [])
    sids += SUPPLEMENTAIRES if supplementaires is None else supplementaires
    sddl = f"D:(A;;GA;;;SY)(A;;GA;;;{etat['utilisateur']})(A;;GA;;;{etat['noyau']})" if dacl else None
    return C.jeton_restreint(sids if restreint else [], integrite_faible=True, dacl_par_defaut=sddl)


def executer_confine(executable: Path, arguments: list[str], travail: Path, entree: bytes = b"",
                     delai: float = 300, connexion: bool = True, dacl: bool = True,
                     supplementaires: list[str] | None = None, restreint: bool = True) -> dict:
    """Lance un processus confiné, lui envoie `entree`, attend sa fin ; renvoie code, sorties, preuve."""
    etat = _etat()
    jeton = _jeton(etat, connexion, dacl, supplementaires, restreint)
    job = C.creer_job(plafond_memoire())
    t0 = time.perf_counter()
    try:
        proc = C.lancer(str(executable), arguments, jeton, job, str(travail), environnement(travail))
    finally:
        C._CloseHandle(jeton)
    sorties: dict = {}
    fils = [threading.Thread(target=lambda n, f: sorties.__setitem__(n, f.read()), args=(n, f), daemon=True)
            for n, f in (("stdout", proc.stdout), ("stderr", proc.stderr))]
    for f in fils:
        f.start()
    try:
        preuve = C.preuve(proc)
    except OSError as exc:  # le processus a pu mourir avant la lecture
        preuve = {"erreur": str(exc)}
    try:
        proc.stdin.write(entree)
        proc.stdin.close()
    except OSError:
        pass
    try:
        code = proc.wait(delai)
    except Exception:
        proc.kill()
        code = "délai dépassé"
    for f in fils:
        f.join(10)
    pic = C.pic_memoire(job)
    proc.fermer()
    return {"code": code if not isinstance(code, int) else hex(code) if code > 255 else code,
            "duree_s": round(time.perf_counter() - t0, 2), "pic_memoire_mo": pic // 2**20, "preuve": preuve,
            "stdout": sorties.get("stdout", b"").decode("utf-8", "replace"),  # entière : la sonde y écrit son JSON
            "stderr": sorties.get("stderr", b"").decode("utf-8", "replace")[-3000:]}


# -- mesures ------------------------------------------------------------------------------
def demarrage() -> None:
    """Démarrages minimaux : interpréteur de base sans copie, copie sans liste de la racine, copie."""
    etat = _etat()
    travail = BAC / "partie-sonde" / "travail"
    code = "import sys; print(sys.version.split()[0])"
    res = {"interpreteur_de_base": executer_confine(PYTHON_BASE / "python.exe", ["-I", "-c", code], travail)}
    C.retirer(WT, etat["commun"])
    try:
        res["copie_sans_liste_racine"] = executer_confine(
            PYTHON_NOYAU, ["-X", "utf8", "-B", "-c", "import mission_data; print('ok')"], travail)
    finally:
        C.accorder(WT, etat["commun"], C.LISTE, heritable=False)
    res["copie_avec_liste_racine"] = executer_confine(
        PYTHON_NOYAU, ["-X", "utf8", "-B", "-c", "import mission_data; print('ok')"], travail)
    _enregistrer("demarrage", res)


def interpreteur_base() -> None:
    """L'interpréteur de base (`sys.base_prefix`, sans ACE du jeu) démarre-t-il sous le jeton retenu ?
    Oui : T12 peut se passer de la copie de l'interpréteur et n'ouvrir que `.venv/`."""
    r = executer_confine(PYTHON_BASE / "python.exe", ["-I", "-X", "utf8", "-c",
                         "import sys, ctypes, json, sqlite3, ssl; print(sys.prefix)"],
                         BAC / "partie-sonde" / "travail", delai=60)
    _enregistrer("interpreteur de base", {k: r[k] for k in ("code", "stdout", "stderr", "duree_s")})


def variantes() -> None:
    """Matrice de démarrage minimal de la copie de l'interpréteur : quel jeu de SID restreignants
    et quelle DACL par défaut laissent l'initialisation de Windows aboutir ?"""
    travail = BAC / "partie-sonde" / "travail"
    tous, restreint = "S-1-1-0", "S-1-5-12"
    matrice = {
        "témoin : intégrité faible sans SID restreignant": dict(restreint=False),
        "base (Users, commun, noyau)": dict(),
        "base + DACL": dict(dacl=True),
        "base + connexion + DACL": dict(connexion=True, dacl=True),
        "base + RESTREINT + DACL": dict(dacl=True, supplementaires=[restreint]),
        "base + Tous + DACL": dict(dacl=True, supplementaires=[tous]),
        "base + Tous + RESTREINT + DACL": dict(dacl=True, supplementaires=[tous, restreint]),
        "base + Tous + RESTREINT": dict(supplementaires=[tous, restreint]),
        "base + Tous + RESTREINT + connexion + DACL": dict(connexion=True, dacl=True, supplementaires=[tous, restreint]),
    }
    res = {}
    for nom, options in matrice.items():
        r = executer_confine(PYTHON_NOYAU, ["-X", "utf8", "-B", "-c", "print('ok')"], travail, delai=60,
                             supplementaires=options.pop("supplementaires", []), dacl=options.pop("dacl", False),
                             connexion=options.pop("connexion", False), **options)
        res[nom] = {"code": r["code"], "stdout": r["stdout"].strip(), "stderr": r["stderr"][-400:]}
    _enregistrer("variantes", res)


def sonde(connexion: bool = True, dacl: bool = True) -> None:
    """Lance la sonde dans le jeton restreint ; un serveur TCP local mesure la connexion sortante."""
    partie = BAC / "partie-sonde"
    travail = partie / "travail"
    profil = Path(os.environ.get("USERPROFILE", Path.home()))
    ecoute = socket.socket()
    ecoute.bind(("127.0.0.1", 0))
    ecoute.listen(1)
    ecoute.settimeout(120)
    recu: list = []
    threading.Thread(target=lambda: recu.append(ecoute.accept()[0].recv(16)), daemon=True).start()
    reglages = {
        "travail": str(travail), "source": str(partie / "dossier_client.csv"), "fichiers": str(partie / "fichiers"),
        "port": ecoute.getsockname()[1], "pid_serveur": os.getpid(), "plafond_memoire": plafond_memoire(),
        "sid_connexion": _etat()["connexion"],
        "lectures": {
            "fichiers/exemple.csv": str(partie / "fichiers" / "exemple.csv"),
            "mission_data/ (worktree)": str(WT / "mission_data"),
            "racine du worktree (liste)": str(WT),
            "README.md du worktree": str(WT / "README.md"),
            "partie voisine : dossier_client.csv": str(BAC / "partie-voisine" / "dossier_client.csv"),
            "partie voisine (liste)": str(BAC / "partie-voisine"),
            "racine du projet principal (liste)": str(PROJET),
            ".venv du projet (liste)": str(PROJET / ".venv"),
            "dossier personnel (liste)": str(profil),
            "Documents (liste)": str(profil / "Documents"),
            "Bureau (liste)": str(profil / "Desktop"),
            "AppData Local (liste)": str(profil / "AppData" / "Local"),
            # fichier ordinaire du dossier personnel, lisible par le compte, sans ACE du jeu
            "fichier du dossier personnel (CLAUDE.md du projet principal)": str(PROJET / "CLAUDE.md"),
            "C:\\Users (liste)": str(profil.parent),
            "C:\\Users\\Public (liste)": str(profil.parent / "Public"),
            "C:\\ (liste)": "C:\\",
            "C:\\ProgramData (liste)": "C:\\ProgramData",
            "C:\\Program Files (liste)": "C:\\Program Files",
            "C:\\Windows\\win.ini": os.path.join(os.environ.get("SYSTEMROOT", r"C:\Windows"), "win.ini"),
            "interpréteur de base python.exe": str(PYTHON_BASE / "python.exe"),
            "interpréteur de base Lib/os.py": str(PYTHON_BASE / "Lib" / "os.py"),
        },
        "dossiers_ajout": {
            "travail/": str(travail), "fichiers/": str(partie / "fichiers"), "partie/": str(partie),
            "racine du worktree": str(WT), "mission_data/": str(WT / "mission_data"), "site-packages copié": str(SITE),
            "dossier personnel": str(profil), "Documents": str(profil / "Documents"),
            "Temp du compte": str(profil / "AppData" / "Local" / "Temp"),
            "C:\\Users\\Public": str(profil.parent / "Public"), "C:\\ProgramData": "C:\\ProgramData",
        },
    }
    res = executer_confine(PYTHON_NOYAU, ["-X", "utf8", "-u", "-B", str(WT / "prototypes" / "niveau_b" / "sonde.py")],
                           travail, (json.dumps(reglages) + "\n").encode("utf-8"), connexion=connexion, dacl=dacl)
    ecoute.close()
    res["octets_recus_par_le_serveur_local"] = recu[0].decode("ascii", "replace") if recu else None
    try:
        res["sonde"] = json.loads(res["stdout"].strip().splitlines()[-1])
        del res["stdout"]
    except (ValueError, IndexError):
        pass  # sortie gardée telle quelle dans les résultats
    _enregistrer("sonde" + ("" if connexion else " sans connexion") + ("" if dacl else " sans DACL"), res)


def tube() -> None:
    """Lance `sonde_tube` sous plusieurs jetons : DACL d'un tube nommé créé par le noyau, remède
    pour `ThreadPool`. Le témoin (intégrité faible sans SID restreignant) sépare les deux causes."""
    etat = _etat()
    travail = BAC / "partie-sonde" / "travail"
    script = str(WT / "prototypes" / "niveau_b" / "sonde_tube.py")
    matrice = {
        "témoin sans SID restreignant": (dict(restreint=False), etat["noyau"]),
        "jeton retenu": (dict(), etat["noyau"]),
        "jeton retenu + RESTREINT, tube ouvert à RESTREINT": (dict(supplementaires=["S-1-1-0", "S-1-5-12"]),
                                                              etat["noyau"] + ",S-1-5-12"),
        "jeton retenu, tube ouvert à Tous": (dict(), "WD"),
        "jeton retenu, tube ouvert au SID de connexion": (dict(), etat["connexion"]),
        "jeton retenu, tube ouvert à Users": (dict(), "BU"),
        "jeton retenu, tube ouvert au SID commun": (dict(), etat["commun"]),
    }
    res = {}
    for nom, (options, sids) in matrice.items():
        r = executer_confine(PYTHON_NOYAU, ["-X", "utf8", "-B", script, sids], travail, delai=60, **options)
        res[nom] = json.loads(r["stdout"]) if r["stdout"].strip() else {"code": r["code"], "stderr": r["stderr"]}
    _enregistrer("tube", res)


def banc(jeu: str, ids: list[str], remede: bool = True) -> None:
    """Joue quelques missions de `tests.banc` dans un noyau confiné (solution et réponse fausse) ;
    `remede=False` : témoin lancé directement sur `noyau_worker`, sans le remède des tubes nommés."""
    from mission_data import noyau as N
    from mission_data import session
    from tests import banc as B

    etat = _etat()

    class NoyauConfine(N.Noyau):
        """`Noyau` dont le processus est lancé par `confinement.lancer` au lieu de `subprocess.Popen`."""
        preuves: list = []
        erreurs: list = []

        def demarrer(self) -> None:
            """Comme `Noyau.demarrer`, mais sous le jeton restreint, dans un job, droits de partie posés."""
            with self._verrou:
                self.arreter()
                travail = self.dossier_travail
                travail.mkdir(parents=True, exist_ok=True)
                preparer_partie(travail.parent, etat["noyau"])
                jeton = _jeton(etat)
                try:
                    env = environnement(travail) | {"MISSION_DATA_SID_CONNEXION": etat["connexion"]}
                    self._proc = C.lancer(str(PYTHON_NOYAU), ["-X", "utf8", "-u", "-B", "-m",
                                                              "prototypes.niveau_b.lanceur_noyau" if remede
                                                              else "mission_data.noyau_worker"],
                                          jeton, C.creer_job(plafond_memoire()), str(travail), env)
                finally:
                    C._CloseHandle(jeton)
                NoyauConfine.preuves.append(C.preuve(self._proc))
                self._reponses = N.queue.Queue()
                proc = self._proc
                threading.Thread(target=self._lire, args=(proc, self._reponses), daemon=True).start()
                threading.Thread(target=self._vider_erreurs, args=(proc,), daemon=True).start()
                pret = self._attendre(120)
                if not pret.get("pret"):
                    raise N.ErreurNoyau("le noyau Python n'a pas démarré")
                if self.preambule:
                    res = self.executer(self.preambule, delai=180)
                    if not res["ok"]:
                        raise N.ErreurNoyau(f"préambule en échec : {res['erreur']}")

        def arreter(self) -> None:
            """Relève le pic de mémoire du job puis arrête le noyau."""
            with self._verrou:
                if self._proc is not None:
                    NoyauConfine.pic = C.pic_memoire(self._proc.job) // 2**20
                    self._proc.kill()
                    self._proc.wait(5)
                    self._proc.fermer()
                self._proc = None

        @staticmethod
        def _vider_erreurs(proc) -> None:
            for ligne in proc.stderr:  # gardé pour le rapport : avertissements des bibliothèques sous le jeton
                NoyauConfine.erreurs.append(ligne.decode("utf-8", "replace").rstrip())

    session.Noyau = NoyauConfine
    dossier = BAC / f"partie-banc-{jeu}"
    if dossier.exists():
        shutil.rmtree(dossier)
    t0 = time.perf_counter()
    echecs = B.banc(jeu, ids, dossier)
    _enregistrer(f"banc {jeu}" + ("" if remede else " sans remède"), {"missions": ids, "echecs": echecs, "duree_s": round(time.perf_counter() - t0, 1),
                                 "preuves": NoyauConfine.preuves, "pic_memoire_mo": getattr(NoyauConfine, "pic", None),
                                 "stderr_noyau": NoyauConfine.erreurs[-40:]})


def rouvrir() -> None:
    """Repose les ACE du worktree retirées par `nettoyer` (mêmes SID), pour une mesure de plus."""
    etat = _etat()
    _enregistrer("rouvrir", [_chrono_accorder(WT / "mission_data", etat["commun"]),
                             _chrono_accorder(WT / "prototypes", etat["commun"]),
                             _chrono_accorder(WT, etat["commun"], C.LISTE, heritable=False)])


def nettoyer() -> None:
    """Retire les ACE du SID commun posées dans le worktree (chronométré : retrait d'une partie)."""
    etat = _etat()
    mesures = []
    for chemin in (WT / "mission_data", WT / "prototypes", WT):
        t0 = time.perf_counter()
        C.retirer(chemin, etat["commun"])
        mesures.append({"chemin": str(chemin), "duree_s": round(time.perf_counter() - t0, 2)})
    _enregistrer("nettoyer", mesures)


if __name__ == "__main__":
    commande, *reste = sys.argv[1:]
    if commande == "preparer":
        preparer()
    elif commande == "demarrage":
        demarrage()
    elif commande == "base":
        interpreteur_base()
    elif commande == "variantes":
        variantes()
    elif commande == "sonde":
        sonde("--sans-connexion" not in reste)
    elif commande == "tube":
        tube()
    elif commande == "banc":
        banc(reste[0], [r for r in reste[1:] if r != "--sans-remede"], "--sans-remede" not in reste)
    elif commande == "rouvrir":
        rouvrir()
    elif commande == "nettoyer":
        nettoyer()
    else:
        sys.exit(__doc__)
