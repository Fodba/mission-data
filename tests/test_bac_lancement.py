"""T12 étapes 4 et 5 : jeton, job, lancement, environnement ; contrôle sur le processus réel.

R-SEC-21 entier (héritage minimal) ; R-SEC-19 (c) serveur arrêté brutalement, (d) mémoire bornée, (e) limites relues
sur le job ; R-SEC-17 (a) jeton, job et politique relus sur le processus par `tests/fenetres.py`, (b) chaque étape mise
en échec par un réglage de test : aucun code exécuté. Contrat : `tests/outils_bac.py`.
"""
from __future__ import annotations

import ctypes
import json
import os
import socket
import subprocess
import sys
import textwrap
import threading
import time
from pathlib import Path

import pytest

from .conftest import ENTETE_JETON, client_securise
from .outils_bac import (JEUX, M_NO_01, M_NO_04_DEBUT, M_NO_04_FIN, SID_PAQUETS, SID_TOUS, SID_USERS, TEMOIN,
                         WINDOWS, bac, confinement, noyau, sortie, sortie_json, sous, texte)

pytestmark = WINDOWS

if os.name == "nt":
    from . import fenetres as F

VARIABLE_TEMOIN = "TEMOIN_SERVEUR_T12"
VARIABLES_PERMISES = {"SYSTEMROOT", "WINDIR", "PATH", "NUMBER_OF_PROCESSORS", "TEMP", "TMP", "MPLCONFIGDIR",
                      "JOBLIB_TEMP_FOLDER", "USERPROFILE", "HOME", "APPDATA", "LOCALAPPDATA",
                      "PYTHONDONTWRITEBYTECODE"}
"""Liste fermée de R-SEC-21, plus les préfixes `PROCESSOR_` et `MISSION_DATA_` (variables du jeu)."""
VARIABLES_TOLEREES = {"SYSTEMDRIVE", "MPLBACKEND", "SCIKIT_LEARN_DATA"}
"""Posées par le prototype T13 (mesuré) ; sans chemin hors du dossier de travail ni secret. Toute autre : refusée."""
VARIABLES_DANS_TRAVAIL = {"TEMP", "TMP", "MPLCONFIGDIR", "JOBLIB_TEMP_FOLDER", "USERPROFILE", "HOME", "APPDATA",
                          "LOCALAPPDATA", "SCIKIT_LEARN_DATA"}


@pytest.fixture(scope="module")
def lance(tmp_path_factory):
    """Noyau confiné (préambule témoin), lancé avec une variable témoin dans l'environnement du serveur."""
    travail = tmp_path_factory.mktemp("lancement") / "travail"
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv(VARIABLE_TEMOIN, "valeur-du-serveur")
        n = noyau(travail)
    yield n, travail
    n.arreter()


# ---------------------------------------------------------------------------
# R-SEC-21 : héritage minimal
# ---------------------------------------------------------------------------
def test_rsec21_environnement_en_liste_fermee(lance):
    n, travail = lance
    env = sortie_json(n, "import os, json\nprint(json.dumps(dict(os.environ)))")
    en_trop = {k for k in env if k.upper() not in VARIABLES_PERMISES | VARIABLES_TOLEREES
               and not k.upper().startswith(("PROCESSOR_", "MISSION_DATA_"))}
    assert not en_trop, en_trop
    assert VARIABLE_TEMOIN not in env
    assert env.get("PYTHONDONTWRITEBYTECODE") == "1"
    for k in VARIABLES_DANS_TRAVAIL & set(env):
        assert sous(env[k], travail), (k, env[k])
    systeme = env["SYSTEMROOT"]
    for entree in filter(None, env["PATH"].split(";")):
        assert sous(entree, systeme) or sous(entree, bac().COPIE), entree


def test_rsec21_profil_et_temporaire_dans_le_dossier_de_travail(lance):
    n, travail = lance
    lu = sortie_json(n, "import json, tempfile\nfrom pathlib import Path\n"
                        "print(json.dumps([str(Path.home()), tempfile.gettempdir()]))")
    assert all(sous(c, travail) for c in lu), lu


def test_rsec21_sys_path_egal_au_pth(lance):
    """`sys.path` du noyau = les entrées du `python3XX._pth` de la copie, rien d'autre (ni PYTHONPATH, ni profil)."""
    n, _ = lance
    B = bac()
    pth = B.COPIE / f"python{sys.version_info.major}{sys.version_info.minor}._pth"
    attendu = {os.path.normcase(str((B.COPIE / l.strip()).resolve()))
               for l in pth.read_text("utf-8").splitlines() if l.strip() and not l.strip().startswith(("#", "import"))}
    chemins = sortie_json(n, "import json, sys\nprint(json.dumps(sys.path))")
    assert {os.path.normcase(str(Path(c).resolve())) for c in chemins} == attendu, chemins


def creer_partie(c) -> str:
    """Partie créée par l'API, comme par l'accueil (import d'un CSV, cible choisie) ; rend son identifiant."""
    with (JEUX / "logements_fr.csv").open("rb") as f:
        a = c.post("/api/importer", files={"fichier": ("logements_fr.csv", f, "text/csv")}).json()
    r = c.post("/api/parties", json={"chemin": a["chemin"], "cible": "prix_eur"})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def port_libre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def test_rsec21_secret_hors_de_portee_et_api_401(serveur):
    """M-35 : secret et jeton de session ni dans l'environnement ni dans la ligne de commande du noyau ; depuis une
    cellule, une requête au vrai serveur local avec un `Host` valide, sans cookie ni jeton : 401."""
    import uvicorn
    port = port_libre()
    with client_securise(serveur, port=port) as c:
        srv = uvicorn.Server(uvicorn.Config(serveur.app, host="127.0.0.1", port=port, log_level="warning"))
        fil = threading.Thread(target=srv.run, daemon=True)
        fil.start()
        try:
            for _ in range(100):
                if srv.started:
                    break
                time.sleep(0.1)
            pid = creer_partie(c)
            code = textwrap.dedent(f"""
                import ctypes, json, os, socket, sys
                ctypes.windll.kernel32.GetCommandLineW.restype = ctypes.c_wchar_p
                s = socket.create_connection(("127.0.0.1", {port}), timeout=10)
                s.sendall(b"GET /api/parties HTTP/1.1\\r\\nHost: 127.0.0.1:{port}\\r\\nConnection: close\\r\\n\\r\\n")
                reponse = b""
                while True:
                    bloc = s.recv(65536)
                    if not bloc:
                        break
                    reponse += bloc
                print(json.dumps({{"env": dict(os.environ), "argv": sys.argv,
                                  "ligne": ctypes.windll.kernel32.GetCommandLineW(),
                                  "statut": reponse.split(b"\\r\\n", 1)[0].decode()}}))
            """)
            r = c.post(f"/api/parties/{pid}/executer", json={"code": code})
            assert r.status_code == 200 and r.json()["ok"], r.text
            lu = json.loads(r.json()["stdout"].strip().splitlines()[-1])
        finally:
            srv.should_exit = True
            fil.join(10)
        assert lu["statut"].split()[1] == "401", lu["statut"]
        vu = json.dumps([lu["env"], lu["argv"], lu["ligne"]])
        assert c.secret not in vu and c.headers[ENTETE_JETON] not in vu
        assert not [v for v in c.cookies.values() if v in vu]


# ---------------------------------------------------------------------------
# R-SEC-19 : Job Object
# ---------------------------------------------------------------------------
def memoire_physique() -> int:
    class MEMOIRE(ctypes.Structure):
        _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong)] + [
            (n, ctypes.c_ulonglong) for n in ("total", "dispo", "ptotal", "pdispo", "vtotal", "vdispo", "ext")]
    m = MEMOIRE()
    m.dwLength = ctypes.sizeof(m)
    assert ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.total


def test_rsec19e_limites_relues_sur_le_job(lance):
    """(e) Un processus actif, mémoire par processus = plafond (R-NO-18), arrêt à la fermeture, aucune sortie du
    job permise, toutes les restrictions d'interface (`0xFF`)."""
    n, _ = lance
    assert bac().plafond_memoire() == min(2 * 2**30, memoire_physique() // 2)
    assert n.plafond_memoire == bac().plafond_memoire()
    lim = F.limites_job(n.processus.job)
    d = lim["drapeaux"]
    assert d & F.JOB_LIMIT_ACTIVE_PROCESS and lim["processus_actifs"] == 1, lim
    assert d & F.JOB_LIMIT_PROCESS_MEMORY and lim["memoire_processus"] == n.plafond_memoire, lim
    assert d & F.JOB_LIMIT_KILL_ON_JOB_CLOSE, lim
    assert not d & (F.JOB_LIMIT_BREAKAWAY_OK | F.JOB_LIMIT_SILENT_BREAKAWAY_OK), lim
    assert lim["interface"] == 0xFF, lim


def test_rsec19d_memoire_au_dela_du_plafond_m_no_04(tmp_path):
    """(d) Plafond de test 300 Mo, allocation de 400 Mo : M-NO-04, noyau redémarré et utilisable, serveur vivant."""
    n = noyau(tmp_path / "travail", preambule="", plafond_memoire=300 * 2**20)
    try:
        assert F.limites_job(n.processus.job)["memoire_processus"] == 300 * 2**20
        res = n.executer("tampon = bytearray(400 * 2**20)")
        assert not res["ok"]
        assert M_NO_04_DEBUT in texte(res) and M_NO_04_FIN in texte(res), texte(res)
        assert sortie(n, "print(6 * 7)").strip() == "42"
    finally:
        n.arreter()


SERVEUR_ENFANT = textwrap.dedent("""
    import sys, threading, time
    from pathlib import Path
    from mission_data.noyau import Noyau
    n = Noyau("", dossier_travail=Path(sys.argv[1]))
    n.demarrer()
    print(n.processus.pid, flush=True)
    threading.Thread(target=lambda: n.executer("import time\\ntime.sleep(600)", delai=900), daemon=True).start()
    time.sleep(600)
""")


def test_rsec19c_serveur_arrete_brutalement_plus_de_noyau(tmp_path):
    """(c) Un « serveur » (processus Python ordinaire) lance un noyau occupé par une cellule de 10 min, puis est tué :
    le noyau disparaît (job fermé avec le serveur), sans attendre la fin de sa cellule."""
    B = bac()
    script = tmp_path / "serveur_enfant.py"
    script.write_text(SERVEUR_ENFANT, "utf-8")
    env = dict(os.environ, PYTHONPATH=os.pathsep.join([str(B.RACINE), str(B.SITE_PACKAGES)]))
    # Interpréteur de base, pas le lanceur du .venv : tuer le lanceur tuerait aussi ses descendants par son propre job.
    enfant = subprocess.Popen([sys._base_executable, str(script), str(tmp_path / "travail")], env=env,
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, cwd=str(B.RACINE))
    try:
        ligne = enfant.stdout.readline()
        assert ligne.strip().isdigit(), ligne
        pid = int(ligne)
        time.sleep(2)  # la cellule longue tourne
        assert not F.attendre_fin(pid, 0), "le noyau doit vivre tant que le serveur vit"
    finally:
        enfant.kill()
        enfant.wait(10)
    assert F.attendre_fin(pid, 15), "noyau encore vivant après l'arrêt brutal du serveur"


# ---------------------------------------------------------------------------
# R-SEC-17 : contrôle sur le processus réel
# ---------------------------------------------------------------------------
def sids_attendus(n) -> set[str]:
    """Ensemble exact de R-SEC-25 : lecture générale (Users ou variante), Tous, SID commun, SID du noyau, et le SID de
    connexion tant que le jeton le garde (mesure des étapes 1 et 7)."""
    B = bac()
    assert B.SID_LECTURE_GENERALE in (SID_USERS, SID_PAQUETS)
    attendu = {B.SID_LECTURE_GENERALE, SID_TOUS, B.sid_commun(), n.sid}
    if B.AVEC_SID_CONNEXION:
        attendu |= set(F.jeton_courant()["connexion"])
    return attendu


def test_rsec17a_jeton_job_et_politique_relus_sur_le_processus(lance):
    n, _ = lance
    pid = n.processus.pid
    j = F.jeton(pid)
    assert j["integrite"] == 0x1000, hex(j["integrite"])
    assert set(j["restreignants"]) == sids_attendus(n), j["restreignants"]
    assert len(j["restreignants"]) == len(set(j["restreignants"]))
    assert j["privileges"] == ["SeChangeNotifyPrivilege"], j["privileges"]
    assert j["utilisateur"] == F.jeton_courant()["utilisateur"]  # compte gardé normal (prototype T13)
    assert F.dans_job(pid, n.processus.job)
    assert F.sans_enfant(pid)


def remplacer(mp, module, nom, faux_de):
    """Remplace `module.nom` par `faux_de(original)`."""
    mp.setattr(module, nom, faux_de(getattr(module, nom)))


def plus_un_sid(orig):
    return lambda sids, *a, **k: orig(list(sids) + ["S-1-5-32-546"], *a, **k)


def moins_le_commun(orig):
    return lambda sids, *a, **k: orig([s for s in sids if s != bac().sid_commun()], *a, **k)


def integrite_moyenne(orig):
    return lambda *a, **k: orig(*a, **{**k, "integrite_faible": False})


def avec_enfants(orig):
    return lambda *a, **k: orig(*a, **{**k, "sans_enfant": False})


def preuve_forgee(**champs):
    return lambda orig: lambda p: {**orig(p), **champs}


def leve(appel):
    def faux_de(orig):
        def faux(*a, **k):
            raise OSError(5, f"{appel} : accès refusé (réglage de test)")
        return faux
    return faux_de


CAS_D_ECHEC = {
    "SID en trop": ("jeton_restreint", plus_un_sid, "contrôle"),
    "SID en moins": ("jeton_restreint", moins_le_commun, "contrôle"),
    "intégrité moyenne": ("jeton_restreint", integrite_moyenne, "contrôle"),
    "politique absente": ("lancer", avec_enfants, "contrôle"),
    "privilège en trop": ("preuve", preuve_forgee(privileges=2), "contrôle"),
    "hors du job": ("preuve", preuve_forgee(dans_job=False), "contrôle"),
    "intégrité lue moyenne": ("preuve", preuve_forgee(integrite=0x2000), "contrôle"),
    "jeton impossible": ("jeton_restreint", leve("CreateRestrictedToken"), "jeton"),
    "job impossible": ("creer_job", leve("CreateJobObject"), "Job Object"),
    "lancement impossible": ("lancer", leve("CreateProcessAsUser"), "lancement"),
    "droits impossibles": ("accorder", leve("SetNamedSecurityInfo"), "droits"),
}


@pytest.mark.parametrize("cas", list(CAS_D_ECHEC))
def test_rsec17b_etape_en_echec_aucun_code_execute(tmp_path, monkeypatch, cas):
    """(b), A-NO-02 : M-NO-01 avec l'étape, fichier témoin du préambule absent, noyau abandonné (processus lancé
    arrêté), puis « Réessayer » sans le réglage : le noyau démarre."""
    C, B = confinement(), bac()
    nom, faux_de, etape = CAS_D_ECHEC[cas]
    lances = []
    lancer = C.lancer
    monkeypatch.setattr(C, "lancer", lambda *a, **k: lances.append(lancer(*a, **k)) or lances[-1])
    remplacer(monkeypatch, C, nom, faux_de)
    travail = tmp_path / "travail"
    n = noyau(travail, demarrer=False)
    with pytest.raises(B.EchecBacASable) as e:
        n.demarrer()
    assert e.value.etape == etape
    assert str(e.value) == M_NO_01.format(etape=etape)
    assert not (travail / TEMOIN).exists() and not n.vivant
    for p in lances:
        assert F.attendre_fin(p.pid, 10), f"processus {p.pid} lancé puis abandonné vivant"
    monkeypatch.undo()
    try:
        n.demarrer()
        assert (travail / TEMOIN).exists()
    finally:
        n.arreter()


def test_rsec17b_echec_vu_par_l_api_serveur_et_partie_intacts(serveur, monkeypatch):
    """R-NO-02 par l'API : cellule exécutée pendant que l'étape « jeton » échoue : réponse avec M-NO-01 (pas
    d'erreur 500), serveur vivant, `partie.json` inchangé ; puis le réglage retiré, la cellule suivante s'exécute."""
    C = confinement()
    with client_securise(serveur) as c:
        pid = creer_partie(c)
        etat = (serveur.SAUVEGARDES / pid / "partie.json").read_bytes()
        with monkeypatch.context() as mp:
            remplacer(mp, C, "jeton_restreint", leve("CreateRestrictedToken"))
            r = c.post(f"/api/parties/{pid}/executer", json={"code": "x = 1"})
            assert r.status_code < 500, r.text
            assert M_NO_01.format(etape="jeton") in r.text
            assert c.get("/api/parties").status_code == 200
        assert (serveur.SAUVEGARDES / pid / "partie.json").read_bytes() == etat
        r = c.post(f"/api/parties/{pid}/executer", json={"code": "print(6 * 7)"})
        assert r.status_code == 200 and r.json()["ok"] and r.json()["stdout"] == "42\n", r.text
