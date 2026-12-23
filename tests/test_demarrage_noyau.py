"""T23 : démarrage du noyau confiné avancé (préparation de l'installation au lancement, préchauffage par partie).

Mesures de départ (journal de Codo-1, 2026-12-22) : la 1re mission d'un serveur attend tout le démarrage du noyau ;
95 % de cette attente sont les imports du noyau (numpy, pandas, matplotlib), le confinement n'en prend que ≈ 0,15 s.
Ce coût ne se réduit pas sans toucher l'environnement du joueur : le jeu le paie plus tôt, pendant que le joueur lit.

Contrat fixé par ces tests :
- `serveur.preparer_lancement()` (appelé par `python -m mission_data`) rend la main aussitôt ; en arrière-plan, il
  prépare l'installation du bac à sable (`bac_a_sable.preparer_installation` : copie de l'interpréteur, cache des
  polices, droits du SID commun) et active le préchauffage des noyaux (`serveur.PRECHAUFFAGE_NOYAU`).
- Préchauffage actif : la création d'une partie (`POST /api/parties`) et la lecture de sa carte
  (`GET /api/parties/{pid}`) démarrent son noyau en arrière-plan, une fois par partie ; la route d'état reste sans
  effet (R-NO-14) ; l'état passe par « preparation » ; une partie supprimée pendant que son préchauffage attend ne
  démarre aucun noyau.
- `preparer_installation` est sous verrou : deux démarrages simultanés ne copient jamais l'interpréteur ensemble.
- Budget : préchauffage fini, la 1re mission d'une partie s'ouvre en moins de `BUDGET_A_CHAUD` secondes.
"""
from __future__ import annotations

import threading
import time
import types

import pytest

from .conftest import client_securise
from .outils_bac import JEUX, WINDOWS, bac

BUDGET_A_CHAUD = 5.0
"""Secondes au plus pour ouvrir la 1re mission d'une partie dont le noyau est préchauffé (objectif de T23)."""
DELAI_PRET = 300
"""Secondes laissées au préchauffage pour aboutir (premier démarrage d'une installation : plus de 2 min)."""


def _partie(serveur):
    p = serveur.Partie.creer(JEUX / "titanic.csv", "Survived")
    serveur.registre.ajouter(p)
    return p


def _mission_jouable(serveur, p) -> str:
    for mid, m in serveur.PAR_ID.items():
        if m.disponible(p.ctx) is None:
            return mid
    pytest.fail("aucune mission jouable sur le Titanic")


@pytest.fixture()
def lancements(serveur, monkeypatch):
    """Lancement du bac à sable remplacé par un témoin : compte les démarrages, que le test peut retenir, puis
    échoue (M-NO-01), sans processus réel."""
    temoin = {"n": 0, "entre": threading.Event(), "libere": threading.Event()}
    temoin["libere"].set()

    def lancer_temoin(n):
        temoin["n"] += 1
        temoin["entre"].set()
        assert temoin["libere"].wait(60), "lancement jamais libéré par le test"
        raise bac().EchecBacASable("contrôle")

    monkeypatch.setattr(bac(), "lancer", lancer_temoin)
    monkeypatch.setattr(bac(), "plafond_memoire", lambda: 2**30)
    return temoin


@pytest.fixture()
def avec_prechauffage(serveur, monkeypatch):
    """Préchauffage actif, sans préparer l'installation (le test ne lance pas le vrai jeu)."""
    monkeypatch.setattr(serveur, "PRECHAUFFAGE_NOYAU", True)
    return serveur


# ---------------------------------------------------------------------------
# Lancement réel
# ---------------------------------------------------------------------------
def test_t23_preparer_lancement_rend_la_main_et_prepare_l_installation_en_arriere_plan(serveur, monkeypatch):
    entre, libere = threading.Event(), threading.Event()

    def preparer_retenu():
        entre.set()
        assert libere.wait(60)

    monkeypatch.setattr(bac(), "preparer_installation", preparer_retenu)
    # Indépendant du poste : un noyau peut démarrer ici (Windows, disque à droits persistants).
    monkeypatch.setattr(bac(), "est_windows", lambda: True)
    monkeypatch.setattr(bac(), "droits_persistants", lambda chemin: True)
    monkeypatch.setattr(serveur, "PRECHAUFFAGE_NOYAU", False)
    debut = time.monotonic()
    try:
        serveur.preparer_lancement()
        duree = time.monotonic() - debut
        assert duree < 1.0, f"preparer_lancement a attendu la préparation de l'installation ({duree:.2f} s)"
        assert entre.wait(10), "l'installation du bac à sable n'est pas préparée au lancement"
        assert serveur.PRECHAUFFAGE_NOYAU is True, "le lancement réel n'active pas le préchauffage des noyaux"
    finally:
        libere.set()


def test_t23_main_prepare_le_lancement(monkeypatch):
    """`python -m mission_data` appelle `preparer_lancement` avant de servir."""
    import uvicorn

    import mission_data.__main__ as M
    import mission_data.serveur as S

    appels = []
    monkeypatch.setattr(S, "preparer_lancement", lambda: appels.append("preparer"))
    monkeypatch.setattr(uvicorn, "run", lambda *a, **k: appels.append("servir"))
    monkeypatch.setattr("sys.argv", ["mission_data", "--sans-navigateur", "--port", "8799"])
    M.main()
    assert appels == ["preparer", "servir"]


def test_t23_preparer_installation_sous_verrou(monkeypatch):
    """Deux démarrages simultanés (partie et entraînement, ou deux parties) : jamais deux copies ensemble."""
    B = bac()
    en_cours, maximum, verrou = [0], [0], threading.Lock()

    def copie_lente(dossier=None):
        with verrou:
            en_cours[0] += 1
            maximum[0] = max(maximum[0], en_cours[0])
        time.sleep(0.3)
        with verrou:
            en_cours[0] -= 1
        return B.COPIE / "python.exe"

    monkeypatch.setattr(B, "verifier_copie", copie_lente)
    monkeypatch.setattr(B, "preparer_polices", lambda: None)
    monkeypatch.setattr(B, "poser_droits_communs", lambda: None)
    fils = [threading.Thread(target=B.preparer_installation) for _ in range(3)]
    for f in fils:
        f.start()
    for f in fils:
        f.join(30)
    assert maximum[0] == 1, f"{maximum[0]} vérifications de la copie en même temps"


def test_t23_preparation_au_lancement_seulement_si_un_noyau_peut_demarrer(monkeypatch):
    """Clé USB ou autre système : rien à préparer (le premier noyau dira M-NO-16 ou M-NO-02)."""
    B = bac()
    appels = []
    monkeypatch.setattr(B, "preparer_installation", lambda: appels.append("preparer"))
    monkeypatch.setattr(B, "est_windows", lambda: True)
    monkeypatch.setattr(B, "droits_persistants", lambda chemin: False)
    B.preparer_au_lancement()
    monkeypatch.setattr(B, "est_windows", lambda: False)
    monkeypatch.setattr(B, "droits_persistants", lambda chemin: True)
    B.preparer_au_lancement()
    assert appels == [], "installation préparée là où aucun noyau ne peut démarrer"


def test_t23_preparation_au_lancement_en_echec_n_arrete_rien(monkeypatch, capsys):
    """Un échec de la préparation au lancement est écrit dans la console ; le premier noyau la refera (M-NO-01)."""
    B = bac()

    def echec():
        raise B.EchecBacASable("copie de l'interpréteur")

    monkeypatch.setattr(B, "preparer_installation", echec)
    monkeypatch.setattr(B, "est_windows", lambda: True)
    monkeypatch.setattr(B, "droits_persistants", lambda chemin: True)
    B.preparer_au_lancement()  # ne lève rien
    assert "Préparation du bac à sable reportée" in capsys.readouterr().err


def test_t23_rsec25_droits_du_sid_commun_jamais_ecrits_par_deux_fils(monkeypatch, tmp_path):
    """R-SEC-25 : une ACE du SID commun se lit puis s'écrit (DACL lue, complétée, réécrite, propagée sous la copie et
    `site-packages`) ; deux fils qui le font ensemble sur le même objet se recouvrent. Deux noyaux qui démarrent
    ensemble (partie et entraînement ; préchauffage pendant la préparation du lancement) : jamais deux écritures du
    SID commun en même temps, quel que soit le verrou qui les couvre (`_verrou_installation`, `_verrou_droits`)."""
    B = bac()
    commun = "S-1-15-3-t23"
    en_cours, maximum, garde = [0], [0], threading.Lock()

    def accorder_lent(chemin, sid, droits, heritable):
        if sid != commun:
            return
        with garde:
            en_cours[0] += 1
            maximum[0] = max(maximum[0], en_cours[0])
        time.sleep(0.1)
        with garde:
            en_cours[0] -= 1

    faux = types.SimpleNamespace(LECTURE=1, LISTE=2, MODIFICATION=3, INHERITED_ACE=0x10, aces=lambda chemin: [],
                                 retirer=lambda *a, **k: None, etiqueter_faible=lambda *a, **k: None,
                                 retablir_heritage=lambda *a, **k: None)
    monkeypatch.setattr(B, "_confinement", lambda: faux)
    monkeypatch.setattr(B, "sid_commun", lambda: commun)
    monkeypatch.setattr(B, "_accorder_si_absent", accorder_lent)
    monkeypatch.setattr(B, "verifier_copie", lambda dossier=None: B.COPIE / "python.exe")
    monkeypatch.setattr(B, "preparer_polices", lambda: None)
    monkeypatch.setattr(B, "est_windows", lambda: True)
    monkeypatch.setattr(B, "droits_persistants", lambda chemin: True)
    monkeypatch.setattr(B, "_sous", lambda chemin, racine: True)
    monkeypatch.setattr(B, "_en_service", {})
    monkeypatch.setattr(B, "_lancer_et_controler", lambda *a: types.SimpleNamespace(en_service=True))
    noyaux = [types.SimpleNamespace(dossier_travail=str(tmp_path / f"travail-{i}"), lectures=(),
                                    plafond_memoire=2**30, sid=f"S-1-9-{i}") for i in (1, 2)]
    erreurs = []

    def demarrer(noyau):
        try:
            B.lancer(noyau)
        except BaseException as exc:  # rapporté par l'assertion ci-dessous
            erreurs.append(exc)

    fils = [threading.Thread(target=demarrer, args=(n,)) for n in noyaux]
    for f in fils:
        f.start()
    for f in fils:
        f.join(60)
    assert not erreurs, erreurs
    assert maximum[0] == 1, f"{maximum[0]} écritures des droits du SID commun en même temps"


# ---------------------------------------------------------------------------
# Préchauffage d'une partie (lancement témoin)
# ---------------------------------------------------------------------------
def test_t23_carte_prechauffe_le_noyau_une_fois(avec_prechauffage, lancements):
    serveur = avec_prechauffage
    with client_securise(serveur) as client:
        p = _partie(serveur)
        assert client.get(f"/api/parties/{p.id}/noyau").json() == {"etat": "arrete", "reseau": None}
        assert lancements["n"] == 0, "R-NO-14 : la route d'état a démarré le noyau"
        assert client.get(f"/api/parties/{p.id}").status_code == 200
        assert lancements["entre"].wait(60), "la carte de la partie ne préchauffe pas son noyau"
        for _ in range(3):
            assert client.get(f"/api/parties/{p.id}").status_code == 200
        time.sleep(1.0)
        assert lancements["n"] == 1, f"préchauffage lancé {lancements['n']} fois pour une partie"


def test_t23_preparation_annoncee_pendant_le_prechauffage(avec_prechauffage, lancements):
    serveur = avec_prechauffage
    lancements["libere"].clear()
    with client_securise(serveur) as client:
        p = _partie(serveur)
        try:
            client.get(f"/api/parties/{p.id}")
            assert lancements["entre"].wait(60), "la carte de la partie ne préchauffe pas son noyau"
            assert client.get(f"/api/parties/{p.id}/noyau").json() == {"etat": "preparation", "reseau": None}
        finally:
            lancements["libere"].set()
        fin = time.monotonic() + 30
        while client.get(f"/api/parties/{p.id}/noyau").json()["etat"] == "preparation" and time.monotonic() < fin:
            time.sleep(0.1)
        assert client.get(f"/api/parties/{p.id}/noyau").json() == {"etat": "arrete", "reseau": None}, (
            "préchauffage en échec : l'état reste « preparation »")


def test_t23_creation_prechauffe_le_noyau(avec_prechauffage, lancements):
    serveur = avec_prechauffage
    with client_securise(serveur) as client:
        r = client.post("/api/parties", json={"chemin": "exemple-titanic", "cible": "Survived"})  # identifiant (R-SEC-05)
        assert r.status_code == 200, r.text[:300]
        assert lancements["entre"].wait(60), "la création de la partie ne préchauffe pas son noyau"


def test_t23_sans_prechauffage_la_carte_ne_demarre_rien(serveur, lancements):
    """Hors lancement réel (tests, outils), lire une carte ne démarre aucun noyau."""
    with client_securise(serveur) as client:
        p = _partie(serveur)
        assert client.get(f"/api/parties/{p.id}").status_code == 200
        time.sleep(1.0)
        assert lancements["n"] == 0 and p._noyau is None


def test_t23_partie_supprimee_pendant_le_prechauffage_ne_demarre_aucun_noyau(avec_prechauffage, lancements):
    """Le préchauffage attend le verrou de la partie (tenu ici par le test) ; la partie est supprimée entre-temps :
    il ne démarre rien, et la suppression aboutit."""
    serveur = avec_prechauffage
    with client_securise(serveur) as client:
        p = _partie(serveur)
        reponse = {}
        with p.verrou:
            client.get(f"/api/parties/{p.id}")
            fil = threading.Thread(target=lambda: reponse.setdefault("r", client.delete(f"/api/parties/{p.id}")))
            fil.start()
            fin = time.monotonic() + 30
            while not getattr(p, "_fermee", False) and time.monotonic() < fin:
                time.sleep(0.05)
            assert getattr(p, "_fermee", False), "la suppression n'a pas fermé la partie"
        fil.join(60)
        time.sleep(1.0)
        assert reponse["r"].status_code == 200, reponse["r"].text[:300]
        assert lancements["n"] == 0, "un noyau a démarré pour une partie supprimée"
        assert not p.dossier.exists()


# ---------------------------------------------------------------------------
# Budget, noyau réel
# ---------------------------------------------------------------------------
@WINDOWS
def test_t23_mission_ouverte_dans_le_budget_apres_prechauffage(avec_prechauffage):
    """Le joueur lit la carte : le noyau se prépare sans qu'aucune mission soit ouverte ; la 1re mission s'ouvre
    ensuite en moins de `BUDGET_A_CHAUD` secondes."""
    serveur = avec_prechauffage
    with client_securise(serveur) as client:
        p = _partie(serveur)
        mid = _mission_jouable(serveur, p)
        assert client.get(f"/api/parties/{p.id}").status_code == 200
        vus, fin = set(), time.monotonic() + DELAI_PRET
        while time.monotonic() < fin:
            etat = client.get(f"/api/parties/{p.id}/noyau").json()["etat"]
            vus.add(etat)
            if etat == "pret" or (etat == "arrete" and "preparation" in vus):
                break
            time.sleep(0.2)
        assert etat == "pret", f"préchauffage sans noyau prêt (états vus : {sorted(vus)})"
        debut = time.monotonic()
        r = client.get(f"/api/parties/{p.id}/missions/{mid}")
        duree = time.monotonic() - debut
        assert r.status_code == 200, r.text[:300]
        assert duree < BUDGET_A_CHAUD, f"1re mission en {duree:.1f} s après préchauffage (budget {BUDGET_A_CHAUD} s)"
